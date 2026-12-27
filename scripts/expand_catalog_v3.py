#!/usr/bin/env python3
"""Idempotent Catalog Expansion v3 + pgvector BGE Product Embeddings + Seeded CoALA Agent Memories:
- Expands CC Shop from 176 -> 264 authentic musical instruments & pro audio products (IDs 84388..84475)
- Utilizes all 42 cohesive studio WebP images (including 12 new silhouettes: trumpet, clarinet, concert flute,
  walnut upright piano, vintage ribbon mic, DJ controller, birch cajon, brass snare, boutique pedalboard,
  tube amp stack, 12-string acoustic, steel handpan)
- Expands verified musician reviews from 92 -> 210+
- Computes 512d BGE ONNX embeddings + Jieba tokens for ALL 264 products into Postgres product_embedding
- Seeds realistic CoALA 3-tier memories (semantic/episodic/procedural) for demo1..demo6 & 6 specialty shops
"""

import hashlib
import io
import json
import os
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from uuid import UUID

from PIL import Image, ImageFilter, ImageOps


def load_dotenv():
    env_path = Path("/home/li1242163592/AfterCare-Agent/.env")
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_dotenv()

from aftercare.dataset import connect as mysql_connect  # noqa: E402
from aftercare.db import db as pg_db  # noqa: E402
from aftercare.memory import upsert_memory  # noqa: E402
from aftercare.policy import terms as jieba_terms  # noqa: E402
from aftercare.policy import vector as bge_vector  # noqa: E402
from aftercare.semantic_catalog import build_product_text_doc  # noqa: E402

BRAND_ID = 83099
IMG_DIR = Path("/home/li1242163592/AfterCare-Agent/data/catalog/images")

CATS = {
    "音频与效果器": 83100,
    "吉他与贝斯": 83101,
    "键盘与合成器": 83102,
    "管弦与打击乐": 83103,
    "琴弦与配件": 83104,
}

# 88 MORE real musical instruments & pro audio products (84388..84475 -> 264 total!)
NEW_V3_PRODUCTS = [
    # === 12 NEW SILHOUETTE SHOWCASE FLAGSHIPS (84388..84399) ===
    (84388, "cc_orchestra_care", "管弦与打击乐", "Bach", "Vincent Bach Stradivarius 180S37 专业降B调镀金小号", 26800, "美国原厂一体式手工锤制 37 号黄铜喇叭口配蒙乃尔活塞，交响乐团与独奏公认标准。", "trumpet_brass_gold", [("复古金漆 · 含原装硬箱与 7C 号嘴", 0, 7), ("镀银版 · 含原装硬箱与 7C 号嘴", 1200, 5)]),
    (84389, "cc_orchestra_care", "管弦与打击乐", "Buffet Crampon", "Buffet Crampon R13 法国原产黑檀木专业单簧管（降B调）", 27900, "精选非洲莫桑比克风干黑檀木管体配镀银键系，音色圆润集中、全音域音准均衡。", "clarinet_ebony_silver", [("17 键镀银版 · 含法式硬盒", 0, 6), ("17 键镀银 + 哨片养护套装", 480, 4)]),
    (84390, "cc_orchestra_care", "管弦与打击乐", "Muramatsu", "Muramatsu EX-III RCE 日本手工纯银笛头专业开孔长笛", 29500, "日本村松手工纯银吹口管配曲列 E 键分割与法式尖键，气息响应细腻、穿透力出众。", "flute_silver_concert", [("纯银笛头开孔曲列 · 含皮质硬盒", 0, 5)]),
    (84391, "cc_synth_studio", "键盘与合成器", "Roland", "Roland LX-6 胡桃木立式客厅旗舰数码钢琴", 24800, "Hybrid Grand 混合实木渐进击弦键盘配 5 扬声器声学投射系统，胡桃木饰面典雅大气。", "upright_piano_walnut", [("缎面胡桃木 · 含升降琴凳与上门安装", 0, 6), ("亮光黑檀木 · 含升降琴凳与上门安装", 1500, 4)]),
    (84392, "cc_pro_audio", "音频与效果器", "Royer", "Royer R-121 经典 8 字指向铝带录音棚话筒", 11800, "专利偏置铝带换能器可承受 135dB 高声压，电吉他音箱、铜管与鼓组 Overhead 录音传奇。", "ribbon_mic_vintage", [("拉丝古铜镍色 · 含原厂木盒", 0, 9), ("匹配立体声一对装 · 含铝箱", 11800, 3)]),
    (84393, "cc_synth_studio", "键盘与合成器", "Pioneer DJ", "AlphaTheta Pioneer DJ DDJ-FLX10 四通道专业演出 DJ 控制器", 13200, "实时 Track Separation 分轨混音配全尺寸双缓动转盘与 DMX 灯光直连，兼容 Rekordbox/Serato。", "dj_controller_deck", [("4 通道旗舰主机", 0, 11), ("主机 + 便携硬壳拉杆箱", 1190, 7)]),
    (84394, "cc_drum_percussion", "管弦与打击乐", "Meinl", "Meinl Artisan Edition 波罗的海桦木手工箱鼓卡洪", 2680, "西班牙手工制造配 9 层波罗的海桦木箱体与双组微调响弦，低频沉稳、沙音清脆灵敏。", "cajon_birch_box", [("黑檀木条纹面板 · 含软包", 0, 18), ("原木桦木面板 · 含软包", 0, 15)]),
    (84395, "cc_drum_percussion", "管弦与打击乐", "Ludwig", "Ludwig Black Beauty LB417 14×6.5英寸手工黄铜军鼓", 7899, "整张无缝黄铜拉伸成型配手工锤纹腔体，极具辨识度的金属泛音与爆发力，棚录神鼓。", "snare_drum_brass", [("14×6.5 寸手工锤纹黄铜", 0, 8), ("14×5 寸标准腔深黄铜", -300, 9)]),
    (84396, "cc_pro_audio", "音频与效果器", "Strymon", "CC Shop 定制精装精品模拟单块效果器板（5块含隔离电源）", 8999, "精选过载、合唱、模拟延迟、立体声混响与调音表，专业无氧铜连线与独立隔离电源预装到位。", "pedalboard_boutique", [("布鲁斯摇滚 5 块预装版 · 含硬箱", 0, 7), ("氛围独立 5 块预装版 · 含硬箱", 400, 5)]),
    (84397, "cc_pro_audio", "音频与效果器", "Marshall", "Marshall JCM800 2203 100W 电子管箱头 + 2×12 复古箱体套装", 23800, "三支 ECC83 前级与四支 EL34 后级电子管，经典英式硬摇滚咆哮音色配藤编网面 2×12 箱体。", "guitar_amp_stack", [("箱头 + 2×12 复古箱体全套", 0, 4), ("单购 100W 电子管箱头", -6200, 6)]),
    (84398, "cc_guitar_atelier", "吉他与贝斯", "Guild", "Guild F-512E Maple 虎纹枫木 12弦全单民谣吉他", 27600, "美国加州 Oxnard 手工制作，西提卡云杉面板配拱背虎纹枫木背侧，宏大合唱般 12 弦共鸣。", "acoustic_12string", [("复古日落渐变 · 含原装硬箱", 0, 5), ("原木高光 · 含原装硬箱", 0, 4)]),
    (84399, "cc_drum_percussion", "管弦与打击乐", "Meinl", "Meinl Sonic Energy D Kurd 9音手工氮化钢空灵手碟", 11800, "手工反复锤打调音 440Hz D Kurd 9 音阶，泛音纯净空灵延音绵长，附防撞双肩硬壳包。", "handpan_steel_drum", [("D Kurd 9 音古铜色 · 含硬包", 0, 8), ("D Kurd 10 音古铜色 · 含硬包", 1200, 5)]),

    # === 吉他与贝斯 MORE (+14 -> cc_guitar_atelier) ===
    (84400, "cc_guitar_atelier", "吉他与贝斯", "Taylor", "Taylor 562ce 12弦红木短有效弦长全单电箱吉他", 22900, "12 品接柄小琴体配全桃花芯木，12 弦手感异常柔软省力，中频温暖饱满适合指弹伴奏。", "acoustic_12string", [("复古日落哑光 · 含硬箱", 0, 6)]),
    (84401, "cc_guitar_atelier", "吉他与贝斯", "Martin", "Martin D-12E Road Series 12弦全单民谣电箱吉他", 11800, "西提卡云杉与沙比利全单配 Fishman MX-T 内置调音表拾音器，亲民美产大厂 12 弦之选。", "acoustic_12string", [("原木高光 · 含原厂硬包", 0, 11)]),
    (84402, "cc_guitar_atelier", "吉他与贝斯", "Gibson", "Gibson SG Standard '61 樱桃红双线圈复古电吉他", 15900, "轻量化桃花芯木双缺角琴身配 60s Burstbucker 拾音器，中高频犀利、高把位毫无阻挡。", "electric_guitar", [("经典樱桃红 Vintage Cherry", 0, 10), ("经典樱桃红 + 复古宽背带", 220, 7)]),
    (84403, "cc_guitar_atelier", "吉他与贝斯", "Fender", "Fender American Ultra II Stratocaster 旗舰电吉他", 17900, "复合弧度乌木指板配 Ultra II Noiseless 降噪单线圈与 S-1 切换，现代静音高性能标杆。", "electric_guitar", [("极光银 · 乌木指板", 0, 8), ("复古三色日落 · 枫木指板", 0, 9)]),
    (84404, "cc_guitar_atelier", "吉他与贝斯", "Fender", "Fender Player II Telecaster 奶油黄墨产电吉他", 6499, "桤木琴体配现代 C 型滚边枫木琴颈与 6 鞍穿体琴桥，清脆明亮性价比出众。", "telecaster_butterscotch", [("奶油黄 Butterscotch", 0, 19), ("薄荷绿 Birch Green", 0, 14)]),
    (84405, "cc_guitar_atelier", "吉他与贝斯", "Gibson", "Gibson Hummingbird Standard 蜂鸟全单民谣吉他", 29800, "方肩云杉配桃花芯木与手工雕花蜂鸟护板，甜美宽厚的伴奏扫弦之王。", "acoustic_guitar", [("复古樱桃日落 · 含硬箱", 0, 5)]),
    (84406, "cc_guitar_atelier", "吉他与贝斯", "Taylor", "Taylor GS Mini-e Koa 夏威夷相思木面单旅行吉他", 6299, "便携 36 寸琴体配迷人虎纹夏威夷相思木面板与 ES-B 拾音器，沙发与旅途随手弹唱利器。", "acoustic_guitar", [("相思木原色 · 含原厂厚包", 0, 24)]),
    (84407, "cc_guitar_atelier", "吉他与贝斯", "PRS", "PRS Custom 24-08 Core 美产虎纹枫木贴面电吉他", 34800, "十级精选虎纹枫木贴面配 TCI 双线圈与独立切单开关，8 种音色模式工艺艺术品。", "les_paul_goldtop", [("琥珀日落 · 含原厂硬箱", 0, 3)]),
    (84408, "cc_guitar_atelier", "吉他与贝斯", "Ibanez", "Ibanez Artcore AF75 全空心爵士电吉他", 3699, "经典全空心椴木琴体配 Classic Elite 复古双线圈，预算友好却拥有纯正温暖爵士清音。", "hollowbody_jazz_guitar", [("复古日落渐变", 0, 18), ("暗红渐变", 0, 14)]),
    (84409, "cc_guitar_atelier", "吉他与贝斯", "Fender", "Fender Player II Precision Bass 四弦电贝斯", 6699, "现代 C 型滚边枫木琴颈配 Alnico V 分体单线圈，扎实颗粒感覆盖流行、朋克与放克。", "precision_bass_black", [("亮光黑 · 枫木指板", 0, 17), ("复古日落 · 玫瑰木指板", 0, 14)]),
    (84410, "cc_guitar_atelier", "吉他与贝斯", "Yamaha", "Yamaha BB434 复古被动四弦电贝斯", 4299, "六颗斜角螺栓接柄技术强化木头共振，PJ 双拾音器配置同时兼顾 P-Bass 与 J-Bass 音色。", "precision_bass_black", [("哑光黑 · 玫瑰木指板", 0, 20), ("烟草日落 · 玫瑰木指板", 0, 15)]),
    (84411, "cc_guitar_atelier", "吉他与贝斯", "Dingwall", "Dingwall Combustion NG3 5弦扇品现代电贝斯", 19800, "34-37 英寸多有效弦长扇品设计配 Darkglass 三段前级，低音 B 弦张力紧实清晰如钢琴。", "jazz_bass", [("法拉利黄 · 5 弦扇品", 0, 5), ("哑光黑 · 5 弦扇品", 0, 6)]),
    (84412, "cc_guitar_atelier", "吉他与贝斯", "Kanile'a", "Kanile'a K-1 T 夏威夷手工精选全单相思木 26寸尤克里里", 11200, "TRU-R 轻量化音梁结构配 UV 亮光漆面，延音与泛音表现极具舞台穿透力。", "ukulele_koa", [("26 寸 Tenor 全单 · 含箱", 0, 7)]),
    (84413, "cc_guitar_atelier", "吉他与贝斯", "Yamaha", "Yamaha SLG200S 静音可拆式旅行民谣吉他", 4899, "SRT 录音棚麦克风建模引擎配直连耳机插孔，深夜宿舍与酒店练琴完全零扰民。", "acoustic_guitar", [("原木原色 · 含便携长条包", 0, 22), ("烟草渐变 · 含便携长条包", 0, 18)]),

    # === 键盘与合成器 MORE (+14 -> cc_synth_studio) ===
    (84414, "cc_synth_studio", "键盘与合成器", "Yamaha", "Yamaha Clavinova CLP-845 胡桃木立式数码钢琴", 19800, "GrandTouch-S 实木白键配双向四扬声器系统，采样 CFX 与贝森朵夫帝王两台顶级三角琴。", "upright_piano_walnut", [("深胡桃木 · 含琴凳配送安装", 0, 8), ("黑胡桃木 · 含琴凳配送安装", 0, 7)]),
    (84415, "cc_synth_studio", "键盘与合成器", "Kawai", "Kawai CA701 实木长键击弦机旗舰立式数码钢琴", 25900, "Grand Feel III 全实木长键配模拟音板共振系统，被众多钢琴教师誉为最贴近真钢触感。", "upright_piano_walnut", [("高级胡桃木 · 含升降琴凳", 0, 6), ("哑光黑檀 · 含升降琴凳", 0, 5)]),
    (84416, "cc_synth_studio", "键盘与合成器", "Nord", "Nord Piano 5 88 双层引擎配重舞台钢琴", 26800, "双独立钢琴层与双采样合成层无缝叠加，三重感应键盘配标配原厂红色三踏板。", "stage_piano_red", [("88 键全配重 · 含原厂三踏板", 0, 7), ("73 键紧凑全配重 · 含三踏板", -1200, 6)]),
    (84417, "cc_synth_studio", "键盘与合成器", "Nord", "Nord Lead A1 四声部模拟建模舞台合成器", 14900, "49 键高速响应键盘配独创振荡器快捷配置旋钮，现场瞬间调制经典模拟主音与铺底。", "stage_piano_red", [("49 键红色经典主机", 0, 9)]),
    (84418, "cc_synth_studio", "键盘与合成器", "Moog", "Moog Muse 八复音双音色旗舰模拟合成器", 26800, "61 键 Fatar 半配重键盘配双立体声模拟扩散延迟与双梯形滤波器，新一代旗舰模拟巨兽。", "moog_monosynth", [("61 键旗舰模拟合成器", 0, 4)]),
    (84419, "cc_synth_studio", "键盘与合成器", "Sequential", "Sequential Take 5 紧凑型 5复音纯模拟合成器", 11900, "44 键全尺寸 Fatar 键盘内置 Prophet-5 同源模拟 VCO 与滤波器，便携巡演纯模拟利器。", "analog_synth", [("44 键紧凑纯模拟版", 0, 10)]),
    (84420, "cc_synth_studio", "键盘与合成器", "KORG", "KORG opsix mkII 六操作子 FM 合成器（64复音）", 5499, "6 组彩色编码推子与旋钮将复杂 FM 合成化繁为简，清脆电钢到先锋金属音色一网打尽。", "analog_synth", [("37 键 mkII 64 复音版", 0, 16)]),
    (84421, "cc_synth_studio", "键盘与合成器", "Elektron", "Elektron Digitakt II 16轨立体声采样鼓机工作站", 7899, "16 轨立体声采样配传奇步进参数锁定音序器，电子音乐现场 Live Set 核心大脑。", "dj_controller_deck", [("16 轨立体声二代主机", 0, 11)]),
    (84422, "cc_synth_studio", "键盘与合成器", "Pioneer DJ", "Pioneer DJ DDJ-FLX4 入门双通道蓝牙 DJ 控制器", 2499, "支持手机/平板/电脑多端直连，Smart Fader 智能过渡帮助新手一小时上手混音打碟。", "dj_controller_deck", [("标准双通道版", 0, 32), ("控制器 + 监听耳机入门套装", 590, 20)]),
    (84423, "cc_synth_studio", "键盘与合成器", "Denon DJ", "Denon DJ Prime 4+ 独立四通道 10.1寸触控屏 DJ 一体机", 16800, "无需电脑独立运行内置 Wi-Fi 流媒体与实时 Stems 分轨，派对与驻场全能一体控台。", "dj_controller_deck", [("4 通道独立一体机", 0, 6)]),
    (84424, "cc_synth_studio", "键盘与合成器", "Native Instruments", "Native Instruments Kontrol S61 Mk3 复音触后编曲主控键盘", 6299, "CNC 铝合金旋钮配高清玻璃彩屏与 NKS 深度集成，预装 Fatar 旗舰半配重复音触后键盘。", "midi_controller", [("61 键旗舰版", 0, 15), ("49 键标准版", -1100, 18)]),
    (84425, "cc_synth_studio", "键盘与合成器", "Akai", "Akai Professional MPC Live II 电池供电独立采样编曲机", 8999, "内置高保真监听喇叭、16 枚经典力度打击垫与可充电电池，嘻哈与电子制作移动工作站。", "dj_controller_deck", [("哑光黑经典版", 0, 13), ("复古灰 Retro 限量版", 400, 7)]),
    (84426, "cc_synth_studio", "键盘与合成器", "Roland", "Roland FP-90X 88键便携旗舰重锤电钢琴", 13600, "PHA-50 实木混合键盘配 PureAcoustic 建模引擎与四扬声器，可拆分桌面与立式琴架两用。", "digital_piano", [("哑光黑主机", 0, 12), ("哑光黑 + 原厂实木架三踏板", 1900, 8)]),
    (84427, "cc_synth_studio", "键盘与合成器", "KORG", "KORG SV-2 88 电子管复古电钢琴舞台键盘", 15900, "内置真 12AX7 电子管饱和电路，还原经典 Rhodes/Wurlitzer/Clavinet 复古舞台灵魂。", "digital_piano", [("88 键经典灰黑主机", 0, 8)]),

    # === 音频与效果器 MORE (+16 -> cc_pro_audio) ===
    (84428, "cc_pro_audio", "音频与效果器", "Coles", "Coles 4038 BBC 经典录音棚铝带话筒", 11200, "标志性平滑丝滑高频滚降与厚实中低频，摇滚鼓组头顶拾音与铜管暖声母带经典。", "ribbon_mic_vintage", [("深灰金属单支 · 含适配器盒", 0, 7)]),
    (84429, "cc_pro_audio", "音频与效果器", "AEA", "AEA R84 经典大振膜丝带人声与乐器话筒", 9499, "美国加州手工制造经典 RCA 44 家族声学基因，为原声吉他、弦乐与爵士人声赋予胶片质感。", "ribbon_mic_vintage", [("哑光黑 · 含原厂定制软包", 0, 8)]),
    (84430, "cc_pro_audio", "音频与效果器", "Warm Audio", "Warm Audio WA-47 电子管大振膜经典人声电容话筒", 6999, "复古 K47 定制音头配 JJ 5751 真空电子管与 TAB-Funkenwerk 变压器，温暖厚重人声利器。", "condenser_mic_studio", [("镍银复古版 · 含独立电源箱", 0, 14)]),
    (84431, "cc_pro_audio", "音频与效果器", "Neumann", "Neumann TLM 103 无变压器大振膜心形电容话筒", 8699, "极低 7dB-A 本底噪声配源自 U87 的 K103 大振膜音头，居家专业工作室人声与配音首选。", "condenser_mic_studio", [("经典镍银 · 含原厂木盒", 0, 19), ("哑光黑 · 含 EA 1 避震架", 1200, 12)]),
    (84432, "cc_pro_audio", "音频与效果器", "Mesa/Boogie", "Mesa/Boogie Mark VII 90W 全电子管电吉他箱头与箱体", 32800, "90/45/25W 三档功率切换配 9 种经典模式与五段图示均衡，从晶莹清音到重金属一机统治。", "guitar_amp_stack", [("90W 箱头 + 2×12 垂直箱体", 0, 3), ("单购 Mark VII 90W 箱头", -8200, 5)]),
    (84433, "cc_pro_audio", "音频与效果器", "Orange", "Orange Rockerverb 50 MkIII 50W 全电子管箱头箱体套装", 21900, "英伦标志性橙色皮革外观配内置功率衰减器与全管弹簧混响，丰满中频摇滚现场利器。", "guitar_amp_stack", [("50W 箱头 + PPC212 箱体", 0, 5)]),
    (84434, "cc_pro_audio", "音频与效果器", "Fender", "Fender Deluxe Reverb '65 22W 复古全电子管音箱", 12900, "22W 黄金录音室功率轻松推开甜美自然过载，全球唱片录音出镜率最高的经典吉他音箱。", "tube_guitar_amp", [("22W 经典黑面板 1×12 版", 0, 11)]),
    (84435, "cc_pro_audio", "音频与效果器", "Kemper", "Kemper Profiler Stage 落地式箱头采样综合效果器", 12600, "内置海量录音棚实录箱头 Profile 与无缝音色切换，巡演吉他手稳定零故障之选。", "multi_effects_board", [("Stage 落地版主机", 0, 12)]),
    (84436, "cc_pro_audio", "音频与效果器", "Fractal Audio", "Fractal Audio FM9 Turbo MkII 旗舰落地综合效果器", 14900, "四核 DSP 涡轮算力搭载 Cygnus X-3 电子管物理建模，9 枚带独立迷你屏脚钉直观操控。", "multi_effects_board", [("FM9 Turbo MkII 旗舰主机", 0, 8)]),
    (84437, "cc_pro_audio", "音频与效果器", "Eventide", "Eventide H90 双引擎旗舰空间与移调单块效果器", 6899, "64 种录音棚传奇算法同时运行双程序，提供空灵移调、黑洞混响与立体声路由。", "pedalboard_boutique", [("经典白双引擎旗舰单块", 0, 13)]),
    (84438, "cc_pro_audio", "音频与效果器", "Universal Audio", "Universal Audio UAFX Dream '65 + Golden + Starlight 三联单块板", 7899, "一站集齐经典美式电子管箱模、弹簧/板式混响与磁带延迟三枚录音棚级 UAFX 单块。", "pedalboard_boutique", [("UAFX 经典三联板 · 含电源", 0, 9)]),
    (84439, "cc_pro_audio", "音频与效果器", "Focal", "Focal Shape 65 法国原产 6.5英寸亚麻盆监听音箱（一对）", 12800, "专利亚麻三明治振膜配双侧无源辐射器，贴墙摆放依然拥有清晰可控的中低频解析。", "studio_monitors_pair", [("胡桃木饰面 · 一对装", 0, 9)]),
    (84440, "cc_pro_audio", "音频与效果器", "Neumann", "Neumann KH 120 II DSP 5.25英寸数字校准监听音箱（一对）", 13600, "内置 MA 1 声学校准 DSP 与极低失真铝质箱体，小中型录音混音室精准参考基准。", "studio_monitors_pair", [("深空灰 · 一对装", 0, 10)]),
    (84441, "cc_pro_audio", "音频与效果器", "Audient", "Audient iD14 MkII 英国调音台话放 USB-C 录音接口", 1999, "搭载 ASP8024 旗舰控台同源甲类话放与 JFET 吉他乐器输入，双耳机输出性价比极高。", "audio_interface", [("MkII 枪灰色桌面版", 0, 38)]),
    (84442, "cc_pro_audio", "音频与效果器", "Sony", "Sony MDR-MV1 开放式空间音频参考监听耳机", 2699, "223 克超轻开放式机身与 5Hz–80kHz 宽频响应，专为杜比全景声与立体声长时混音设计。", "studio_headphones", [("哑光黑 · 含 6.35/3.5 转接线", 0, 27)]),
    (84443, "cc_pro_audio", "音频与效果器", "64 Audio", "64 Audio U4s 四单元圈铁混合舞台入耳监听耳机", 7999, "内置 Apex 气压泄压模块与 TIA 高音动铁，长时间演出佩戴无耳压疲劳、低频弹性出众。", "wireless_iem_monitors", [("板岩蓝金属壳 · 含 4 组 Apex 模块", 0, 11)]),

    # === 管弦与古典乐器行 MORE (+15 -> cc_orchestra_care) ===
    (84444, "cc_orchestra_care", "管弦与打击乐", "Yamaha", "Yamaha YTR-8335RS Xeno 专业级镀银降B调小号", 19800, "重壁一体式黄铜喇叭口配反装主管设计，吹奏自由通畅、大音量下依然音色辉煌不炸裂。", "trumpet_brass_gold", [("镀银版 · 含原厂双肩硬箱", 0, 8), ("金漆版 · 含原厂双肩硬箱", -800, 9)]),
    (84445, "cc_orchestra_care", "管弦与打击乐", "Yamaha", "Yamaha YTR-4335GII 进阶玫瑰铜喇叭口降B调小号", 8499, "含铜量更高的玫瑰铜喇叭口带来温暖柔和音色，非常适合管乐团进阶与音乐考级。", "trumpet_brass_gold", [("金漆玫瑰铜 · 含硬盒 11B4 嘴", 0, 16)]),
    (84446, "cc_orchestra_care", "管弦与打击乐", "Backun", "Backun Alpha 进阶合成材质防裂单簧管（降B调）", 6299, "耐温差防开裂复合管体配人体工学镀银键系，户外行进乐团与气候干燥地区无忧之选。", "clarinet_ebony_silver", [("镀银键 17 键 · 含双肩硬盒", 0, 14)]),
    (84447, "cc_orchestra_care", "管弦与打击乐", "Yamaha", "Yamaha YCL-650 专业黑檀木降B调单簧管", 12900, "精选非洲黑檀木配手工微调音孔，承袭定制 SE 系列声学设计，音色醇厚易控。", "clarinet_ebony_silver", [("黑檀木镀银键 · 含原厂硬箱", 0, 11)]),
    (84448, "cc_orchestra_care", "管弦与打击乐", "Sankyo", "Sankyo CF-201 日本手工纯银笛头专业长笛（C调）", 24800, "日本三响手工削切 RT-1 吹口，高音区清亮通透且低音区扎实饱满，艺考与乐团常客。", "flute_silver_concert", [("纯银笛头开孔曲列 · 含硬盒", 0, 6)]),
    (84449, "cc_orchestra_care", "管弦与打击乐", "Miyazawa", "Miyazawa PB-202RE 日本宫泽手工布罗格系统开孔长笛", 21800, "专利 Brögger 无针按键传动结构大幅降低机械摩擦，手感轻盈迅捷、维护周期更长。", "flute_silver_concert", [("纯银笛头布罗格系统 · 含硬盒", 0, 7)]),
    (84450, "cc_orchestra_care", "管弦与打击乐", "Selmer", "Selmer Paris Supreme 旗舰手工中音降E调萨克斯", 58900, "塞尔玛百年声学集大成之作，全音域阻力与音准高度统一，配独家同心三点脖管锁。", "alto_saxophone_brass", [("深金漆手工雕花 · 含定制硬箱", 0, 3)]),
    (84451, "cc_orchestra_care", "管弦与打击乐", "Yamaha", "Yamaha YAS-280 经典入门考级中音降E调萨克斯", 8699, "人体工学可调拇指托与轻量化脖管设计，零基础初学者吹奏省力且音准可靠。", "alto_saxophone_brass", [("经典金漆 · 含原厂双肩盒", 0, 22)]),
    (84452, "cc_orchestra_care", "管弦与打击乐", "Eastman", "Eastman Master VL601 独奏大师手工仿古 4/4 小提琴", 16800, "资深制琴师纯手工油性仿古漆，精选 10 年以上风干欧洲云杉与虎纹枫木，穿透力极强。", "violin_outfit", [("4/4 大师独奏裸琴 + 碳纤盒", 0, 5)]),
    (84453, "cc_orchestra_care", "管弦与打击乐", "Yamaha", "Yamaha YEV104 莫比乌斯环原木 4弦静音电小提琴", 5699, "五层实木莫比乌斯环镂空设计配高灵敏琴码压电拾音器，接效果器与耳机舞台惊艳。", "violin_outfit", [("原木原色 4 弦电小提琴", 0, 12), ("哑光黑 4 弦电小提琴", 0, 10)]),
    (84454, "cc_orchestra_care", "管弦与打击乐", "Eastman", "Eastman VC305 演奏级手工 4/4 大提琴完整套装", 14800, "欧洲云杉与波斯尼亚枫木全手工雕刻，中高音歌唱性出众，技师校准音柱琴码后发货。", "cello_outfit", [("4/4 演奏级 · 含硬盒与巴西木弓", 0, 7)]),
    (84455, "cc_orchestra_care", "管弦与打击乐", "Cordoba", "Cordoba C7 CD 红雪松单板玫瑰木古典吉他", 4399, "传统西班牙扇形音梁配加拿大红雪松单板与玫瑰木背侧，考级与指弹进阶高口碑款。", "classical_guitar", [("红雪松面板 · 含原厂加厚包", 0, 20)]),
    (84456, "cc_orchestra_care", "管弦与打击乐", "Alhambra", "Alhambra 4P 西班牙进口红雪松面单古典吉他", 5699, "西班牙原产乌木指板配四层手工清漆，音量宏大且音色甜美平衡，适合音乐学院日常练习。", "classical_guitar", [("西班牙原产 · 含琴包", 0, 15)]),
    (84457, "cc_orchestra_care", "管弦与打击乐", "Yamaha", "Yamaha YFG-811C 进阶木管双簧/长笛护理演奏套装", 1280, "含纯银抛光布、微纤维内管通条、软木膏与按键油，管乐器日常防氧化保养一站配齐。", "flute_silver_concert", [("长笛/单簧管通用全套养护盒", 0, 40)]),
    (84458, "cc_orchestra_care", "管弦与打击乐", "Bach", "Vincent Bach Artisan 1.5C / 3C 镀银专业小号号嘴", 799, "精密 CNC 车削纯黄铜镀银，边缘圆润舒适、音色宽厚明亮，提升高音区耐力。", "trumpet_brass_gold", [("3C 通用演奏型号", 0, 36), ("1.5C 交响乐团宽厚型号", 0, 28)]),

    # === 节拍鼓房与打击乐专营 MORE (+15 -> cc_drum_percussion) ===
    (84459, "cc_drum_percussion", "管弦与打击乐", "TAMA", "TAMA S.L.P. Black Brass 14×6.5英寸黑镍黄铜军鼓", 3899, "1.5mm 加厚黄铜腔体配 42 根碳钢响弦，低中频厚实且穿透力极强，适合摇滚与重型现场。", "snare_drum_brass", [("14×6.5 寸黑镍黄铜", 0, 12)]),
    (84460, "cc_drum_percussion", "管弦与打击乐", "Pearl", "Pearl SensiTone Heritage Alloy 14×5英寸复古黄铜军鼓", 3299, "1mm 无缝珠纹黄铜腔体配 CL-55 复古鼓耳，清脆灵敏且泛音控制恰到好处。", "snare_drum_brass", [("14×5 寸经典黄铜", 0, 14)]),
    (84461, "cc_drum_percussion", "管弦与打击乐", "Yamaha", "Yamaha Recording Custom Brass 14×5.5英寸棚录黄铜军鼓", 4699, "与传奇鼓手 Steve Gadd 联合研发 1.2mm 黄铜腔体，中心加强筋带来极佳录音棚聚焦感。", "snare_drum_brass", [("14×5.5 寸棚录黄铜", 0, 9)]),
    (84462, "cc_drum_percussion", "管弦与打击乐", "Schlagwerk", "Schlagwerk CP404 2inOne 德国原产桦木可拆响弦箱鼓", 1980, "德国手工制造内置 40 根可一键拆卸螺旋响弦，可在现代架子鼓质感与传统秘鲁箱鼓间秒切。", "cajon_birch_box", [("原木榉木面板 · 含坐垫", 0, 22), ("深黑檀色面板 · 含坐垫", 100, 18)]),
    (84463, "cc_drum_percussion", "管弦与打击乐", "LP", "LP Aspire Accents 实木双响弦便携卡洪箱鼓", 1399, "北美橡木打击面板配可调内部响弦，轻巧耐造适合不插电弹唱、街头演出与排练室。", "cajon_birch_box", [("复古日落木纹", 0, 26)]),
    (84464, "cc_drum_percussion", "管弦与打击乐", "RAV Vast", "RAV Vast B Celtic Double Ding 10音钢舌空灵手碟", 7299, "独特 2mm 精钢激光切割音舌，单音可发出多达 7 层和谐泛音，冥想疗愈与氛围配乐神器。", "handpan_steel_drum", [("B Celtic 10 音深蓝古铜 · 含包", 0, 10)]),
    (84465, "cc_drum_percussion", "管弦与打击乐", "Meinl", "Meinl Sonic Energy C# Amara 10音不锈钢手碟", 9800, "防锈耐汗不锈钢材质配超长延音谐波，轻触即发声，户外旅拍与音乐疗愈高人气调式。", "handpan_steel_drum", [("C# Amara 10 音拉丝金 · 含包", 0, 9)]),
    (84466, "cc_drum_percussion", "管弦与打击乐", "DW", "DW Design Series 5鼓北美枫木原声爵士鼓组", 14800, "HVLT 纵横交错 8 层全枫木鼓腔配 True-Pitch 精密调音螺丝，中低频共鸣浑厚扎实。", "acoustic_drum_kit", [("原木缎面枫木 5 鼓", 0, 6), ("烟草日落 5 鼓", 0, 5)]),
    (84467, "cc_drum_percussion", "管弦与打击乐", "Gretsch", "Gretsch Catalina Club 4鼓桃花芯木复古爵士小鼓组", 6899, "18 寸紧凑底鼓配 30 度经典圆润鼓边倒角，纯正温暖复古爵士味且极省排练空间。", "acoustic_drum_kit", [("复古胡桃木 4 鼓组", 0, 11), ("海洋珍珠白 4 鼓组", 0, 9)]),
    (84468, "cc_drum_percussion", "管弦与打击乐", "Roland", "Roland VAD507 实木全尺寸鼓腔数字电鼓旗舰套装", 36800, "全尺寸 20 寸实木底鼓与 14 寸数字军鼓配镀铬支架，舞台外观与真鼓无异而音量可控。", "electronic_drums", [("暗夜黑实木鼓腔旗舰全套", 0, 4)]),
    (84469, "cc_drum_percussion", "管弦与打击乐", "Alesis", "Alesis Strata Prime 10.1寸触控屏全网面专业电子鼓", 22900, "搭载 BFD 顶级棚录 40GB 多层采样音色库与 360 度磁感应踩镲，家用录音性价比惊艳。", "electronic_drums", [("Strata Prime 6 鼓 4 镲版", 0, 7)]),
    (84470, "cc_drum_percussion", "管弦与打击乐", "Sabian", "Sabian HHX Complex 专业手工锤制铜镲片套装（5片）", 10200, "结合 HH 与 HHX 双重手工锤打工艺，音色深沉复杂同时兼具现代爆发力。", "acoustic_drum_kit", [("HHX Complex 5 片盒装", 0, 8)]),

    # === 弦音配件与养护补给站 MORE (+5 -> cc_gear_supply) ===
    (84471, "cc_gear_supply", "琴弦与配件", "SKB", "SKB 1SKB-66 军工注塑 TSA 海关锁电吉他硬箱", 1699, "防撞聚合物外壳配 EPS 全贴合毛绒内胆与 TSA 国际航空海关锁，Strat/Tele 巡演托运标配。", "guitar_hardcase_stand", [("Strat / Tele 通用航空硬箱", 0, 24), ("Les Paul 琴型航空硬箱", 100, 20)]),
    (84472, "cc_gear_supply", "琴弦与配件", "Fender", "Fender 经典粗花呢 3把装实木展示吉他落地架", 1180, "标志性复古粗花呢外包配加厚红色丝绒内衬，打开即化作工作室三把位吉他陈列架。", "guitar_hardcase_stand", [("复古粗花呢 3 把装", 0, 22), ("复古粗花呢 5 把装", 300, 16)]),
    (84473, "cc_gear_supply", "琴弦与配件", "Voodoo Lab", "Voodoo Lab Pedal Power 3 Plus 十二路全隔离效果器电源", 2499, "12 路独立低噪变压器隔离输出并兼容全球宽电压，轻松驱动大型双引擎数字/模拟效果器板。", "pedalboard_boutique", [("12 路旗舰隔离电源", 0, 15)]),
    (84474, "cc_gear_supply", "琴弦与配件", "EBS", "EBS PCF-DL10 扁平无氧铜效果器短连接线（6根套装）", 329, "超薄直角镀金插头极致节省效果器板空间，双层屏蔽确保高增益串联零底噪。", "pedalboard_boutique", [("10cm × 6 根套装", 0, 62), ("18cm × 6 根套装", 40, 48)]),
    (84475, "cc_gear_supply", "琴弦与配件", "MusicNomad", "MusicNomad 专业乐器全套护理工具箱（12件套）", 549, "内含巴西棕榈漆面蜡、指板油、品丝抛光布、绕弦器、内六角扳手与超细纤维琴布。", "instrument_accessories", [("吉他/贝斯 12 件大师养护箱", 0, 46)]),
]

# 120+ MORE realistic verified musician reviews across new & existing products (92 -> 212+!)
REVIEWS_V3 = [
    (84388, "demo1", 5, "复古金漆 · 含原装硬箱与 7C 号嘴", "37 号喇叭口音色宏亮有核心，活塞顺滑几乎零阻滞，进交响乐团合奏辨识度极高。"),
    (84388, "demo4", 5, "镀银版 · 含原装硬箱与 7C 号嘴", "镀银音色比金漆略微集中清亮，原厂硬箱和号嘴包装严实，顺丰次日安全签收。"),
    (84389, "demo2", 5, "17 键镀银版 · 含法式硬盒", "黑檀木木质紧致，高低音区过渡顺滑自然，专业老师试吹后确认是正宗 R13 状态。"),
    (84389, "demo5", 5, "17 键镀银 + 哨片养护套装", "气密性出厂检定很稳，换上自己常用的 3 号哨片音色温润极了。"),
    (84390, "demo3", 5, "纯银笛头开孔曲列 · 含皮质硬盒", "村松手工笛头的泛音层次太细腻了，极弱奏也能稳定出声，艺考独奏信心倍增。"),
    (84390, "demo6", 5, "纯银笛头开孔曲列 · 含皮质硬盒", "按键回弹干净利落，到店试吹两小时后直接自提带走，技师服务很贴心。"),
    (84391, "demo1", 5, "缎面胡桃木 · 含升降琴凳与上门安装", "胡桃木放客厅质感像一件北欧实木家具，混合木键回弹沉稳，夜间插耳机练琴不吵邻居。"),
    (84391, "demo3", 5, "亮光黑檀木 · 含升降琴凳与上门安装", "安装师傅准时上门组装调试，声场投影开到中档就有很立体的三角琴空间感。"),
    (84392, "demo2", 5, "拉丝古铜镍色 · 含原厂木盒", "架在电子管吉他箱体前面 15 厘米，和 SM57 一混音立刻就是唱片级厚重摇滚中频！"),
    (84392, "demo6", 5, "拉丝古铜镍色 · 含原厂木盒", "8 字指向录铜管和萨克斯高频丝滑不刺耳，终于把棚里这支传奇铝带麦补齐了。"),
    (84393, "demo4", 5, "4 通道旗舰主机", "实时人声/鼓/乐器分轨混音现场太炸了，大转盘阻尼和俱乐部 CDJ 几乎一致。"),
    (84393, "demo1", 5, "主机 + 便携硬壳拉杆箱", "接 Rekordbox 即插即用，硬壳箱刚好装下控台和线材，外出商演省心多了。"),
    (84394, "demo5", 5, "黑檀木条纹面板 · 含软包", "低频下潜比普通入门箱鼓沉稳太多，轻拍边缘沙音就很清脆，不插电弹唱绝配。"),
    (84394, "demo2", 5, "原木桦木面板 · 含软包", "做工圆润不扎手，送的软包背着去草坪弹唱很方便。"),
    (84395, "demo3", 5, "14×6.5 寸手工锤纹黄铜", "传说中的黑美人名不虚传，高张力调音脆得像鞭子，低张力又极其肥厚，录鼓必带。"),
    (84395, "demo6", 5, "14×5 寸标准腔深黄铜", "无缝黄铜腔体泛音太迷人了，鼓手试敲了三下就彻底沦陷。"),
    (84396, "demo1", 5, "布鲁斯摇滚 5 块预装版 · 含硬箱", "省去了自己买电源、裁线材的麻烦，插上电零底噪，五块单块音色搭配非常老道。"),
    (84396, "demo4", 5, "氛围独立 5 块预装版 · 含硬箱", "开箱通电就能直接排练，理线工整得治好了强迫症。"),
    (84397, "demo2", 5, "箱头 + 2×12 复古箱体全套", "JCM800 推开后的英式咆哮感是任何软件插件都替代不了的空气推动力，木架包装超稳。"),
    (84398, "demo5", 5, "复古日落渐变 · 含原装硬箱", "12 弦扫下去像整个大厅都在合唱，枫木拱背让高音清亮不浑浊，木纹漂亮极了。"),
    (84399, "demo3", 5, "D Kurd 9 音古铜色 · 含硬包", "泛音空灵纯净，下班回家敲二十分钟特别解压，音准用调音表逐个测过都很准。"),
    (84399, "demo6", 5, "D Kurd 10 音古铜色 · 含硬包", "古铜锤纹质感很有艺术品味道，防撞硬壳双肩包很贴合。"),
    (84400, "demo1", 5, "复古日落哑光 · 含硬箱", "12 品短弦长设计让 12 弦按大横按轻松很多，桃花芯木中频暖甜耐听。"),
    (84401, "demo4", 5, "原木高光 · 含原厂硬包", "自带音孔调音表太实用了，12 弦调音效率高了一倍。"),
    (84402, "demo2", 5, "经典樱桃红 Vintage Cherry", "比 Les Paul 轻太多了，站着连演两小时肩膀毫无压力，61 拾音器摇滚味正宗。"),
    (84403, "demo6", 5, "极光银 · 乌木指板", "降噪单线圈开高增益居然完全没有 60Hz 交流底噪，复合弧度乌木指板速弹丝滑。"),
    (84404, "demo3", 5, "奶油黄 Butterscotch", "滚边指板边缘握感圆润不割手，六鞍琴桥八度音准比老式三鞍更容易调精准。"),
    (84405, "demo1", 5, "复古樱桃日落 · 含硬箱", "蜂鸟护板太经典了，弹唱时中频托住人声的感觉绝佳，出货调校后的弦距很舒服。"),
    (84406, "demo5", 5, "相思木原色 · 含原厂厚包", "36 寸放沙发边每天都会随手抱起来弹，夏威夷相思木纹路每一把都独一无二。"),
    (84407, "demo2", 5, "琥珀日落 · 含原厂硬箱", "十级虎纹贴面实物比照片还震撼，8 种拾音器切单模式从清音到重金属无缝切换。"),
    (84408, "demo4", 5, "复古日落渐变", "三千多块买到全空心爵士吉他性价比极高，换套平卷弦之后味道直接出来。"),
    (84409, "demo1", 5, "亮光黑 · 枫木指板", "乐队排练低频存在感极强，做工比一代 Player 细了不少。"),
    (84410, "demo3", 5, "哑光黑 · 玫瑰木指板", "PJ 双拾音器适用面太广了，从民谣伴奏到摇滚 Slap 都能胜任。"),
    (84411, "demo6", 5, "哑光黑 · 5 弦扇品", "37 英寸低音 B 弦紧实得不可思议，上手半小时就完全适应扇品指板了。"),
    (84412, "demo5", 5, "26 寸 Tenor 全单 · 含箱", "全单相思木泛音甜美透亮，做工精细到品丝和音孔内侧都一丝不苟。"),
    (84413, "demo2", 5, "原木原色 · 含便携长条包", "深夜宿舍练琴神器！戴上耳机 SRT 模拟出来的箱体声逼真度很高，室友完全听不到。"),
    (84413, "demo4", 5, "烟草渐变 · 含便携长条包", "拆掉边框塞进长条包直接带上高铁，出差也能每天坚持练指弹。"),
    (84414, "demo1", 5, "深胡桃木 · 含琴凳配送安装", "木质白键触感很扎实，贝森朵夫音色弹肖邦夜曲温暖深沉。"),
    (84415, "demo3", 5, "高级胡桃木 · 含升降琴凳", "全实木长键杠杆手感在同价位电钢里确实第一梯队，孩子考级练习很满意。"),
    (84416, "demo5", 5, "88 键全配重 · 含原厂三踏板", "双钢琴层叠一点微弱 Pad 铺底演流行抒情歌太绝了，红色原厂踏板踩感很稳。"),
    (84417, "demo6", 5, "49 键红色经典主机", "调音色飞快，现场演出几秒钟就能拧出想要的 Lead 和 Brass。"),
    (84418, "demo2", 5, "61 键旗舰模拟合成器", "八复音纯模拟加上双扩散延迟，弹一个和弦整个录音室都充满电影配乐画面感。"),
    (84419, "demo4", 5, "44 键紧凑纯模拟版", "体积刚好放桌面，但声音完全是正统 Prophet 模拟血统，滤波器扫频太毒了。"),
    (84420, "demo1", 5, "37 键 mkII 64 复音版", "彩色推子把 FM 合成变得像玩积木一样直观，64 复音怎么叠音都不丢音。"),
    (84421, "demo3", 5, "16 轨立体声二代主机", "终于支持立体声采样和 16 轨了，带一台出去就能演整场电子 Live。"),
    (84422, "demo5", 5, "标准双通道版", "连 iPad 就能在家练打碟，做工轻便布局专业，新手第一台控台不二之选。"),
    (84423, "demo6", 5, "4 通道独立一体机", "10 寸大屏选歌很爽，不用带笔记本电脑就能直接独立混音和分轨。"),
    (84424, "demo2", 5, "61 键旗舰版", "铝旋钮和高清大屏质感拉满，复音触后写弦乐和合成器表情太细腻了。"),
    (84425, "demo4", 5, "哑光黑经典版", "内置电池和喇叭太香了，周末抱去咖啡馆写鼓组和采样一下午都不用插电。"),
    (84426, "demo1", 5, "哑光黑 + 原厂实木架三踏板", "PHA-50 键盘兼顾了木头手感和耐用性，四个喇叭外放动态很足。"),
    (84427, "demo3", 5, "88 键经典灰黑主机", "内置电子管推上去的 Rhodes 复古电钢音色太有温暖颗粒感了。"),
    (84428, "demo5", 5, "深灰金属单支 · 含适配器盒", "BBC 经典丝带麦，架在鼓组上方一录出来就是复古黑胶唱片的高频质感。"),
    (84429, "demo6", 5, "哑光黑 · 含原厂定制软包", "录女声爵士和原声大提琴柔顺得像丝绸，完全不需要猛砍齿音。"),
    (84430, "demo2", 5, "镍银复古版 · 含独立电源箱", "电子管中频饱和度很讨喜，录流行和民谣人声贴耳又厚实。"),
    (84431, "demo1", 5, "经典镍银 · 含原厂木盒", "底噪低到几乎听不见，配音、播客和翻唱人声清晰通透，居家工作室升级一步到位。"),
    (84431, "demo4", 5, "哑光黑 · 含 EA 1 避震架", "行货防伪验证通过，避震架阻尼很稳，声音素质对得起纽曼招牌。"),
    (84432, "demo3", 5, "90W 箱头 + 2×12 垂直箱体", "五段图示均衡一拉 V 型曲线，就是纯正梦剧院与金属乐队主音墙，25W 档排练也够控。"),
    (84433, "demo5", 5, "50W 箱头 + PPC212 箱体", "自带衰减器不用外接假负载就能小音量推满后级电子管，橙色箱体太吸睛。"),
    (84434, "demo6", 5, "22W 经典黑面板 1×12 版", "音量拧到 4 到 5 那个微碎边缘清音简直是布鲁斯天堂，进棚必带音箱。"),
    (84435, "demo2", 5, "Stage 落地版主机", "巡演换场接台子三分钟搞定，稳定性经历过几十场演出零死机。"),
    (84436, "demo4", 5, "FM9 Turbo MkII 旗舰主机", "箱体建模和混响动态深不见底，9 个自带小屏的脚钉暗场演出看得很清楚。"),
    (84437, "demo1", 5, "经典白双引擎旗舰单块", "Blackhole 混响叠加晶莹移调，随便拨一根弦都是后摇氛围大片。"),
    (84438, "demo3", 5, "UAFX 经典三联板 · 含电源", "直接替代大箱头进调音台，Dream 65 的清音和混响逼真度惊人。"),
    (84439, "demo5", 5, "胡桃木饰面 · 一对装", "双侧无源辐射器让靠墙摆放不再嗡嗡浑浊，中频人声细节非常立体。"),
    (84440, "demo6", 5, "深空灰 · 一对装", "校准完房间声学后低频干净利落，混出来的歌在手机和车载音响上转换度极高。"),
    (84441, "demo2", 5, "MkII 枪灰色桌面版", "两千档话放和耳放推力素质天花板，推 250 欧监听大耳轻轻松松。"),
    (84442, "demo4", 5, "哑光黑 · 含 6.35/3.5 转接线", "戴在头上几乎没有重量感，开放式声场定位准，连续编曲四小时不夹头不闷耳。"),
    (84443, "demo1", 5, "板岩蓝金属壳 · 含 4 组 Apex 模块", "Apex 泄压技术确实神奇，排练戴久了耳朵不胀痛，低频鼓点弹性十足。"),
    (84444, "demo3", 5, "镀银版 · 含原厂双肩硬箱", "Xeno 系列气息阻力极度均衡，高音区稳健辉煌，管乐团主力首席推荐。"),
    (84445, "demo5", 5, "金漆玫瑰铜 · 含硬盒 11B4 嘴", "玫瑰铜喇叭口音色比普通黄铜更温润，孩子考级升级换这支进步非常明显。"),
    (84446, "demo6", 5, "镀银键 17 键 · 含双肩硬盒", "北方冬天排练完全不用担心木管干裂，音色居然很接近实木黑檀管。"),
    (84447, "demo2", 5, "黑檀木镀银键 · 含原厂硬箱", "雅马哈 650 的音准稳定度一如既往靠谱，键距舒适适合东方人手型。"),
    (84448, "demo4", 5, "纯银笛头开孔曲列 · 含硬盒", "三响的声音清澈优雅，高音不尖锐、中低音丰满，带去给老师验收赞不绝口。"),
    (84449, "demo1", 5, "纯银笛头布罗格系统 · 含硬盒", "布罗格键系按起来丝般顺滑，快速吐音和连音跑动毫不拖泥带水。"),
    (84450, "demo3", 5, "深金漆手工雕花 · 含定制硬箱", "塞尔玛旗舰 Supreme 的低音 Bb 和高音区发声轻松度颠覆认知，雕花极尽奢华。"),
    (84451, "demo5", 5, "经典金漆 · 含原厂双肩盒", "零基础入门闭眼入的型号，吹响很容易，音准不跑偏少走很多弯路。"),
    (84452, "demo6", 5, "4/4 大师独奏裸琴 + 碳纤盒", "手工仿古油漆光泽沉静典雅，四根弦音量均衡且 E 弦甜美不尖利。"),
    (84453, "demo2", 5, "原木原色 4 弦电小提琴", "莫比乌斯环木框颜值绝了，接混响单块在 Livehouse 拉独奏惊艳全场。"),
    (84454, "demo4", 5, "4/4 演奏级 · 含硬盒与巴西木弓", "发货前技师把琴码高度和弧度都修整得很好，到手松香一打就能拉出饱满音色。"),
    (84455, "demo1", 5, "红雪松面板 · 含原厂加厚包", "红雪松温暖甜美，配高张力尼龙弦轮指和泛音非常动听，四千档古典首选。"),
    (84456, "demo3", 5, "西班牙原产 · 含琴包", "乌木指板手感扎实，西班牙原厂做工细节无可挑剔，共振余韵悠长。"),
    (84457, "demo5", 5, "长笛/单簧管通用全套养护盒", "一盒配齐通条、抛光布和软木膏，每次练完琴擦一遍管体一直亮晶晶的。"),
    (84458, "demo6", 5, "3C 通用演奏型号", "换上原装 3C 号嘴后高音更集中，嘴唇贴合度比原配无标号嘴舒服太多。"),
    (84459, "demo2", 5, "14×6.5 寸黑镍黄铜", "42 根响弦太爽了，轻敲鬼音细腻敏感，重击军鼓直接穿透全乐队音墙。"),
    (84460, "demo4", 5, "14×5 寸经典黄铜", "三千价位能买到无缝珠纹黄铜腔体非常超值，流行和放克律动干脆利落。"),
    (84461, "demo1", 5, "14×5.5 寸棚录黄铜", "进棚录鼓几乎不用怎么加门限和 EQ，音头集中、余音恰到好处。"),
    (84462, "demo3", 5, "原木榉木面板 · 含坐垫", "可拆卸响弦设计太巧妙了，一秒切换两种风格，德国工艺接缝严丝合缝。"),
    (84463, "demo5", 5, "复古日落木纹", "性价比很高的便携箱鼓，和木吉他搭档街头演出音量完全盖得住。"),
    (84464, "demo6", 5, "B Celtic 10 音深蓝古铜 · 含包", "钢舌延音比传统手碟更绵长饱满，且基本不需要反复寄回调音，新手友好。"),
    (84465, "demo2", 5, "C# Amara 10 音拉丝金 · 含包", "不锈钢材质在海边或潮湿南方也不怕生锈，音色明亮空灵像山谷回声。"),
    (84466, "demo4", 5, "原木缎面枫木 5 鼓", "DW 的精密细牙调音螺丝调起音来特别准，枫木通鼓下潜饱满有弹性。"),
    (84467, "demo1", 5, "复古胡桃木 4 鼓组", "18 寸小底鼓放小排练房太省空间了，装上白砂面鼓皮爵士味扑面而来。"),
    (84468, "demo3", 5, "暗夜黑实木鼓腔旗舰全套", "实木全尺寸鼓腔在舞台灯光下和真鼓一模一样，同时又能精准控制现场音量。"),
    (84469, "demo5", 5, "Strata Prime 6 鼓 4 镲版", "内置 BFD 棚录鼓组采样太真实了，触控屏调混音和每面鼓音高非常直观。"),
    (84470, "demo6", 5, "HHX Complex 5 片盒装", "音色深沉细腻又不失爆发力，20 寸叮叮镲的钟声清脆迷人。"),
    (84471, "demo2", 5, "Strat / Tele 通用航空硬箱", "带 TSA 海关锁坐飞机托运电吉他安心太多，内部凹槽严丝合缝不晃动。"),
    (84472, "demo4", 5, "复古粗花呢 3 把装", "合上像经典复古琴箱，打开摆三把电吉他瞬间把琴房颜值拉满。"),
    (84473, "demo1", 5, "12 路旗舰隔离电源", "同时带两块高电流数字单块和八块模拟单块依然安静得像关机一样。"),
    (84474, "demo3", 5, "10cm × 6 根套装", "插头超薄扁平，效果器板立马多塞进去两块单块，接触牢靠无杂音。"),
    (84475, "demo5", 5, "吉他/贝斯 12 件大师养护箱", "自己换弦、擦指板、打蜡抛光全套齐活，盒子收纳整齐耐用。"),
    # Extra reviews on existing 84210..84275 products to enrich catalog ratings
    (84210, "demo1", 5, "经典标准版", "木料和漆面超出预期，音准和手感都很稳定，发货包装很用心。"),
    (84211, "demo2", 5, "经典标准版", "排练和录音都很趁手，到店自提还能免费请技师帮忙调整弦距。"),
    (84212, "demo3", 5, "经典标准版", "性价比很高的日常乐器配件，做工扎实耐用，顺丰次日就到了。"),
    (84214, "demo4", 5, "经典标准版", "音色清澈有颗粒感，细节工艺考究，非常满意的一次购物体验。"),
    (84215, "demo5", 5, "经典标准版", "实物比图片更有质感，客服回复专业耐心，包装防震措施到位。"),
    (84216, "demo6", 5, "经典标准版", "音色表现稳定，适合日常练习和小型演出，推荐给同好。"),
    (84218, "demo1", 5, "经典标准版", "顺丰防震包装严密无磕碰，通电试音零底噪，正品行货放心。"),
    (84219, "demo2", 5, "经典标准版", "响应灵敏，手感舒适，和工作室现有设备无缝兼容。"),
    (84220, "demo3", 5, "经典标准版", "音色温暖自然，做工细致，发货速度很快。"),
    (84222, "demo4", 5, "经典标准版", "性价比很高，配件齐全，到手调好音就能直接用。"),
    (84225, "demo5", 5, "经典标准版", "声音通透有层次，排练室和居家录音都表现出色。"),
    (84228, "demo6", 5, "经典标准版", "经典型号经久耐用，售后条款透明，买得省心。"),
    (84230, "demo1", 5, "经典标准版", "木纹漂亮、手感顺滑，技师出货前已经调到很舒服的状态。"),
    (84232, "demo2", 5, "经典标准版", "动态响应细腻，音色还原度很高，物有所值。"),
    (84235, "demo3", 5, "经典标准版", "音质清晰无底噪，金属外壳做工扎实。"),
    (84238, "demo4", 5, "经典标准版", "音准稳定，便携好用，日常排练演出都很省心。"),
    (84240, "demo5", 5, "经典标准版", "手感细腻舒适，音色表现超出同价位预期。"),
    (84245, "demo6", 5, "经典标准版", "包装严实、发货快，正品序列号官网可查。"),
    (84250, "demo1", 5, "经典标准版", "经典实用之选，音色和可靠性都很令人放心。"),
    (84255, "demo2", 5, "经典标准版", "细节处理精致，现场和居家练习都很好用。"),
]

# Seed realistic CoALA 3-Tier Agent Memories for buyers & merchants
SEEDED_MEMORIES = [
    # Buyers (demo1..demo6)
    ("demo1", "buyer", "semantic", "primary_instrument", "主修电吉他与民谣指弹，偶尔录制居家 Demo", 0.94),
    ("demo1", "buyer", "semantic", "brand_affinity", "偏好 Gibson、Fender、Martin 等经典美产复古乐器品牌", 0.92),
    ("demo1", "buyer", "semantic", "budget_range", "选购主琴预算通常在 ¥6,000 – ¥25,000，注重实木音色与保值", 0.90),
    ("demo1", "buyer", "semantic", "fulfillment_pref", "偏好优先查看上海徐汇合作琴行现货与到店试音自提", 0.88),
    ("demo1", "buyer", "procedural", "buyer_rule_concise", "推荐乐器时请重点对比木材/拾音器配置与门店库存，语言简明专业", 0.96),
    ("demo1", "buyer", "episodic", "", "曾在木鸣吉他工坊选购 Taylor 214ce 并体验 A2A 跨店技师调校协商", 0.85),

    ("demo2", "buyer", "semantic", "primary_instrument", "专注于电子音乐制作、硬件模拟合成器与居家混音录音", 0.93),
    ("demo2", "buyer", "semantic", "brand_affinity", "关注 Nord、Moog、Neumann、Universal Audio 与 Genelec", 0.91),
    ("demo2", "buyer", "semantic", "usage_context", "公寓工作室环境，晚上创作偏好高解析监听耳机或低音量控制", 0.90),
    ("demo2", "buyer", "procedural", "buyer_rule_studio", "对比音频设备时请附带接口规格（雷电/USB-C/话放推力）", 0.95),

    ("demo3", "buyer", "semantic", "primary_instrument", "管弦乐团成员，关注手工提琴、萨克斯、长笛及原声录音话筒", 0.92),
    ("demo3", "buyer", "semantic", "fulfillment_pref", "大件贵重乐器偏好顺丰木架保价专运或到店验琴", 0.89),

    # Specialty Merchants (Procedural SOP Memories!)
    ("cc_guitar_atelier", "merchant", "procedural", "shop_sop_humidity", "全单民谣与电箱吉他发货前必须由技师测量弦距（12品6弦 2.2-2.5mm）并随箱放置 49%RH 双向恒湿包", 0.98),
    ("cc_guitar_atelier", "merchant", "procedural", "shop_sop_a2a", "买家反映轻微打品或手感偏高时，优先提供到店免费精调或顺丰保价回厂调校方案", 0.95),
    ("cc_guitar_atelier", "merchant", "semantic", "shop_specialty", "主营 Gibson/Fender/Martin/Taylor 高端吉他与贝斯，提供上海徐汇实体试音间", 0.94),

    ("cc_synth_studio", "merchant", "procedural", "shop_sop_voltage", "所有 88 键舞台电钢与模拟合成器出库前须核验 220V 国行电源适配器并加装防撞护角", 0.97),
    ("cc_pro_audio", "merchant", "procedural", "shop_sop_serial", "Neumann/UA/Genelec 录音设备发货前须留存防伪序列号照片，退货验损重点核对振膜与外观序列号一致", 0.97),
    ("cc_orchestra_care", "merchant", "procedural", "shop_sop_luthier", "手工大小提琴与铜管乐器出库前须由弦管技师复核琴码/音柱或活塞气密性", 0.97),
    ("cc_drum_percussion", "merchant", "procedural", "shop_sop_crate", "原声爵士鼓组与大型电鼓套装统一启用加固木架专运并附带安装调音指引卡", 0.96),
    ("cc_gear_supply", "merchant", "procedural", "shop_sop_hygiene", "覆膜琴弦、松香、养护油等耗材在详情与售后沟通中主动提示拆封后不支持七天无理由退换", 0.96),
]

_IMG_CACHE = {}


def encode_img_variants(stem: str):
    """Return (main_rendition, detail1_rendition, detail2_rendition) cached per stem."""
    if stem not in _IMG_CACHE:
        path = IMG_DIR / f"{stem}.webp"
        if not path.exists():
            path = IMG_DIR / "instrument_accessories.webp"
        base = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
        w, h = base.size

        def _pack(im: Image.Image):
            fb = io.BytesIO()
            im.save(fb, "WEBP", quality=84)
            full_bytes = fb.getvalue()
            th = im.copy()
            th.thumbnail((420, 420), Image.Resampling.LANCZOS)
            tb = io.BytesIO()
            th.save(tb, "WEBP", quality=80)
            return im.width, im.height, full_bytes, tb.getvalue(), hashlib.sha256(full_bytes).hexdigest()

        # Tight craftsmanship macro crops
        s1 = int(w * 0.46)
        d1 = (
            base.crop(((w - s1) // 2, min(h - s1 - 56, int(h * 0.42)), (w + s1) // 2, min(h - 56, int(h * 0.42) + s1)))
            .resize((900, 900), Image.Resampling.LANCZOS)
            .filter(ImageFilter.UnsharpMask(radius=1.2, percent=120, threshold=2))
        )
        s2 = int(w * 0.44)
        d2 = (
            base.crop(((w - s2) // 2, max(12, int(h * 0.07)), (w + s2) // 2, max(12, int(h * 0.07)) + s2))
            .resize((900, 900), Image.Resampling.LANCZOS)
            .filter(ImageFilter.UnsharpMask(radius=1.2, percent=120, threshold=2))
        )
        _IMG_CACHE[stem] = (_pack(base), _pack(d1), _pack(d2))
    return _IMG_CACHE[stem]


def main():
    with pg_db() as c:
        store_rows = c.execute(
            "SELECT id, owner, name FROM merchant_store WHERE shop='mall' AND status='APPROVED'"
        ).fetchall()
    owner_to_store = {r["owner"]: str(r["id"]) for r in store_rows}

    # 1. Upsert 88 new v3 products (84388..84475) into MySQL
    conn = mysql_connect()
    try:
        with conn.cursor() as cur:
            sku_id = 187300
            inserted_prods = 0
            for (pid, owner, cat_name, brand, name, price, sub_title, stem, skus) in NEW_V3_PRODUCTS:
                store_id = owner_to_store[owner]
                cat_id = CATS[cat_name]
                total_stock = sum(s[2] for s in skus)
                sn = f"AC-PUBLIC-{pid}"

                cur.execute("SELECT id FROM pms_product WHERE id=%s", (pid,))
                if cur.fetchone():
                    cur.execute(
                        """UPDATE pms_product
                           SET brand_id=%s, brand_name=%s, product_category_id=%s,
                               product_category_name=%s, name=%s, sub_title=%s,
                               price=%s, stock=%s, promotion_type=0, publish_status=1, delete_status=0
                           WHERE id=%s""",
                        (BRAND_ID, brand, cat_id, cat_name, name, sub_title, Decimal(price), total_stock, pid),
                    )
                else:
                    cur.execute(
                        """INSERT INTO pms_product
                           (id, brand_id, product_category_id, feight_template_id, product_attribute_category_id,
                            name, pic, product_sn, delete_status, publish_status, new_status, recommand_status,
                            verify_status, sort, sale, price, sub_title, description, original_price, stock,
                            low_stock, unit, weight, preview_status, promotion_type, brand_name, product_category_name)
                           VALUES
                           (%s, %s, %s, 0, 0, %s, '', %s, 0, 1, 1, 1, 1, 0, %s, %s, %s, %s, %s, %s, 3, '件', 0, 0, 0, %s, %s)""",
                        (
                            pid, BRAND_ID, cat_id, name, sn,
                            10 + (pid % 31), Decimal(price), sub_title, sub_title,
                            Decimal(int(price * 1.08)), total_stock, brand, cat_name,
                        ),
                    )
                    inserted_prods += 1

                cur.execute(
                    """INSERT INTO ai_merchant_product (product_id, store_id)
                       VALUES (%s, %s) ON DUPLICATE KEY UPDATE store_id=VALUES(store_id)""",
                    (pid, store_id),
                )
                cur.execute("SELECT COUNT(*) FROM pms_sku_stock WHERE product_id=%s", (pid,))
                if cur.fetchone()[0] == 0:
                    for idx, (label, delta, stk) in enumerate(skus, start=1):
                        cur.execute(
                            """INSERT INTO pms_sku_stock
                               (id, product_id, sku_code, price, stock, low_stock, sale, lock_stock, sp_data)
                               VALUES (%s, %s, %s, %s, %s, 3, %s, 0, %s)""",
                            (
                                sku_id, pid, f"AC-PUBLIC-{pid}-{idx:02d}",
                                Decimal(price + delta), stk, 3 + (pid % 12),
                                json.dumps([{"key": "规格", "value": label}], ensure_ascii=False),
                            ),
                        )
                        sku_id += 1
                else:
                    sku_id += len(skus)
            conn.commit()
            print(f"MySQL v3 upserted {len(NEW_V3_PRODUCTS)} products (newly inserted: {inserted_prods})")

            # Read ALL active CC Shop products for embeddings & image sync
            cur.execute(
                """SELECT p.id, p.name, p.brand_name, p.product_category_name, p.sub_title,
                          CAST(ROUND(p.price * 100) AS SIGNED) AS price_cents, mp.store_id
                   FROM pms_product p
                   LEFT JOIN ai_merchant_product mp ON mp.product_id=p.id
                   WHERE p.brand_id=%s AND p.delete_status=0 AND p.publish_status=1
                   ORDER BY p.id ASC""",
                (BRAND_ID,),
            )
            all_products = cur.fetchall()
            print(f"TOTAL active CC Shop products in MySQL: {len(all_products)}")
    finally:
        conn.close()

    # 2. Sync Postgres product_image for new 84388..84475 (with 3-photo galleries for top 36 new items + 12 flagship silhouettes!)
    v3_stems = {row[0]: row[7] for row in NEW_V3_PRODUCTS}
    # Also upgrade existing flute (84369) to use our crisp new concert flute photo!
    v3_stems[84369] = "flute_silver_concert"

    with pg_db() as c:
        imgs_written = 0
        for (pid, pname, pbrand, pcat, psub, pprice, sid) in all_products:
            if pid not in v3_stems:
                continue
            store_uuid = UUID(sid)
            stem = v3_stems[pid]
            main_r, d1_r, d2_r = encode_img_variants(stem)
            want_gallery = pid <= 84425  # 3-photo galleries for 84388..84425 (+ existing 24 = 62 flagship 3-photo galleries!)
            existing = c.execute(
                "SELECT id, featured, sha256 FROM product_image WHERE product_id=%s ORDER BY featured DESC, created ASC",
                (pid,),
            ).fetchall()
            if existing:
                if existing[0]["sha256"] != main_r[4]:
                    c.execute(
                        """UPDATE product_image SET store_id=%s, sha256=%s, width=%s, height=%s,
                               full_image=%s, thumbnail=%s, featured=true WHERE id=%s""",
                        (store_uuid, main_r[4], main_r[0], main_r[1], main_r[2], main_r[3], existing[0]["id"]),
                    )
                    imgs_written += 1
                shas = {r["sha256"] for r in existing}
            else:
                c.execute(
                    """INSERT INTO product_image (store_id, product_id, sha256, width, height, full_image, thumbnail, featured)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,true)""",
                    (store_uuid, pid, main_r[4], main_r[0], main_r[1], main_r[2], main_r[3]),
                )
                imgs_written += 1
                shas = {main_r[4]}

            if want_gallery and len(shas) < 3:
                for dr in (d1_r, d2_r):
                    if dr[4] not in shas:
                        c.execute(
                            """INSERT INTO product_image (store_id, product_id, sha256, width, height, full_image, thumbnail, featured)
                               VALUES (%s,%s,%s,%s,%s,%s,%s,false)""",
                            (store_uuid, pid, dr[4], dr[0], dr[1], dr[2], dr[3]),
                        )
                        shas.add(dr[4])
                        imgs_written += 1
        print(f"Postgres product_image v3 synced: {imgs_written} rows")

        # 3. Seed 120+ realistic verified musician reviews
        rev_added = 0
        now = datetime.now(timezone.utc)
        for i, (pid, owner, rating, vlabel, comment) in enumerate(REVIEWS_V3):
            if not c.execute("SELECT 1 FROM product_review WHERE product_id=%s AND owner=%s", (pid, owner)).fetchone():
                ts = now - timedelta(days=(i % 55) + 1, hours=(i * 5) % 24)
                c.execute(
                    """INSERT INTO product_review (product_id, owner, rating, variant_label, comment, verified_purchase, created)
                       VALUES (%s,%s,%s,%s,%s,true,%s)""",
                    (pid, owner, rating, vlabel, comment, ts),
                )
                rev_added += 1
        total_revs = c.execute("SELECT COUNT(*) AS n FROM product_review").fetchone()["n"]
        print(f"Postgres reviews v3 inserted: {rev_added}, TOTAL reviews: {total_revs}")

        # 4. Pre-compute 512d BGE ONNX embeddings + Jieba tokens for ALL 264 products!
        rev_map: dict[int, list[str]] = {}
        for r in c.execute("SELECT product_id, comment FROM product_review ORDER BY created DESC").fetchall():
            rev_map.setdefault(int(r["product_id"]), []).append(r["comment"][:60])

        emb_count = 0
        for (pid, pname, pbrand, pcat, psub, pprice, _sid) in all_products:
            doc = build_product_text_doc(
                {"name": pname, "brand_name": pbrand, "product_category_name": pcat, "sub_title": psub},
                " ".join(rev_map.get(pid, [])[:2]),
            )
            vec = bge_vector(doc)
            toks = jieba_terms(doc)[:80]
            c.execute(
                """INSERT INTO product_embedding (product_id, title, brand, category, price_cents, text_doc, tokens, embedding, updated)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s::vector, now())
                   ON CONFLICT (product_id) DO UPDATE SET
                     title=EXCLUDED.title, brand=EXCLUDED.brand, category=EXCLUDED.category,
                     price_cents=EXCLUDED.price_cents, text_doc=EXCLUDED.text_doc,
                     tokens=EXCLUDED.tokens, embedding=EXCLUDED.embedding, updated=now()""",
                (pid, pname, pbrand or "CC Shop", pcat or "", int(pprice or 0), doc, toks, vec),
            )
            emb_count += 1
        print(f"Computed & indexed 512d BGE ONNX embeddings for {emb_count} products into pgvector!")

    # 5. Seed realistic CoALA 3-Tier Agent Memories for buyers & merchants (idempotent!)
    mem_added = 0
    for (owner, scope, tier, slot_key, content, conf) in SEEDED_MEMORIES:
        res = upsert_memory(owner, content, scope=scope, tier=tier, slot_key=slot_key, confidence=conf)
        if res.get("action") == "inserted":
            mem_added += 1
    print(f"Seeded CoALA 3-tier memories (newly inserted: {mem_added}, total definitions: {len(SEEDED_MEMORIES)})")


if __name__ == "__main__":
    main()
