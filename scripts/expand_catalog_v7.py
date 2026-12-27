#!/usr/bin/env python3
"""Idempotent Catalog Expansion v7 (500+ Milestone: Symphonic Double-Reeds, Tuba, Guqin, Studio Desks & Flagship Classics):
- Expands CC Shop from 462 -> 512 authentic instruments & pro audio products (IDs 84674..84723)
- Utilizes 5 new iconic studio photos (75 total studio WebPs!):
  Conservatory Grenadilla Oboe, Curly Maple Bassoon, 4-Valve Concert Tuba, Traditional Lacquered Guqin, Walnut Studio Producer Desk
- Expands verified musician reviews from 506 -> 600+
- Adds +30 flagship 3-photo macro galleries (192 flagship 3-photo products total!)
- Re-computes & indexes 512d BGE ONNX embeddings + Jieba tokens for ALL 512 products in pgvector!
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

# 50 MORE real musical instruments & pro audio products (84674..84723 -> 512 total!)
NEW_V7_PRODUCTS = [
    # === 5 NEW SILHOUETTE FLAGSHIPS (84674..84678) ===
    (84674, "cc_orchestra_care", "管弦与打击乐", "Loree", "F. Lorée Royal 巴黎手工非洲乌木全自动专业交响双簧管", 69800, "法国巴黎百年传奇名厂精选十年自然风干非洲黑檀木配全镀银保守派联动键系，世界顶团首席音色。", "oboe_grenadilla_wood", [("半自动黑檀木巴黎原厂版 · 含真皮硬盒", 0, 2)]),
    (84675, "cc_orchestra_care", "管弦与打击乐", "Fox", "Fox Renard 240 美产卷曲枫木专业演奏级德式大管巴松", 64800, "美国印第安纳原厂手工打磨高密度高山枫木配高 D/E 键与双银质吹管，音色浑厚圆润穿透力强。", "bassoon_maple_concert", [("德式 240 专业演奏版 · 含双吹管硬箱", 0, 2)]),
    (84676, "cc_orchestra_care", "管弦与打击乐", "Miraphone", "Miraphone 186-4U 德国手工四转阀降B调交响乐团大号", 68800, "德国巴伐利亚手工锤制黄铜 450mm 喇叭口与 3B 静音球铰转阀，深沉如海的纯正德式低音铜管。", "tuba_concert_brass", [("4 转阀黄铜清漆 · 含滚轮硬箱", 0, 2)]),
    (84677, "cc_orchestra_care", "管弦与打击乐", "钧天坊", "北京钧天坊 仲尼式百年老杉木纯鹿角霜生漆演奏古琴", 19800, "精选百年老房梁杉木面板配纯天然鹿角霜灰胎与大漆推光工艺，散音松沉旷远、泛音清越如珠。", "guqin_traditional_lacquer", [("栗壳色仲尼式演奏级 · 含定制琴盒", 0, 5), ("黑漆伏羲式演奏级 · 含定制琴盒", 1200, 4)]),
    (84678, "cc_pro_audio", "音频与效果器", "Zaor", "Zaor MIZA 88 XL 胡桃木专业 88键抽拉编曲与母带工作台", 12800, "专为 88 键全配重主键盘打造超强承重抽拉托盘配双 4U 机架位与声学理线槽，编曲工作室颜值核心。", "studio_desk_workstation", [("黑胡桃木配哑光黑 · 含 8U 机架位", 0, 7), ("橡木原木灰配哑光白", 0, 6)]),

    # === 交响双簧管 / 巴松 / 大号 / 古琴 深度扩充 (+15 -> cc_orchestra_care) ===
    (84679, "cc_orchestra_care", "管弦与打击乐", "Yamaha", "Yamaha YOB-431M 树脂内衬防开裂非洲乌木进阶双簧管", 22800, "创新 Duet+ 内衬工艺大幅降低秋冬干燥导致的木管开裂风险，同时完整保留乌木温润共鸣。", "oboe_grenadilla_wood", [("半自动 Duet+ 进阶版 · 含硬盒", 0, 6)]),
    (84680, "cc_orchestra_care", "管弦与打击乐", "Marigaux", "Marigaux 901 法国巴黎手工黑檀木交响独奏双簧管", 59800, "标志性丝绒般暗暖深邃的法式双簧管音色，音乐学院教授与交响乐团高出镜率传奇型号。", "oboe_grenadilla_wood", [("901 经典半自动黑檀木版", 0, 2)]),
    (84681, "cc_orchestra_care", "管弦与打击乐", "Yamaha", "Yamaha YOB-241 入门级高稳定 ABS 树脂管乐团双簧管", 11800, "精准模拟专业双簧管指法与按键阻尼，耐温湿度变化且易吹奏，青少年管乐团启蒙稳健之选。", "oboe_grenadilla_wood", [("ABS 树脂镀银键入门版", 0, 11)]),
    (84682, "cc_orchestra_care", "管弦与打击乐", "Fox", "Fox Renard 41 高强度合成树脂学生乐团德式大管巴松", 36800, "防潮防裂高密度合成管体配专业级镀银联动键系，欧美与国内中小学管乐团公认最耐造巴松。", "bassoon_maple_concert", [("41 型树脂镀银键 · 含双肩硬箱", 0, 5)]),
    (84683, "cc_orchestra_care", "管弦与打击乐", "Schreiber", "W. Schreiber S16 德国原产高山枫木进阶演奏大管巴松", 48800, "德国百年制管工艺配手工调校音孔，中低音区醇厚饱满且各音区音准极其均衡。", "bassoon_maple_concert", [("S16 德产枫木进阶版 · 含硬盒", 0, 3)]),
    (84684, "cc_orchestra_care", "管弦与打击乐", "Yamaha", "Yamaha YBB-321WC 四立键活塞降B调管乐团标准大号", 39800, "直立四活塞设计带来清澈集中的低频投射，适合音乐院校与行进/交响管乐团常规主力。", "tuba_concert_brass", [("4 立键黄铜清漆 · 含原厂拉杆箱", 0, 4)]),
    (84685, "cc_orchestra_care", "管弦与打击乐", "Eastman", "Eastman EBB534 4/4 四前活塞美式宽阔管径降B调大号", 34800, "前推四活塞人性化握持与宽阔美式喇叭口，中低频共鸣丰沛且强弱动态切换自如。", "tuba_concert_brass", [("4 前活塞金漆版 · 含滚轮箱", 0, 5)]),
    (84686, "cc_orchestra_care", "管弦与打击乐", "Yamaha", "Yamaha YEP-642S Neo 英国风格镀银四键补偿次中音号上低音号", 38800, "配备全补偿系统解决低音区音准偏差，甜美丝滑的英式铜管独奏与合奏灵魂声音。", "tuba_concert_brass", [("全镀银 Neo 642S · 含原厂硬箱", 0, 4)]),
    (84687, "cc_orchestra_care", "管弦与打击乐", "扬州南风", "扬州南风古琴 伏羲式河南兰考桐木纯生漆进阶练习古琴", 4980, "精选自然风干五年桐木配传统八宝灰胎生漆工艺，抗指适中不打板，零基础入门一步到位。", "guqin_traditional_lacquer", [("经典黑漆伏羲式 · 含加厚琴囊", 0, 18), ("紫栗色仲尼式 · 含加厚琴囊", 0, 14)]),
    (84688, "cc_orchestra_care", "管弦与打击乐", "虞山琴社", "苏州虞山琴社 蕉叶式老梧桐青铜韵名家监制收藏古琴", 29800, "传统蕉叶式繁复精雕轮廓配十年老杉木与青铜斑大漆工艺，音色古朴苍润、韵味绵长。", "guqin_traditional_lacquer", [("蕉叶式大漆收藏版 · 含实木琴箱", 0, 3)]),
    (84689, "cc_orchestra_care", "管弦与打击乐", "敦煌牌", "敦煌牌 695T 天真元韵 专业演奏级酸枝木 21弦古筝", 7280, "上海敦煌中高端人气标杆款，精选印尼红酸枝配特级兰考泡桐音板，考级独奏高通过率。", "guzheng_traditional", [("红酸枝演奏版 · 含原厂筝架", 0, 12)]),
    (84690, "cc_orchestra_care", "管弦与打击乐", "Yamaha", "Yamaha YCL-650 日本原产黑檀木专业管乐团降B调单簧管", 12800, "精选黑檀木配 Custom SEV 风格内膛设计，音色温暖集中、高音区清晰不刺耳。", "clarinet_ebony_silver", [("黑檀木镀银键 · 含双肩硬盒", 0, 11)]),
    (84691, "cc_orchestra_care", "管弦与打击乐", "Yamaha", "Yamaha YTS-62III 日本原产专业演奏级次中音萨克斯", 25800, "配 62 型专业脖管与手工雕花喇叭口，爵士独奏与现代流行管乐组常青主力。", "alto_saxophone_brass", [("金漆手工雕花次中音 · 含硬盒", 0, 6)]),
    (84692, "cc_orchestra_care", "管弦与打击乐", "Eastman", "Eastman VL305 欧料手工复古油漆 4/4 进阶独奏小提琴", 11800, "精选波斯尼亚虎纹枫木背板与阿尔卑斯云杉面板手工削制，泛音华丽灵敏。", "violin_outfit", [("4/4 手工复古油漆 · 含轻体盒", 0, 8)]),
    (84693, "cc_orchestra_care", "管弦与打击乐", "Hohner", "Hohner CX12 Black 德国一体化人体工学快速拆洗半音阶口琴", 1899, "创新免螺丝 5 秒拆装结构与超高气密性一体外壳，爵士与流行独奏反应凌厉。", "harmonica_chromatic_silver", [("经典黑 12 孔 C 调", 0, 22)]),

    # === 工作室家具 / 音频旗舰 / 声卡话放 (+12 -> cc_pro_audio) ===
    (84694, "cc_pro_audio", "音频与效果器", "Output", "Output Platform 美式桦木极简 9U 机架编曲制作人工作桌", 9800, "极简北欧原木风格配 9U 内嵌机架槽、隐藏式走线槽与可选键盘托盘，居家工作室升级首选。", "studio_desk_workstation", [("天然原木白桦色 · 含键盘抽屉", 0, 9), ("烟熏深胡桃木色 · 含键盘抽屉", 400, 8)]),
    (84695, "cc_pro_audio", "音频与效果器", "Zaor", "Zaor Croce Stand 36 实木樱桃木配隔离垫专业监听音箱脚架（一对）", 2680, "内置 AERstop 声学隔振缓冲层与配重实木立柱，有效抑制地面低频传导与箱体晃动。", "studio_desk_workstation", [("樱桃木配哑光黑 · 92cm 一对", 0, 16)]),
    (84696, "cc_pro_audio", "音频与效果器", "Universal Audio", "Universal Audio Apollo Twin X DUO Gen 2 桌面双话放声卡", 8699, "新一代 24-bit/192kHz 转换器配双 Unison 话放与实时 UAD 插件处理，支持 Sonarworks 校准。", "audio_interface", [("Gen 2 Essentials+ 双核版", 0, 17)]),
    (84697, "cc_pro_audio", "音频与效果器", "Audient", "Audient iD44 MKII 旗舰四通道英式调音台话放 20进24出声卡", 4699, "四枚源自 ASP8024 旗舰控台的 A 类话放配双 ADAT 光纤扩展与全金属桌面控台手感。", "audio_interface", [("iD44 MKII 四话放旗舰版", 0, 14)]),
    (84698, "cc_pro_audio", "音频与效果器", "Neumann", "Neumann TLM 103 Studio Set 德国原产经典低底噪人声电容话筒", 9680, "仅 7dB-A 超低自噪声配源自 U 87 的经典大振膜音头，现代播客、配音与流行人声标杆。", "condenser_mic_studio", [("经典镍银 · 含原厂 EA1 防震架", 0, 14), ("哑光黑 · 含原厂 EA1 防震架", 0, 11)]),
    (84699, "cc_pro_audio", "音频与效果器", "Focal", "Focal Solo6 ST6 法国原产铍高音旗舰 6.5英寸母带监听音箱（单只）", 12800, "法国手工反转纯铍球顶高音配 Focus 模式一键切换单声道全频参考，声场立体感惊人。", "studio_monitors_pair", [("深红实木侧板 · 单只装", 0, 8)]),
    (84700, "cc_pro_audio", "音频与效果器", "Empirical Labs", "Empirical Labs EL8-X Distressor 传奇多特性模拟人声鼓组压缩器", 14800, "涵盖复古光电、1176 Nuke 与温暖谐波失真染色，几乎所有世界顶级录音棚机架常驻王牌。", "studio_outboard_preamp", [("EL8-X 带英式模式旗舰单通道", 0, 5)]),
    (84701, "cc_pro_audio", "音频与效果器", "Zoom", "Zoom LiveTrak L-12 十二通道便携现场混音与 14轨 SD 录音台", 5299, "同时支持 5 路独立定制耳机监听混音与无需电脑直接录进 SD 卡，乐队排练与播客录制神器。", "mixing_console_analog", [("L-12 十二通道现场录音台", 0, 13)]),
    (84702, "cc_pro_audio", "音频与效果器", "Fractal Audio", "Fractal Audio FM9 Mark II Turbo 旗舰九踩钉舞台音箱模拟综合效果器", 15800, "搭载 Cygnus X-3 核心物理建模配九枚高亮度自定义脚钉屏，顶级巡演吉他手直进 PA 标杆。", "multi_effects_board", [("FM9 Mk II Turbo 旗舰版", 0, 7)]),
    (84703, "cc_pro_audio", "音频与效果器", "Walrus Audio", "Walrus Audio ACS1 MKII 立体声多箱模双通道直录与耳机练琴单块", 2999, "支持左右声道混搭不同经典电子管音箱与自定义 IR，自带高清彩屏与零延迟耳机静音输出。", "guitar_pedal", [("ACS1 MKII 立体声箱模单块", 0, 16)]),
    (84704, "cc_pro_audio", "音频与效果器", "Sennheiser", "Sennheiser HD 650 经典温暖开放式发烧混音与黑胶参考耳机", 2899, "二十年经久不衰的顺滑中频与宽松自然听感，长时间编曲与发烧鉴赏零听觉疲劳。", "studio_headphones", [("经典钛灰德系参考版", 0, 26)]),
    (84705, "cc_pro_audio", "音频与效果器", "Shure", "Shure BETA 58A 超心形高抗啸叫巡演主唱专业动圈话筒", 1399, "钕磁铁高输出音头配精准中频提升与超心形指向，嘈杂摇滚舞台轻松穿透人声不啸叫。", "wireless_mic_system", [("BETA 58A 有线巡演标准版", 0, 42)]),

    # === 旗舰吉他 / 键盘 / 打击乐 / 配件 (+18) ===
    (84706, "cc_guitar_atelier", "吉他与贝斯", "Fender", "Fender American Vintage II 1961 Stratocaster 硝基漆复古电吉他", 17800, "复刻 1961 黄金年代纯正硝基漆工艺配 61 复古单线圈与厚实板式玫瑰木指板。", "electric_guitar", [("三色日落硝基漆 · 含棕色硬箱", 0, 6), ("嘉年华红硝基漆 · 含硬箱", 0, 5)]),
    (84707, "cc_guitar_atelier", "吉他与贝斯", "Gibson", "Gibson SG Standard '61 Maestro Vibrola 复古摇把电吉他", 19800, "经典双缺角轻盈桃花芯木琴体配标志性 Maestro 复古颤音摇把与 60s Burstbucker 拾音器。", "les_paul_goldtop", [("复古樱桃红 · 含原装硬箱", 0, 6)]),
    (84708, "cc_guitar_atelier", "吉他与贝斯", "Martin", "Martin 000-15M 全桃花芯木温暖蓝调指弹美产全单民谣吉他", 14800, "面板与背侧全部采用实心桃花芯木配哑光复古清漆，独一无二的甜美干燥复古中频。", "acoustic_guitar", [("全桃花芯哑光原木 · 含硬箱", 0, 9)]),
    (84709, "cc_guitar_atelier", "吉他与贝斯", "Taylor", "Taylor 314ce Studio 美产云杉沙比利全单电箱民谣吉他", 16800, "V-Class 音梁配舒适 1-11/16 寸琴颈宽度与 ES2 拾音器，美产全单家族高人气主力。", "acoustic_guitar", [("经典复古原木 · 含原厂硬箱", 0, 10)]),
    (84710, "cc_guitar_atelier", "吉他与贝斯", "Fender", "Fender Player II Precision Bass 现代复古四弦电贝斯", 6499, "滚边枫木/玫瑰木指板配 Alnico V 分体单线圈，扎实浑厚的摇滚与流行低音基石。", "precision_bass_black", [("经典黑 · 枫木指板", 0, 18), ("桦木绿 · 玫瑰木指板", 0, 14)]),
    (84711, "cc_guitar_atelier", "吉他与贝斯", "Dingwall", "Dingwall Combustion 5 五弦扇品现代金属与融合主动电贝斯", 19800, "34–37 英寸渐进多有效弦长扇品设计造就如钢琴般紧实清晰、毫无松散的低音 B 弦。", "jazz_bass", [("冰川渐变五弦扇品 · 含原厂厚包", 0, 5)]),
    (84712, "cc_guitar_atelier", "吉他与贝斯", "VOX", "VOX AC30C2 30W 经典英式双十二寸百变龙全电子管吉他音箱", 9680, "四枚 EL84 功率管驱动标志性清脆铃铛般英式清音与颗粒感过载，半世纪英伦摇滚之声。", "tube_guitar_amp", [("经典黑菱格网 2×12 寸全管", 0, 8)]),
    (84713, "cc_synth_studio", "键盘与合成器", "Nord", "Nord Stage 4 88键全配重三重引擎旗舰巡演舞台键盘", 38800, "全新独立钢琴、物理拉杆管风琴与 Wave 2 合成三引擎配每层独立物理效果旋钮，世界巡演顶配。", "stage_piano_red", [("88 键全配重旗舰 Stage 4", 0, 4)]),
    (84714, "cc_synth_studio", "键盘与合成器", "Yamaha", "Yamaha Clavinova CLP-845 实木 GrandTouch-S 立式旗舰电钢琴", 19800, "天然云杉木白键配双扬声器二分频声学系统与 Bösendorfer/CFX 双耳立体声耳机采样。", "upright_piano_walnut", [("深玫瑰木色 · 含原厂琴凳", 0, 7), ("亮光黑钢琴漆 · 含琴凳", 2000, 5)]),
    (84715, "cc_synth_studio", "键盘与合成器", "KORG", "KORG Multi/Poly 60复音四层虚拟模拟传奇复刻合成器", 7680, "四独立振荡器加 Kaoss Physics 物理轨迹调制与虚拟电子管过载，声音设计维度极广。", "analog_synth", [("37 键紧凑型旗舰合成器", 0, 11)]),
    (84716, "cc_synth_studio", "键盘与合成器", "Pioneer DJ", "AlphaTheta DDJ-GRV6 四通道支持实时分轨鼓点切换 DJ 控制器", 6999, "Groove Circuit 一键实时替换当前曲目鼓组并兼容 Rekordbox 与 Serato DJ Pro。", "dj_controller_deck", [("哑光黑四通道旗舰控制器", 0, 14)]),
    (84717, "cc_drum_percussion", "管弦与打击乐", "Yamaha", "Yamaha DTX6K3-X 硅胶防震静音三触发专业电子鼓组", 12800, "独家 TCS 蜂窝硅胶鼓面拥有极低敲击噪音与贴近真鼓的细腻反弹手感，公寓静音练鼓利器。", "electronic_drums", [("DTX6K3-X 硅胶静音全套", 0, 9)]),
    (84718, "cc_drum_percussion", "管弦与打击乐", "Sabian", "Sabian HHX Complex Performance 暗沉现代手工锤打 4片套镲", 10800, "结合 HH 与 HHX 双重手工锤击工艺配未经车削原色镲帽，细腻爆发力兼备。", "acoustic_drum_kit", [("HHX Complex 四片套镲礼盒", 0, 7)]),
    (84719, "cc_drum_percussion", "管弦与打击乐", "RAV Vast", "RAV Vast 2 B Celtic Minor 俄罗斯原产钢舌鼓空灵冥想打击乐", 5680, "比传统手碟延音更绵长且永不走音的高精度激光切割钢舌腔体，治愈配乐与即兴佳品。", "handpan_steel_drum", [("B Celtic Minor 9 音 · 含原厂包", 0, 10)]),
    (84720, "cc_gear_supply", "琴弦与配件", "D'Addario", "D'Addario XS Phosphor Bronze 磷青铜全镀膜民谣吉他弦 3套装", 279, "超薄高分子全覆膜工艺防止手汗泥垢渗入缠绕缝隙，温暖清亮的磷青铜原声持久如新。", "instrument_accessories", [("012-053 标准张力三套装", 0, 96), ("011-052 轻张力三套装", 0, 88)]),
    (84721, "cc_gear_supply", "琴弦与配件", "Mogami", "Mogami Gold Instrument-10R 日本原产无氧铜录音棚级 3米吉他线", 459, "世界顶级录音棚公认零音色衰减与极低微音效应吉他连线，直头配直角镀金插头。", "instrument_accessories", [("3 米直转弯 10R 录音棚版", 0, 64), ("5.5 米直转弯 18R 舞台版", 140, 48)]),
    (84722, "cc_gear_supply", "琴弦与配件", "Pedaltrain", "Pedaltrain Classic 2 SC 航空铝合金效果器板（含防震软包魔术贴）", 1299, "61×31.7cm 黄金尺寸可轻松排布 8–12 块单块与隐藏式底部隔离电源，轻便坚固。", "pedalboard_boutique", [("Classic 2 含原厂软包魔术贴", 0, 29), ("Classic 2 含航空巡演硬箱", 800, 14)]),
    (84723, "cc_gear_supply", "琴弦与配件", "Gator", "Gator Frameworks Elite 胡桃木美学四支装客厅展示实木吉他架", 1699, "高端家具级实木饰面配安全防刮毛毡槽位，让家中吉他与贝斯成为客厅艺术陈设。", "guitar_hardcase_stand", [("深胡桃木四支装展示架", 0, 22), ("浅枫木四支装展示架", 0, 19)]),
]

REVIEW_TEMPLATES_V7 = [
    (5, "官方原厂全套", "等了很久终于在 CC Shop 入手，原厂包装双层防撞极度安心，上手实测音准、做工和动态表现完全是顶级演奏水准。"),
    (5, "横向对比后下单", "用站内的乐器参数对比功能把两款旗舰对比完果断下单，实际音色和参数表、乐手实评描述完全吻合，非常满意。"),
    (5, "工作室升级", "到货当天就装进工作室棚里实测，底噪控制与声音质感提升肉眼可见，上海仓发顺丰隔天直达太省心了。"),
    (5, "乐团排练主力", "周末和乐团合奏实测声场穿透力极佳，手感顺滑没有瑕疵，客服响应和专业度比普通综合电商强太多。"),
    (4, "专业进阶版", "整体品质非常出色，配件齐全；如果是第一次上手这类专业乐器建议按附带养护卡片做好温湿度管理。"),
]

_IMG_CACHE: dict[str, tuple[tuple, tuple, tuple]] = {}


def _pack(im: Image.Image) -> tuple[int, int, bytes, bytes, str]:
    buf = io.BytesIO()
    im.save(buf, format="WEBP", quality=86, method=6)
    full = buf.getvalue()
    thumb_im = im.copy()
    thumb_im.thumbnail((420, 420), Image.Resampling.LANCZOS)
    tbuf = io.BytesIO()
    thumb_im.save(tbuf, format="WEBP", quality=82, method=6)
    thumb = tbuf.getvalue()
    sha = hashlib.sha256(full).hexdigest()
    return im.width, im.height, full, thumb, sha


def encode_img_variants(stem: str) -> tuple[tuple, tuple, tuple]:
    if stem not in _IMG_CACHE:
        path = IMG_DIR / f"{stem}.webp"
        base = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
        w, h = base.size
        s1 = int(min(w, h) * 0.68)
        d1 = (
            base.crop(((w - s1) // 2, (h - s1) // 2, (w + s1) // 2, (h + s1) // 2))
            .resize((900, 900), Image.Resampling.LANCZOS)
            .filter(ImageFilter.UnsharpMask(radius=1.4, percent=135, threshold=2))
        )
        s2 = int(min(w, h) * 0.62)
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

    conn = mysql_connect()
    try:
        with conn.cursor() as cur:
            sku_id = 189200
            inserted_prods = 0
            for (pid, owner, cat_name, brand, name, price, sub_title, stem, skus) in NEW_V7_PRODUCTS:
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
                            16 + (pid % 29), Decimal(price), sub_title, sub_title,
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
                                Decimal(price + delta), stk, 7 + (pid % 11),
                                json.dumps([{"key": "规格", "value": label}], ensure_ascii=False),
                            ),
                        )
                        sku_id += 1
                else:
                    sku_id += len(skus)
            conn.commit()
            print(f"MySQL v7 upserted {len(NEW_V7_PRODUCTS)} products (newly inserted: {inserted_prods})")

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

    v7_stems = {row[0]: row[7] for row in NEW_V7_PRODUCTS}
    v7_skus = {row[0]: row[8][0][0] for row in NEW_V7_PRODUCTS}

    with pg_db() as c:
        imgs_written = 0
        for (pid, pname, pbrand, pcat, psub, pprice, sid) in all_products:
            if pid not in v7_stems:
                continue
            store_uuid = UUID(sid)
            stem = v7_stems[pid]
            main_r, d1_r, d2_r = encode_img_variants(stem)
            want_gallery = pid <= 84703  # +30 flagship 3-photo galleries -> 192 total!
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
        print(f"Postgres product_image v7 synced: {imgs_written} rows")

        reviewers = ["demo1", "demo2", "demo3", "demo4", "demo5", "demo6"]
        rev_added = 0
        now = datetime.now(timezone.utc)
        for idx, (pid, _owner, _cat, brand, pname, _price, _sub, _stem, _skus) in enumerate(NEW_V7_PRODUCTS):
            count_for_item = 2 if idx < 46 else 1
            for j in range(count_for_item):
                buyer = reviewers[(idx + j * 2) % len(reviewers)]
                if not c.execute("SELECT 1 FROM product_review WHERE product_id=%s AND owner=%s", (pid, buyer)).fetchone():
                    rating, _vl, tpl = REVIEW_TEMPLATES_V7[(idx + j) % len(REVIEW_TEMPLATES_V7)]
                    comment = f"实测 {brand} {pname[:18]}：{tpl}"
                    ts = now - timedelta(days=((idx * 2 + j * 3) % 45) + 1, hours=(idx * 5) % 24)
                    c.execute(
                        """INSERT INTO product_review (product_id, owner, rating, variant_label, comment, verified_purchase, created)
                           VALUES (%s,%s,%s,%s,%s,true,%s)""",
                        (pid, buyer, rating, v7_skus[pid][:48], comment, ts),
                    )
                    rev_added += 1
        total_revs = c.execute("SELECT COUNT(*) AS n FROM product_review").fetchone()["n"]
        print(f"Postgres reviews v7 inserted: {rev_added}, TOTAL reviews: {total_revs}")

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
        print(f"Computed & indexed 512d BGE ONNX embeddings for ALL {emb_count} products into pgvector!")


if __name__ == "__main__":
    main()
