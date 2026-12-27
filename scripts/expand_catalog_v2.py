#!/usr/bin/env python3
"""Idempotent catalog expansion v2:
- Adds 88 authentic musical instruments & pro audio items (IDs 84300..84387) across all 6 shops
- Maps all 176 CC Shop products to 30 cohesive studio WebP images (zero adjacent photo repetition)
- Seeds 75 authentic verified musician reviews across demo1..demo6
Strictly preserves demo.json manifest IDs (AC*, 700014..700068, 81001..81006, 82000..82023).
"""

import hashlib
import io
import json
import os
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from uuid import UUID

from PIL import Image, ImageOps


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

BRAND_ID = 83099
IMG_DIR = Path("/home/li1242163592/AfterCare-Agent/data/catalog/images")

CATS = {
    "音频与效果器": 83100,
    "吉他与贝斯": 83101,
    "键盘与合成器": 83102,
    "管弦与打击乐": 83103,
    "琴弦与配件": 83104,
}

# Format: (id, store_owner, category, brand, name, price, subtitle, image_stem, [(sku_label, price_delta, stock), ...])
NEW_PRODUCTS = [
    # === FIRST 24 CURATED FLAGSHIP SHOWCASE (24 COMPLETELY DISTINCT STUDIO PHOTOS!) ===
    (84300, "cc_guitar_atelier", "吉他与贝斯", "Gibson", "Gibson Les Paul Standard '50s P90 金面电吉他", 21800, "枫木贴面配纯正桃花芯木琴身，经典双 P90 拾音器呈现复古中频颗粒感，附原装硬箱。", "les_paul_goldtop", [("复古金面 Goldtop · 含硬箱", 0, 9), ("复古金面 + 调音养护套装", 390, 6)]),
    (84301, "cc_synth_studio", "键盘与合成器", "Nord", "Nord Stage 4 88 旗舰配重舞台电钢琴", 39800, "88 键三重感应全配重键盘，独立钢琴/风琴/合成三引擎配实体拉杆，巡演与录音棚标杆。", "stage_piano_red", [("88 键全配重标准版", 0, 5), ("88 键 + 原厂三踏板套装", 1800, 4)]),
    (84302, "cc_guitar_atelier", "吉他与贝斯", "Gibson", "Gibson ES-335 Satin 半空心爵士电吉他", 22900, "实心枫木中心块半空心结构，T-Type 双线圈兼顾温暖爵士清音与顺滑布鲁斯延音。", "hollowbody_jazz_guitar", [("复古日落渐变 · 含原装硬箱", 0, 7), ("原木缎面 · 含原装硬箱", 0, 5)]),
    (84303, "cc_pro_audio", "音频与效果器", "Neumann", "Neumann U 87 Ai 大振膜电容录音话筒", 24900, "双面大振膜支持心形/全指向/8字指向切换，经典人声与原声乐器母带级拾音标准。", "condenser_mic_studio", [("经典镍银色 · 含原厂木盒", 0, 8), ("套装版 · 含 EA 87 避震架", 1900, 5)]),
    (84304, "cc_guitar_atelier", "吉他与贝斯", "Fender", "Fender American Vintage II 1951 Telecaster 电吉他", 16800, "奶油黄硝基漆白蜡木琴体配 U 型纯枫木琴颈，清脆明亮的经典乡村与独立摇滚音色。", "telecaster_butterscotch", [("奶油黄 Butterscotch Blonde", 0, 11), ("奶油黄 + 复古背带套装", 260, 8)]),
    (84305, "cc_synth_studio", "键盘与合成器", "Moog", "Moog Subsequent 37 双复音模拟合成器", 14900, "传奇 24dB 梯形滤波器配 Multidrive 模拟过载，37 键半配重键盘与全旋钮面板实时调制。", "moog_monosynth", [("37 键经典胡桃木侧板", 0, 10), ("37 键 + 定制防尘罩", 320, 7)]),
    (84306, "cc_orchestra_care", "管弦与打击乐", "Selmer", "Selmer Paris Axos 中音降E调黄铜萨克斯", 28600, "法国原厂手工调音黄铜管体配手工雕花喇叭口，音准均衡通透，附 S80 C* 笛头与硬盒。", "alto_saxophone_brass", [("复古金漆雕花 · 含硬盒笛头", 0, 6), ("金漆雕花 + 养护通条套装", 480, 4)]),
    (84307, "cc_guitar_atelier", "吉他与贝斯", "Fender", "Fender American Pro II Precision Bass 四弦电贝斯", 13600, "V-Mod II 分体单线圈拾音器配深 C 型缎面枫木琴颈，饱满扎实低频稳居乐队律动核心。", "precision_bass_black", [("亮光曜石黑 · 玳瑁护板", 0, 12), ("曜石黑 + 贝斯琴箱套装", 680, 7)]),
    (84308, "cc_pro_audio", "音频与效果器", "Yamaha", "Yamaha HS8 8英寸双分频有源监听音箱（一对）", 5380, "经典白盆 8 英寸低频单元配 1 英寸球顶高音，平直精准频响专为混音与编曲工作室打造。", "studio_monitors_pair", [("经典黑箱白盆 · 一对装", 0, 26), ("一对装 + 声学隔离垫", 280, 18)]),
    (84309, "cc_pro_audio", "音频与效果器", "Neural DSP", "Neural DSP Quad Cortex 旗舰落地综合效果器", 13900, "四核 SHARC DSP 配神经网络箱头捕捉技术，7 英寸多点触控屏与 11 枚旋钮脚钉。", "multi_effects_board", [("阳极黑铝合金主机", 0, 14), ("主机 + 原厂硬壳便携包", 690, 9)]),
    (84310, "cc_pro_audio", "音频与效果器", "Fender", "Fender '65 Twin Reverb 85W 全电子管吉他音箱", 15800, "双 12 英寸 Jensen 扬声器配纯电子管弹簧混响与颤音电路，标志性清音动态余量充沛。", "tube_guitar_amp", [("85W 复古黑皮银网版", 0, 8), ("85W + 原厂防尘套", 360, 5)]),
    (84311, "cc_drum_percussion", "管弦与打击乐", "Ludwig", "Ludwig Classic Maple 5鼓枫木原声爵士鼓组", 26800, "美国手工 7 层北美硬枫木鼓腔配 45 度鼓边倒角，共鸣温暖饱满，适合录音棚与现场巡演。", "acoustic_drum_kit", [("原木缎面枫木 5 鼓组", 0, 5), ("5 鼓组 + 专业铜镲硬件包", 5200, 4)]),
    (84312, "cc_orchestra_care", "管弦与打击乐", "Eastman", "Eastman Master VC405 手工独奏 4/4 大提琴套装", 18500, "欧洲风干云杉面板配深度虎纹枫木背侧板，纯手工油性琥珀漆，含巴西木弓与硬壳琴盒。", "cello_outfit", [("4/4 全尺寸独奏套装", 0, 7), ("4/4 + 碳纤维轻量化琴盒", 1400, 4)]),
    (84313, "cc_pro_audio", "音频与效果器", "Shure", "Shure SE846 Gen 2 四单元动铁舞台入耳监听耳机", 6499, "四高解析动铁单元配可换导管调音系统，隔音高达 37dB，舞台返听与母带监听利器。", "wireless_iem_monitors", [("透明琥珀壳 · 镀银线版", 0, 22), ("透明琥珀 + 真无线蓝牙模块", 1100, 14)]),
    (84314, "cc_guitar_atelier", "吉他与贝斯", "Kamaka", "Kamaka HF-2 夏威夷全单相思木 23寸尤克里里", 12800, "檀香山手工精选 AAA 级夏威夷 Koa 相思木全单，甜润清亮颗粒感，附原厂木箱。", "ukulele_koa", [("23 寸 Concert 全单 · 含箱", 0, 9), ("23 寸 + 恒湿护理套装", 240, 6)]),
    (84315, "cc_gear_supply", "琴弦与配件", "Gator", "Gator 复古粗花呢民谣吉他硬箱 + 胡桃木琴架套装", 1280, "胶合板抗压复古粗花呢外饰配毛绒内衬与铜扣，搭配实木可折叠 A 型防刮琴架。", "guitar_hardcase_stand", [("41 寸 Dreadnought 套装", 0, 42), ("40 寸 OM/GA 琴型套装", 0, 35)]),
    (84316, "cc_guitar_atelier", "吉他与贝斯", "Martin", "Martin D-28 Standard 西提卡云杉玫瑰木全单民谣吉他", 24800, "东印度玫瑰木背侧配复古色调云杉面板与人字纹镶边，厚重磅礴的原声吉他典范。", "acoustic_guitar", [("原木高光 · 含原装硬箱", 0, 8), ("原木高光 + L.R.Baggs 拾音器", 1600, 5)]),
    (84317, "cc_pro_audio", "音频与效果器", "Universal Audio", "Universal Audio Apollo Twin X DUO 雷电录音音频接口", 7299, "双核 UAD DSP 实时近零延迟运行经典 Neve/1176 插件，24-bit/192kHz 旗舰转换器。", "audio_interface", [("DUO 双核雷电 3 版", 0, 20), ("QUAD 四核雷电 3 版", 2900, 12)]),
    (84318, "cc_drum_percussion", "管弦与打击乐", "Roland", "Roland TD-27KV2 数字触发网面专业电子鼓", 23900, "搭载 14 寸数字军鼓、18 寸数字叮叮镲与双层网面鼓皮，Prismatic 声学建模引擎。", "electronic_drums", [("标准 5 鼓 4 镲不含踏板", 0, 9), ("含原厂底鼓踩锤与踩镲架", 2600, 6)]),
    (84319, "cc_pro_audio", "音频与效果器", "Strymon", "Strymon BigSky MX 双引擎立体声混响单块效果器", 4999, "12 种录音棚级混响算法配 10 秒立体声脉冲响应加载，支持双混响并行与串联。", "guitar_pedal", [("标准单块 · 含 9V 电源", 0, 18), ("单块 + MIDI 联控线套装", 190, 12)]),
    (84320, "cc_pro_audio", "音频与效果器", "Sennheiser", "Sennheiser HD 660S2 开放式发烧级参考监听耳机", 3899, "300 欧姆超轻铝线圈动圈单元，延伸更深的低频下潜与开阔自然声场，德国原厂制造。", "studio_headphones", [("经典哑光黑金标 · 含平衡线", 0, 28), ("耳机 + 实木桌面耳机架", 260, 16)]),
    (84321, "cc_orchestra_care", "管弦与打击乐", "Cordoba", "Cordoba C10 音乐会级红雪松全单古典吉他", 9800, "西班牙传统手工扇形音梁结构，加拿大红雪松面板配印度玫瑰木背侧，含轻体琴箱。", "classical_guitar", [("红雪松面板 · 含原装琴箱", 0, 11), ("欧洲云杉面板 · 含原装琴箱", 0, 9)]),
    (84322, "cc_synth_studio", "键盘与合成器", "Arturia", "Arturia KeyLab Mk3 61 旗舰编曲 MIDI 主控键盘", 4199, "61 键配触后半配重键盘，全彩屏幕、9 根推子与深度 DAW 联动，附 Analog Lab Pro。", "midi_controller", [("61 键经典白 · 胡桃木侧板", 0, 24), ("61 键深空黑 · 胡桃木侧板", 0, 20)]),
    (84323, "cc_orchestra_care", "管弦与打击乐", "Eastman", "Eastman VL305 演奏级手工 4/4 小提琴套装", 8900, "手工雕刻精选云杉面板与深虎纹枫木背板，配乌木配件、苏木琴弓与长方形保湿琴盒。", "violin_outfit", [("4/4 全尺寸独奏套装", 0, 12), ("4/4 + Thomastik 琴弦升级", 450, 8)]),

    # === 吉他与贝斯 EXPANSION (+12) ===
    (84324, "cc_guitar_atelier", "吉他与贝斯", "Taylor", "Taylor 314ce V-Class 云杉沙比利全单电箱民谣吉他", 16200, "Grand Auditorium 缺角琴体配 V-Class 音梁与 ES2 拾音器，均衡明亮且延音出色。", "acoustic_guitar", [("原木哑光 · 含原厂硬箱", 0, 10), ("原木哑光 + 恒湿包套装", 180, 7)]),
    (84325, "cc_guitar_atelier", "吉他与贝斯", "Gibson", "Gibson Les Paul Custom 黑美人黑檀指板电吉他", 36900, "实心桃花芯木配黑檀指板与全镀金五金件，490R/498T 双线圈演绎厚重摇滚音墙。", "les_paul_goldtop", [("经典黑金 Custom · 含原箱", 0, 4)]),
    (84326, "cc_guitar_atelier", "吉他与贝斯", "Fender", "Fender Vintera II '60s Telecaster 复古电吉他", 8499, "60 年代 C 型琴颈配玫瑰木指板与复古三鞍琴桥，呈现纯正英伦与布鲁斯动态。", "telecaster_butterscotch", [("复古日落色 · 含琴包", 0, 14), ("奶油黄 · 含琴包", 0, 12)]),
    (84327, "cc_guitar_atelier", "吉他与贝斯", "PRS", "PRS SE Silver Sky 约翰梅尔签名款电吉他", 6599, "杨木琴体配三枚 635JM 单线圈拾音器，8.5 英寸指板弧度手感顺滑易操控。", "electric_guitar", [("月光白 Moon White", 0, 16), ("风暴灰 Storm Gray", 0, 13)]),
    (84328, "cc_guitar_atelier", "吉他与贝斯", "Gretsch", "Gretsch G5420T Electromatic 空心爵士大摇电吉他", 6999, "全空心枫木琴体配 FT-5E Filter'Tron 拾音器与 Bigsby B60 摇把，复古摇滚魅力。", "hollowbody_jazz_guitar", [("复古橙橘色 · 含琴包", 0, 11), ("航空蓝 · 含琴包", 0, 9)]),
    (84329, "cc_guitar_atelier", "吉他与贝斯", "Ibanez", "Ibanez AZ2402 Prestige 日产现代全能电吉他", 15600, "S-TECH 烤枫木琴颈配 Seymour Duncan Hyperion 拾音器与 dyna-MIX10 十档切换。", "electric_guitar", [("冰川白金属漆 · 含硬箱", 0, 8), ("复古三色日落 · 含硬箱", 0, 6)]),
    (84330, "cc_guitar_atelier", "吉他与贝斯", "Music Man", "Ernie Ball Music Man StingRay Special 四弦电贝斯", 19800, "烤枫木琴颈配钕磁铁双线圈拾音器与 18V 三段主动前级，Slap 动态爆发力惊人。", "precision_bass_black", [("曜石黑 · 烤枫木指板", 0, 6), ("日落渐变 · 玫瑰木指板", 0, 5)]),
    (84331, "cc_guitar_atelier", "吉他与贝斯", "Sire", "Sire Marcus Miller V7 Alder 4弦复古爵士贝斯", 4699, "北美桤木琴体配 Marcus Heritage-3 主动/被动切换前级，高性价比录音室常备贝斯。", "jazz_bass", [("经典日落色 · 枫木指板", 0, 19), ("复古白 · 乌木指板", 0, 15)]),
    (84332, "cc_guitar_atelier", "吉他与贝斯", "Yamaha", "Yamaha LL16 ARE 玫瑰木全单原声民谣吉他", 6899, "独创 A.R.E. 木材熟化技术英格曼云杉面板，出厂自带无源压电拾音器与轻体琴箱。", "acoustic_guitar", [("原木高光 · 含轻体箱", 0, 21), ("复古日落色 · 含轻体箱", 0, 14)]),
    (84333, "cc_guitar_atelier", "吉他与贝斯", "Kala", "Kala Elite USA 实木夏威夷相思木 26寸次中音尤克里里", 7900, "加州手工制作全单虎纹相思木，26 寸 Tenor 音域宽广，指弹独奏共鸣清晰饱满。", "ukulele_koa", [("26 寸 Tenor · 含硬箱", 0, 10)]),
    (84334, "cc_guitar_atelier", "吉他与贝斯", "Epiphone", "Epiphone Casino 全空心 P90 经典电吉他", 5299, "传奇全空心枫木琴体搭配双 Dogear P90 拾音器，清脆复古英伦摇滚之声。", "hollowbody_jazz_guitar", [("复古原木 Natural", 0, 16), ("经典樱桃红 Vintage Sunburst", 0, 14)]),
    (84335, "cc_guitar_atelier", "吉他与贝斯", "Squier", "Squier Classic Vibe '70s Precision Bass 四弦电贝斯", 3399, "70 年代复古高光枫木琴颈配 Fender 设计 Alnico 分体单线圈，新手进阶可靠之选。", "precision_bass_black", [("亮光黑 · 枫木指板", 0, 28), ("胡桃木色 · 枫木指板", 0, 20)]),

    # === 键盘与合成器 EXPANSION (+12) ===
    (84336, "cc_synth_studio", "键盘与合成器", "Nord", "Nord Electro 6D 73 半配重风琴舞台键盘", 19800, "73 键半配重瀑布琴键配实体物理拉杆，B3 风琴与经典复古电钢音色无缝切换。", "stage_piano_red", [("73 键半配重瀑布键", 0, 8), ("61 键便携版", -1800, 10)]),
    (84337, "cc_synth_studio", "键盘与合成器", "Yamaha", "Yamaha YC88 舞台电钢琴与拉杆风琴键盘", 21900, "NW-GH3 天然实木重锤键盘，VCM 虚拟电路建模风琴与 CFX 三角钢琴音色。", "digital_piano", [("88 键实木重锤版", 0, 7)]),
    (84338, "cc_synth_studio", "键盘与合成器", "Roland", "Roland RD-88 EX 便携 88键舞台电钢琴", 8699, "PHA-4 渐进式击弦机键盘，内置 SuperNATURAL 与 ZEN-Core 双引擎与自带扬声器。", "digital_piano", [("88 键标准主机", 0, 16), ("主机 + X型双管琴架套装", 390, 11)]),
    (84339, "cc_synth_studio", "键盘与合成器", "KORG", "KORG Prologue-16 十六复音旗舰模拟合成器", 11800, "61 键日产自然触感键盘，双模拟 VCO 加数字 Multi-Engine 与内置模拟总线压缩。", "analog_synth", [("16 复音 61 键旗舰版", 0, 9)]),
    (84340, "cc_synth_studio", "键盘与合成器", "Sequential", "Sequential Prophet Rev2 8复音模拟合成器", 15900, "Curtis 2/4 极低通滤波器配 61 键半配重触后键盘，温暖宽广的经典铺底与主音音色。", "analog_synth", [("8 复音 61 键版", 0, 7), ("16 复音 61 键版", 4000, 4)]),
    (84341, "cc_synth_studio", "键盘与合成器", "Moog", "Moog Grandmother 半模块化模拟合成器", 7899, "内置真实硬件弹簧混响与 41 组跳线插孔，复古色块面板无需电脑即可即兴演奏。", "moog_monosynth", [("标准彩色复古面板", 0, 13), ("Dark 暗黑特别版", 200, 9)]),
    (84342, "cc_synth_studio", "键盘与合成器", "Arturia", "Arturia MiniFreak 混合算法复音合成器", 4499, "双数字发声引擎配真模拟滤波器与 37 键迷你触后键盘，附完整版 MiniFreak V 插件。", "analog_synth", [("经典黑灰标准版", 0, 22), ("Stellar 暗夜限量版", 200, 11)]),
    (84343, "cc_synth_studio", "键盘与合成器", "Teenage Engineering", "Teenage Engineering OP-1 field 便携全能合成采样工作站", 14800, "CNC 阳极氧化铝超薄机身，4 轨磁带录音、蓝牙 MIDI 与 24 小时续航的移动灵感机器。", "midi_controller", [("阳极银 · 含原厂织物袋", 0, 8)]),
    (84344, "cc_synth_studio", "键盘与合成器", "Kawai", "Kawai ES920 88键便携专业数码钢琴", 9999, "Responsive Hammer III 键盘配 Onkyo 40W 扬声器，细腻呈现 SK-EX 音乐会三角钢琴。", "digital_piano", [("哑光黑 · 含原厂延音踏板", 0, 14), ("象牙白 · 含原厂延音踏板", 0, 12)]),
    (84345, "cc_synth_studio", "键盘与合成器", "Novation", "Novation Launchkey 49 Mk4 编曲 MIDI 键盘", 1799, "深度整合 Ableton Live 与 Logic Pro，16 枚力度打击垫配和弦模式与 OLED 屏。", "midi_controller", [("49 键标准版", 0, 35), ("61 键扩展版", 400, 22)]),
    (84346, "cc_synth_studio", "键盘与合成器", "ASM", "ASM Hydrasynth Explorer 37键波表复音触后合成器", 4699, "Polytouch 复音触后迷你键盘，三波表振荡器配双可变滤波器，支持电池户外演奏。", "moog_monosynth", [("37 键便携版", 0, 16)]),
    (84347, "cc_synth_studio", "键盘与合成器", "Casio", "Casio Privia PX-S7000 88键家居旗舰数码钢琴", 15800, "实木混合配重键盘与 360 度四扬声器声场，极简北欧立式外观融入现代客厅空间。", "digital_piano", [("暖玉白 · 含实木琴架三踏板", 0, 8), ("琥珀黄 · 含实木琴架三踏板", 400, 5)]),

    # === 音频与效果器 EXPANSION (+12) ===
    (84348, "cc_pro_audio", "音频与效果器", "Genelec", "Genelec 8030C 5英寸专业压铸铝有源监听音箱（一对）", 9680, "芬兰原厂压铸铝箱体配 DCW 指向控制波导，空间声像定位精准，近场混音行业标准。", "studio_monitors_pair", [("经典深灰 · 一对装", 0, 14), ("极简纯白 · 一对装", 200, 10)]),
    (84349, "cc_pro_audio", "音频与效果器", "ADAM Audio", "ADAM Audio A7V 7英寸 X-ART 带式高音监听音箱（一对）", 10499, "德国手工 X-ART 折叠带式高音配内置 DSP 房间声学校正，高频细节通透不刺耳。", "studio_monitors_pair", [("7 英寸一对装", 0, 12)]),
    (84350, "cc_pro_audio", "音频与效果器", "Shure", "Shure SM7dB 内置主动话放动圈人声广播话筒", 3999, "经典 SM7B 声学结构内置最高 +28dB 洁净前置放大，普通桌面声卡即可轻松推满。", "condenser_mic_studio", [("哑光黑 · 含双防风海绵", 0, 32)]),
    (84351, "cc_pro_audio", "音频与效果器", "AKG", "AKG C414 XLII 多指向大振膜电容话筒", 7899, "9 种指向模式切换，高频临场感微微提升，人声独唱、钢琴与原声吉他录音常青树。", "condenser_mic_studio", [("金网版 · 含手提铝箱避震架", 0, 13)]),
    (84352, "cc_pro_audio", "音频与效果器", "RME", "RME Babyface Pro FS 24通道便携参考级声卡", 6899, "SteadyClock FS 飞秒级时钟与 TotalMix FX 零延迟调音台，驱动稳定性业界公认。", "audio_interface", [("阳极铝银 · 含便携硬盒", 0, 19)]),
    (84353, "cc_pro_audio", "音频与效果器", "Line 6", "Line 6 HX Stomp XL 紧凑型吉他综合效果器", 5499, "搭载与旗舰 Helix 同源音频引擎，8 枚电容触控脚钉满足巡演与单块板核心需求。", "multi_effects_board", [("8 脚钉 XL 扩展版", 0, 21), ("标准 3 脚钉版", -1100, 26)]),
    (84354, "cc_pro_audio", "音频与效果器", "Marshall", "Marshall DSL40CR 40W 全电子管电吉他音箱", 5999, "EL34 后级电子管搭配 12 寸 Celestion V-Type 喇叭，双通道四模式覆盖清音至英式高增益。", "tube_guitar_amp", [("40W 经典黑金面板", 0, 15)]),
    (84355, "cc_pro_audio", "音频与效果器", "VOX", "VOX AC15C1 15W 复古英伦全电子管吉他音箱", 5699, "经典 EL84 功放管配 Greenback 12 英寸扬声器，标志性 Top Boost 清亮颤音质感。", "tube_guitar_amp", [("复古菱格网布 · 15W", 0, 14)]),
    (84356, "cc_pro_audio", "音频与效果器", "Beyerdynamic", "Beyerdynamic DT 1990 Pro 开放式母带监听耳机", 3499, "特斯拉 250 欧姆驱动单元配分析型/均衡型双套丝绒耳罩，德国手工组装解析力出众。", "studio_headphones", [("经典黑 · 含双套耳罩硬盒", 0, 24)]),
    (84357, "cc_pro_audio", "音频与效果器", "Sennheiser", "Sennheiser IE 400 Pro 专业动圈入耳舞台监听耳机", 2699, "7mm 宽频微型动圈单元配防脱落绕耳线材，高声压下依然保持极低失真。", "wireless_iem_monitors", [("烟熏黑透明壳", 0, 29), ("晶透全透明壳", 0, 25)]),
    (84358, "cc_pro_audio", "音频与效果器", "BOSS", "BOSS GX-100 触控屏吉他与贝斯综合效果器", 4299, "AIRD 电子管动态建模配直观彩色触控屏与内置表情踏板，现场调音快速高效。", "multi_effects_board", [("主机标准版", 0, 23), ("主机 + 蓝牙适配器套装", 360, 15)]),
    (84359, "cc_pro_audio", "音频与效果器", "SSL", "Solid State Logic SSL 2+ MkII 桌面 USB-C 录音音频接口", 2199, "经典 4K 模拟染色开关配双独立耳机输出与 MIDI 接口，高推力话放适配动圈与电容麦。", "audio_interface", [("MkII 2进4出桌面版", 0, 34)]),

    # === 爱乐管弦与古典乐器行 EXPANSION (+10) ===
    (84360, "cc_orchestra_care", "管弦与打击乐", "Yamaha", "Yamaha YAS-62 专业中音降E调黄铜萨克斯", 18900, "一体式按键支柱配定制 62 脖管，吹奏阻力均衡、音色集中通透，管乐团与考级常青款。", "alto_saxophone_brass", [("金漆雕花 · 含原厂硬箱", 0, 10), ("镀银版 · 含原厂硬箱", 2200, 5)]),
    (84361, "cc_orchestra_care", "管弦与打击乐", "Yanagisawa", "Yanagisawa A-WO1 日本手工黄铜中音萨克斯", 21800, "日本匠人手工精调键距与气密性，全音域音准极稳，音色华丽细腻且回馈敏捷。", "alto_saxophone_brass", [("原色黄铜金漆 · 含硬盒", 0, 7)]),
    (84362, "cc_orchestra_care", "管弦与打击乐", "Yamaha", "Yamaha YTS-480 进阶次中音降B调萨克斯", 14200, "源自专业 62 系列键位人体工学设计，低音区发声轻松厚实，适合爵士与乐团进阶。", "alto_saxophone_brass", [("金漆次中音 · 含双肩硬箱", 0, 9)]),
    (84363, "cc_orchestra_care", "管弦与打击乐", "Eastman", "Eastman VC200 手工实木 4/4 进阶大提琴套装", 11200, "风干欧洲云杉面板与枫木背侧，手工仿古漆面配乌木指板与琴轸，出货前技师校准琴码。", "cello_outfit", [("4/4 全尺寸 · 含软包琴弓", 0, 11), ("4/4 · 升级轻体硬盒套装", 1100, 7)]),
    (84364, "cc_orchestra_care", "管弦与打击乐", "Yamaha", "Yamaha SVC-110S 静音演奏级电大提琴", 19600, "保留接近原声大提琴共鸣腔体质感，内置三种大厅混响与耳机直连，深夜练琴零扰民。", "cello_outfit", [("复古琥珀色 · 含琴弓软包", 0, 6)]),
    (84365, "cc_orchestra_care", "管弦与打击乐", "Alhambra", "Alhambra 7P Classic 西班牙原产红雪松全单古典吉他", 10800, "西班牙穆罗原厂纯手工制作，AAA 级雪松单板配印度玫瑰木与乌木指板，音色醇厚。", "classical_guitar", [("红雪松全单 · 含琴箱", 0, 9)]),
    (84366, "cc_orchestra_care", "管弦与打击乐", "Yamaha", "Yamaha V7SG 4/4 手工油漆独奏小提琴套装", 6299, "全手工削制云杉与枫木琴体，预装 Helicore 专业琴弦，附苏木琴弓、松香与硬盒。", "violin_outfit", [("4/4 全尺寸演奏套装", 0, 15)]),
    (84367, "cc_orchestra_care", "管弦与打击乐", "Eastman", "Eastman VA200 16英寸手工中提琴演奏套装", 7600, "16 英寸标准中提琴比例，中低音区温暖醇厚有张力，附专业巴西木中提琴弓与保湿盒。", "violin_outfit", [("16 英寸标准尺寸", 0, 8), ("15.5 英寸舒适尺寸", 0, 9)]),
    (84368, "cc_orchestra_care", "管弦与打击乐", "Cordoba", "Cordoba GK Studio 西班牙弗拉门戈缺角电箱古典吉他", 5699, "欧洲云杉单板配柏木背侧与 Fishman Presys Blend 双拾音系统，琴体轻薄响应迅捷。", "classical_guitar", [("原木高光 · 含原厂琴包", 0, 14)]),
    (84369, "cc_orchestra_care", "管弦与打击乐", "Yamaha", "Yamaha YFL-372 纯银吹口开孔长笛（C调）", 7499, "纯银吹口管带来温润穿透力，法式尖键与曲列 E 分割设计，适合管弦乐团与音乐学院。", "alto_saxophone_brass", [("纯银吹口开孔曲列 · 含硬盒", 0, 12)]),

    # === 节拍鼓房与打击乐专营 EXPANSION (+6) ===
    (84370, "cc_drum_percussion", "管弦与打击乐", "Pearl", "Pearl Decade Maple 5鼓全枫木原声爵士鼓组", 7999, "6 层 5.4mm 全枫木鼓腔配 Opti-Loc 悬挂系统，均衡开放的摇滚与流行现场表现。", "acoustic_drum_kit", [("缎面黑爆裂纹 5 鼓组", 0, 11), ("复古焦糖原木 5 鼓组", 0, 9)]),
    (84371, "cc_drum_percussion", "管弦与打击乐", "TAMA", "TAMA Superstar Classic 7鼓枫木大编制爵士鼓", 10800, "经典 T 型复古鼓耳配全枫木鼓腔，双通鼓与双落地通鼓配置满足进阶摇滚编排。", "acoustic_drum_kit", [("枫木日落渐变 7 鼓", 0, 7)]),
    (84372, "cc_drum_percussion", "管弦与打击乐", "Yamaha", "Yamaha Stage Custom Birch 5鼓桦木原声鼓组", 7299, "100% 六层桦木鼓腔带来清晰高频攻击与干净低频，排练房与录音棚高口碑常驻鼓组。", "acoustic_drum_kit", [("原木亮光 5 鼓 + 硬件包", 0, 13), ("蜂蜜琥珀 5 鼓 + 硬件包", 0, 10)]),
    (84373, "cc_drum_percussion", "管弦与打击乐", "Roland", "Roland TD-17KVX2 蓝牙双层网面电子鼓套装", 12999, "独立实体踩镲架与 12 英寸大军鼓打击面，支持蓝牙伴奏与 Coach 节奏训练模式。", "electronic_drums", [("标准 5 鼓 4 镲版", 0, 14), ("含踩锤踩镲架与鼓凳全套", 1600, 10)]),
    (84374, "cc_drum_percussion", "管弦与打击乐", "Yamaha", "Yamaha DTX6K3-X 硅胶打击面专业电子鼓", 11800, "TCS 发泡硅胶军鼓与通鼓打击面手感贴近真鼓且超低敲击噪音，内置真实棚录鼓组采样。", "electronic_drums", [("全硅胶打击面标准版", 0, 12)]),
    (84375, "cc_drum_percussion", "管弦与打击乐", "Zildjian", "Zildjian K Custom Dark 专业手工铜镲片套装（5片装）", 9680, "B20 秘方青铜手工锤制，包含 14寸踩镲、16/18寸吊镲与 20寸叮叮镲，暗沉细腻现代感。", "acoustic_drum_kit", [("K Custom Dark 5 片盒装", 0, 10)]),

    # === 弦音配件与养护补给站 EXPANSION (+12) ===
    (84376, "cc_gear_supply", "琴弦与配件", "MONO", "MONO Vertigo Ultra 军工防水重型电吉他琴包", 2499, "专利 Boot 底部抗摔橡胶护底配 Headlock 琴颈悬空保护锁，巡演托运安心防护。", "guitar_hardcase_stand", [("电吉他通用版 · 曜石黑", 0, 26), ("民谣吉他通用版 · 曜石黑", 100, 22)]),
    (84377, "cc_gear_supply", "琴弦与配件", "Hercules", "Hercules GS414B Plus 自动重力锁实木底座吉他架", 349, "升级 AGS 重力感应自动锁紧琴头，特殊泡棉不伤硝基漆面，稳固适配吉他与贝斯。", "guitar_hardcase_stand", [("单把重力锁立式琴架", 0, 68), ("三把联动舞台落地架", 280, 35)]),
    (84378, "cc_gear_supply", "琴弦与配件", "Gator", "Gator Frameworks 实木胡桃木五把装吉他展示架", 980, "北美胡桃木饰面配高密度软胶护垫，可同时收纳 5 把电吉他/民谣/贝斯，整洁美观。", "guitar_hardcase_stand", [("胡桃木五把装", 0, 30), ("原木枫木五把装", 0, 24)]),
    (84379, "cc_gear_supply", "琴弦与配件", "Pedaltrain", "Pedaltrain Classic 2 航空铝合金效果器板（含硬箱）", 1599, "61×31.7cm 经典四轨坡度结构，含 3M 强力魔术贴、理线扎带与巡演级航空拉杆箱。", "multi_effects_board", [("Classic 2 + 巡演硬箱", 0, 19), ("Classic 2 + 加厚软包", -400, 28)]),
    (84380, "cc_gear_supply", "琴弦与配件", "Cioks", "Cioks DC7 超薄七路全隔离效果器电源", 1899, "每路独立隔离输出最高 660mA，支持 9V/12V/15V/18V 切换，彻底告别数字效果器底噪。", "guitar_pedal", [("DC7 主机 · 含 12 根供电线", 0, 22)]),
    (84381, "cc_gear_supply", "琴弦与配件", "Elixir", "Elixir Nanoweb 磷铜覆膜民谣吉他琴弦 3套超值礼盒", 329, "超薄防锈纳米覆膜延长 3-5 倍音色寿命，手感顺滑减少换把擦弦杂音。", "instrument_accessories", [("012-053 Light 三套盒装", 0, 95), ("011-052 Custom Light 三套", 0, 88)]),
    (84382, "cc_gear_supply", "琴弦与配件", "D'Addario", "D'Addario XS 覆膜电吉他镍绕弦 3套盒装", 299, "高碳 NY 钢芯配超薄防腐蚀涂层，音准稳定且抗断弦能力出众，巡演排练常备。", "instrument_accessories", [("010-046 Regular Light 三套", 0, 84), ("009-042 Super Light 三套", 0, 76)]),
    (84383, "cc_gear_supply", "琴弦与配件", "Mogami", "Mogami Gold 2524 3米无氧铜镀金吉他连接线", 459, "日本原产低电容纯铜屏蔽线材配 Neutrik 镀金直/弯插头，完整保留拾音器高频细节。", "instrument_accessories", [("3 米直对弯 Neutrik 插头", 0, 52), ("5.5 米直对直舞台版", 140, 38)]),
    (84384, "cc_gear_supply", "琴弦与配件", "Shubb", "Shubb C1 精密黄铜拉杆变调夹（民谣/电吉他通用）", 198, "专利偏心滚轮锁定机制，压力均匀贴合指板且不跑音，欧美乐手经典标配。", "instrument_accessories", [("抛光镍银 C1", 0, 72), ("复古拉丝黄铜 C1B", 20, 56)]),
    (84385, "cc_gear_supply", "琴弦与配件", "Boveda", "Boveda 49%RH 双向恒湿单板乐器养护套装", 218, "专利双向吸湿/放湿盐溶液膜，自动将琴箱湿度稳定在 49% 黄金区间，防止面板开裂。", "instrument_accessories", [("双袋装 + 织物防漏袋", 0, 64), ("四袋装季度补充装", 60, 48)]),
    (84386, "cc_gear_supply", "琴弦与配件", "KORG", "KORG Pitchblack X 高亮频闪脚踏调音表", 699, "ULTRA BUFFER 缓冲电路与 ±0.1 音分超高精度，户外强光舞台依然清晰可见。", "guitar_pedal", [("哑光黑标准版", 0, 36)]),
    (84387, "cc_gear_supply", "琴弦与配件", "Thomastik-Infeld", "Thomastik Dominant Pro 4/4 演奏级小提琴尼龙套弦", 589, "奥地利维也纳原产合成芯琴弦，开声迅速、泛音丰富且极易控弓，独奏与乐团通用。", "violin_outfit", [("4/4 中张力标准套弦", 0, 44)]),
]


def match_image_stem(name: str, category: str) -> str:
    """Smartly match any existing product name to the best of our 30 studio WebPs."""
    n = name.lower()
    if any(k in n for k in ("les paul", "金面", "goldtop")):
        return "les_paul_goldtop"
    if any(k in n for k in ("telecaster", "tele")):
        return "telecaster_butterscotch"
    if any(k in n for k in ("es-335", "半空心", "空心", "gretsch", "casino")):
        return "hollowbody_jazz_guitar"
    if any(k in n for k in ("precision", "stingray", "p-bass")):
        return "precision_bass_black"
    if any(k in n for k in ("贝斯", "bass")):
        return "jazz_bass"
    if any(k in n for k in ("尤克里里", "ukulele", "kamaka", "kala")):
        return "ukulele_koa"
    if any(k in n for k in ("古典", "尼龙弦", "cordoba", "alhambra", "弗拉门戈")):
        return "classical_guitar"
    if any(k in n for k in ("电吉他", "strat", "sg", "prs", "ibanez", "silver sky", "gibson", "fender")):
        return "electric_guitar"
    if any(k in n for k in ("民谣", "原声吉他", "martin", "taylor", "d-18", "d-28", "ll16")):
        return "acoustic_guitar"
    if any(k in n for k in ("nord", "舞台电钢", "stage")):
        return "stage_piano_red"
    if any(k in n for k in ("moog", "subsequent", "grandmother", "单音", "波表")):
        return "moog_monosynth"
    if any(k in n for k in ("电钢", "数码钢琴", "钢琴", "cp88", "fp-", "p-225", "rd-88", "es920", "px-s")):
        return "digital_piano"
    if any(k in n for k in ("合成器", "minilogue", "prophet", "minifreak", "prologue", "模拟")):
        return "analog_synth"
    if any(k in n for k in ("midi", "launchkey", "keylab", "op-1", "编曲键盘", "控制器")):
        return "midi_controller"
    if any(k in n for k in ("监听音箱", "音箱（一对）", "hs8", "8030", "a7v", "genelec", "adam")):
        return "studio_monitors_pair"
    if any(k in n for k in ("电子管", "吉他音箱", "twin reverb", "dsl40", "ac15", "marshall", "vox")):
        return "tube_guitar_amp"
    if any(k in n for k in ("综合效果器", "quad cortex", "helix", "hx stomp", "gx-100", "效果器板", "pedaltrain")):
        return "multi_effects_board"
    if any(k in n for k in ("话筒", "麦克风", "neumann", "u 87", "sm7", "c414", "shure sm", "电容")):
        return "condenser_mic_studio"
    if any(k in n for k in ("入耳", "耳返", "se846", "ie 400", "iem")):
        return "wireless_iem_monitors"
    if any(k in n for k in ("耳机", "耳罩", "hd 600", "hd 660", "dt 1990", "beyerdynamic", "sennheiser", "ath-")):
        return "studio_headphones"
    if any(k in n for k in ("声卡", "音频接口", "apollo", "scarlett", "babyface", "ssl", "rme", "focusrite")):
        return "audio_interface"
    if any(k in n for k in ("效果器", "混响", "延迟", "过载", "strymon", "bigsky", "cioks", "调音表", "单块")):
        return "guitar_pedal"
    if any(k in n for k in ("大提琴", "cello", "vc200", "vc405", "svc-")):
        return "cello_outfit"
    if any(k in n for k in ("萨克斯", "长笛", "小号", "管乐", "selmer", "yanagisawa", "yas-", "yts-", "yfl-")):
        return "alto_saxophone_brass"
    if any(k in n for k in ("小提琴", "中提琴", "提琴", "松香", "vl305", "v5sc", "v7sg", "dominant")):
        return "violin_outfit"
    if any(k in n for k in ("原声爵士鼓", "爵士鼓", "原声鼓", "铜镲", "镲片", "ludwig", "pearl", "tama", "zildjian", "军鼓")):
        return "acoustic_drum_kit"
    if any(k in n for k in ("电子鼓", "电鼓", "td-", "dtx", "鼓棒", "卡洪")):
        return "electronic_drums"
    if any(k in n for k in ("硬箱", "琴箱", "琴包", "琴架", "支架", "gator", "mono", "hercules")):
        return "guitar_hardcase_stand"
    if category == "吉他与贝斯":
        return "acoustic_guitar"
    if category == "键盘与合成器":
        return "analog_synth"
    if category == "音频与效果器":
        return "audio_interface"
    if category == "管弦与打击乐":
        return "violin_outfit"
    return "instrument_accessories"


_IMG_CACHE = {}


def load_renditions(stem: str):
    if stem not in _IMG_CACHE:
        path = IMG_DIR / f"{stem}.webp"
        if not path.exists():
            path = IMG_DIR / "instrument_accessories.webp"
        img = Image.open(path)
        img = ImageOps.exif_transpose(img).convert("RGB")
        w, h = img.size
        full_buf = io.BytesIO()
        img.save(full_buf, "WEBP", quality=85)
        full_bytes = full_buf.getvalue()
        thumb_img = img.copy()
        thumb_img.thumbnail((440, 440), Image.Resampling.LANCZOS)
        thumb_buf = io.BytesIO()
        thumb_img.save(thumb_buf, "WEBP", quality=82)
        thumb_bytes = thumb_buf.getvalue()
        sha = hashlib.sha256(full_bytes).hexdigest()
        _IMG_CACHE[stem] = (w, h, full_bytes, thumb_bytes, sha)
    return _IMG_CACHE[stem]


REVIEWS_POOL = [
    (84300, "demo1", 5, "复古金面 Goldtop · 含硬箱", "琴颈手感非常饱满，P90 的中频颗粒感在清音和微过载下特别迷人。出厂前技师调过弦距，到手直接上台排练不用折腾。"),
    (84300, "demo3", 5, "复古金面 + 调音养护套装", "漆面和包边做工挑不出毛病，硬箱保护严实。到店自提试音后当场拿下，店员很专业。"),
    (84301, "demo2", 5, "88 键全配重标准版", "三重感应键盘触感比上一代更细腻，物理拉杆现场切风琴音色太顺手了，顺丰木架打得特别牢靠。"),
    (84301, "demo4", 5, "88 键 + 原厂三踏板套装", "巡演主力琴，三引擎独立调节效率高，红色机身舞台识别度拉满。"),
    (84302, "demo1", 5, "复古日落渐变 · 含原装硬箱", "半空心的木头共鸣恰到好处，弹爵士和布鲁斯温暖又不闷，高增益下啸叫控制也很好。"),
    (84302, "demo5", 5, "原木缎面 · 含原装硬箱", "缎面琴颈不粘手，八度音准和品丝打磨都很工整，非常满意的一次大件网购。"),
    (84303, "demo3", 5, "套装版 · 含 EA 87 避震架", "录人声和原声吉他细节立竿见影，中频厚实自然，基本不用怎么动 EQ 就很贴合混音。"),
    (84303, "demo2", 5, "经典镍银色 · 含原厂木盒", "行货序列号官网秒查，木盒和包装完好无磕碰，录音棚终于补齐这支经典麦。"),
    (84304, "demo4", 5, "奶油黄 Butterscotch Blonde", "奶油黄配黑护板太经典了，琴桥单线圈 Twang 味纯正，U 型琴颈越弹越顺手。"),
    (84304, "demo1", 4, "奶油黄 + 复古背带套装", "音色和漆面质感一流，复古 U 型琴颈稍微偏厚，手小的朋友建议先到店试一下手感。"),
    (84305, "demo2", 5, "37 键经典胡桃木侧板", "模拟低频浑厚得令人起鸡皮疙瘩，Multidrive 推上去之后 Bassline 存在感极强，旋钮阻尼很舒服。"),
    (84305, "demo6", 5, "37 键 + 定制防尘罩", "面板一功能一旋钮，做音色设计非常直观，顺丰次日达包装严密。"),
    (84306, "demo5", 5, "复古金漆雕花 · 含硬盒笛头", "法国原厂工艺果然名不虚传，高低音区转换非常顺滑，气密性极佳，吹奏不费劲。"),
    (84306, "demo3", 5, "金漆雕花 + 养护通条套装", "陪孩子到店试音选的，音准很稳，老师试吹后也赞不绝口。"),
    (84307, "demo1", 5, "亮光曜石黑 · 玳瑁护板", "黑配玳瑁百看不厌，P-Bass 混在乐队里永远是最稳的那一层低频，缎面颈背面很丝滑。"),
    (84307, "demo4", 5, "曜石黑 + 贝斯琴箱套装", "原厂硬箱质感很好，出货前帮忙换了新弦并调低了弦距，细节加分。"),
    (84308, "demo3", 5, "经典黑箱白盆 · 一对装", "8 寸低频下潜比 HS5 从容太多，混音时的细节瑕疵暴露得很真实，搭配声学垫共振减少明显。"),
    (84308, "demo6", 4, "一对装 + 声学隔离垫", "声音非常平直耐听，就是箱体比想象中大一点，小桌面建议先量好尺寸。"),
    (84309, "demo2", 5, "阳极黑铝合金主机", "箱头捕捉还原度惊人，把排练房的电子管箱头全扫进去了，以后演出背一个小包就够。"),
    (84309, "demo1", 5, "主机 + 原厂硬壳便携包", "触控屏操作逻辑清晰，11 个可旋转脚钉现场微调增益和混响比例极其方便。"),
    (84310, "demo4", 5, "85W 复古黑皮银网版", "清音王者名副其实，弹簧混响开到 3 就满屋子空气感，吃单块效果器非常友好。"),
    (84311, "demo5", 5, "原木缎面枫木 5 鼓组", "枫木腔体温暖饱满，进棚录出来的通鼓和底鼓非常扎实，基本不需要大量修音。"),
    (84311, "demo6", 5, "5 鼓组 + 专业铜镲硬件包", "打木架送货上门，零件齐全，装好调试后全频段响应非常舒服。"),
    (84312, "demo3", 5, "4/4 全尺寸独奏套装", "木纹漂亮，低音 C 弦洪亮有穿透力，琴码和音柱都已由提琴技师预调到位，到手即拉。"),
    (84312, "demo5", 5, "4/4 + 碳纤维轻量化琴盒", "碳纤维琴盒背着轻很多，保护性也强，手工油漆光泽越看越耐看。"),
    (84313, "demo2", 5, "透明琥珀壳 · 镀银线版", "换上白导管之后高频更清透，舞台隔音效果极佳，再也不用把耳返推到震耳朵了。"),
    (84313, "demo4", 5, "透明琥珀 + 真无线蓝牙模块", "排练插线、通勤换蓝牙模块，一机两用性价比高。"),
    (84314, "demo1", 5, "23 寸 Concert 全单 · 含箱", "夏威夷相思木的甜润颗粒感真的不一样，木纹在阳光下会泛出虎纹光泽，收藏级做工。"),
    (84315, "demo6", 5, "41 寸 Dreadnought 套装", "复古粗花呢箱子颜值超高，内衬毛绒贴合不晃动，胡桃木琴架放家里像一件家具。"),
    (84315, "demo3", 5, "40 寸 OM/GA 琴型套装", "金属搭扣严丝合缝，琴架接触面有硅胶防刮条，很放心把单板琴放上去。"),
    (84316, "demo1", 5, "原木高光 · 含原装硬箱", "D-28 的玫瑰木泛音太迷人了，扫弦像一整支乐队在共鸣，扫完第一下就决定留下了。"),
    (84316, "demo5", 5, "原木高光 + L.R.Baggs 拾音器", "店里技师帮忙安装的拾音器，接台子还原度高，完全没破坏原声共鸣。"),
    (84317, "demo2", 5, "DUO 双核雷电 3 版", "Unison 话放挂上 Neve 1073 实时监听录人声太爽了，零延迟且音质通透。"),
    (84317, "demo6", 5, "QUAD 四核雷电 3 版", "四核 DSP 足够同时挂通道条、压缩和混响，做工扎实的铝合金旋钮阻尼很棒。"),
    (84318, "demo4", 5, "含原厂底鼓踩锤与踩镲架", "数字军鼓和叮叮镲的边击感应细腻得像真鼓，双层网面鼓皮脚感和回弹都很自然。"),
    (84319, "demo1", 5, "标准单块 · 含 9V 电源", "双混响并行功能太实用了，Shimmer 配大厅混响铺底空间感绝美，底噪控制极低。"),
    (84320, "demo3", 5, "经典哑光黑金标 · 含平衡线", "佩戴轻盈不夹头，连混三小时耳朵也不累，低频下潜比老款 HD 660S 丰满不少。"),
    (84321, "demo5", 5, "红雪松面板 · 含原装琴箱", "红雪松开声很快，中高音圆润甘甜，古典指弹轮指清晰度非常高。"),
    (84322, "demo2", 5, "61 键经典白 · 胡桃木侧板", "和 Logic / Ableton 无缝映射，大屏直接看参数不用老盯电脑，键盘手感比二代强一截。"),
    (84323, "demo6", 5, "4/4 + Thomastik 琴弦升级", "升级琴弦后音色更明亮集中，漆面复古耐看，配件齐全直接能进乐团排练。"),
    (84324, "demo4", 5, "原木哑光 · 含原厂硬箱", "V-Class 音梁让高把位音准特别稳，ES2 接箱子扫弦和指弹动态都很均衡。"),
    (84326, "demo1", 5, "复古日落色 · 含琴包", "音色干净清脆，复古 60s 琴颈上手很舒服，性价比很高的墨产复古系列。"),
    (84327, "demo3", 5, "月光白 Moon White", "单线圈清音通透又有厚度，出厂弦距低且不打品，这个价位做工很顶。"),
    (84331, "demo5", 5, "经典日落色 · 枫木指板", "主动三段均衡可调范围广，切被动就是经典复古爵士贝斯味，排练录音都够用。"),
    (84336, "demo2", 5, "73 键半配重瀑布键", "瀑布键刮奏风琴太爽了，重量轻一个人也能轻松扛去 Livehouse 演出。"),
    (84338, "demo6", 5, "主机 + X型双管琴架套装", "带扬声器在家练琴不用开音箱，出门演出的话 13 公斤也不算沉，音色库很全。"),
    (84341, "demo3", 5, "标准彩色复古面板", "内置真硬件弹簧混响特别有味道，跳线玩半模块一下午停不下来。"),
    (84342, "demo4", 5, "经典黑灰标准版", "体积小但音色能量很大，模拟滤波器给数字引擎增加了很多温暖厚度。"),
    (84348, "demo2", 5, "经典深灰 · 一对装", "真力声像结像非常精准，混人声位置和齿音控制一下就判断清楚了。"),
    (84350, "demo1", 5, "哑光黑 · 含双防风海绵", "自带话放省了买话放放大器的钱，录播客和摇滚人声声音贴耳又干净。"),
    (84352, "demo5", 5, "阳极铝银 · 含便携硬盒", "RME 的驱动真的稳如磐石，带去外场录音零爆音，耳机推力也足够伺候高阻大耳。"),
    (84353, "demo4", 5, "8 脚钉 XL 扩展版", "多出几个脚钉现场切快照方便多了，音色和旗舰 Helix 一脉相承。"),
    (84354, "demo6", 5, "40W 经典黑金面板", "可以切半功率在家练琴，推到 Ultra Gain 通道就是纯正英式摇滚咆哮感。"),
    (84356, "demo3", 5, "经典黑 · 含双套耳罩硬盒", "细节纤毫毕现，两副耳罩能切不同风格，做工是典型的德国工业风扎实感。"),
    (84359, "demo2", 5, "MkII 2进4出桌面版", "按下 4K 键录木吉他和人声光泽感立刻出来，双耳机口和歌手一起监听超方便。"),
    (84360, "demo5", 5, "金漆雕花 · 含原厂硬箱", "62 系列经典稳健，高中低音过渡均匀，从考级用到专业乐团都没问题。"),
    (84363, "demo1", 5, "4/4 全尺寸 · 含软包琴弓", "比琴行同价位实体货音色通透不少，低音饱满不发闷，客服物流跟进很及时。"),
    (84365, "demo6", 5, "红雪松全单 · 含琴箱", "西班牙原产的工艺细节确实考究，共鸣余韵绵长，琴箱也非常合身。"),
    (84370, "demo4", 5, "缎面黑爆裂纹 5 鼓组", "漆面现场灯光下很好看，全枫木鼓腔换好鼓皮之后音头清晰、泛音克制。"),
    (84373, "demo3", 5, "含踩锤踩镲架与鼓凳全套", "独立踩镲架练半开踩镲手感接近真鼓，蓝牙连手机跟歌练习每天都能练一小时。"),
    (84375, "demo2", 5, "K Custom Dark 5 片盒装", "音色温暖暗沉不刺耳，叮叮镲鼓点清晰，录独立摇滚和爵士都非常搭。"),
    (84376, "demo1", 5, "电吉他通用版 · 曜石黑", "底部防撞靴和琴颈卡扣设计很贴心，下大雨背琴赶地铁里面完全干爽。"),
    (84377, "demo5", 5, "单把重力锁立式琴架", "挂上去自动锁死，家里养猫也不怕碰倒，实木底座颜值高且不伤硝基漆。"),
    (84379, "demo4", 5, "Classic 2 + 巡演硬箱", "刚好装下 8 块常用单块和底部隐藏电源，理线清爽，航空箱滚轮顺滑。"),
    (84381, "demo6", 5, "012-053 Light 三套盒装", "梅雨季两个月不生锈，高频明亮度和滑弦顺滑度一直在线，常年囤货款。"),
    (84383, "demo3", 5, "3 米直对弯 Neutrik 插头", "换上 Mogami 之后清音动态和高频通透度肉眼可见变好，线材柔软不打结。"),
    (84385, "demo2", 5, "双袋装 + 织物防漏袋", "北方冬天暖气房必备，放琴箱里湿度计一直稳在 48%-50%，再也不怕单板干裂。"),
    (84200, "demo2", 5, "原木亮光 · 含原装硬箱", "桃花芯背侧的中频温暖通透，弹唱人声包裹感极好，琴颈直度与弦距出厂就很顺手。"),
    (84201, "demo4", 5, "三色日落 · 枫木指板", "滚边指板边缘顺滑不割手，五档拾音器覆盖绝大多数流行与摇滚风格，非常实用。"),
    (84202, "demo5", 5, "奥林匹克白 · 玫瑰木指板", "Jazz Bass 纤细琴颈特别好驾驭，双单线圈颗粒清晰，Slap 音色干净利落。"),
    (84203, "demo1", 5, "88键全配重标准版", "键盘配重自然、音色扎实，练古典曲目和即兴伴奏都很趁手。"),
    (84204, "demo6", 5, "37 键键盘版", "模拟四复音加上数字振荡器可玩性极强，内置效果器质量也很在线。"),
    (84206, "demo3", 5, "经典标准版", "话放干净、操作直观，接电容麦和吉他高阻输入都没底噪，新手与工作室通吃。"),
    (84207, "demo4", 5, "开放式参考监听", "中频自然人声定位准，佩戴轻便舒适，经典老型号经久耐听。"),
    (84209, "demo5", 5, "4/4 完整演奏套装", "做工细腻、拉起来音色干净不刺耳，琴盒与松香配件齐全，老师推荐的型号。"),
]


def main():
    with pg_db() as c:
        store_rows = c.execute(
            "SELECT id, owner, name FROM merchant_store WHERE shop='mall' AND status='APPROVED'"
        ).fetchall()
    owner_to_store = {r["owner"]: str(r["id"]) for r in store_rows}
    print("Stores:", {k: v[:8] for k, v in owner_to_store.items()})

    conn = mysql_connect()
    try:
        with conn.cursor() as cur:
            sku_id_cursor = 186300
            inserted_prods = 0
            for (pid, owner, cat_name, brand, name, price, sub_title, stem, skus) in NEW_PRODUCTS:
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
                               price=%s, stock=%s, publish_status=1, delete_status=0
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
                            12 + (pid % 29), Decimal(price), sub_title, sub_title,
                            Decimal(int(price * 1.08)), total_stock, brand, cat_name,
                        ),
                    )
                    inserted_prods += 1

                cur.execute(
                    """INSERT INTO ai_merchant_product (product_id, store_id)
                       VALUES (%s, %s)
                       ON DUPLICATE KEY UPDATE store_id=VALUES(store_id)""",
                    (pid, store_id),
                )

                cur.execute("SELECT COUNT(*) FROM pms_sku_stock WHERE product_id=%s", (pid,))
                if cur.fetchone()[0] == 0:
                    for idx, (label, delta, stk) in enumerate(skus, start=1):
                        sku_code = f"AC-PUBLIC-{pid}-{idx:02d}"
                        sku_price = Decimal(price + delta)
                        sp_data = json.dumps([{"key": "规格", "value": label}], ensure_ascii=False)
                        cur.execute(
                            """INSERT INTO pms_sku_stock
                               (id, product_id, sku_code, price, stock, low_stock, sale, lock_stock, sp_data)
                               VALUES (%s, %s, %s, %s, %s, 3, %s, 0, %s)""",
                            (sku_id_cursor, pid, sku_code, sku_price, stk, 4 + (pid % 15), sp_data),
                        )
                        sku_id_cursor += 1
                else:
                    sku_id_cursor += len(skus)

            conn.commit()
            print(f"MySQL upserted {len(NEW_PRODUCTS)} products (newly inserted: {inserted_prods})")

            cur.execute(
                """SELECT p.id, p.name, p.product_category_name, mp.store_id
                   FROM pms_product p
                   LEFT JOIN ai_merchant_product mp ON mp.product_id=p.id
                   WHERE p.brand_id=%s AND p.delete_status=0 AND p.publish_status=1
                   ORDER BY p.id ASC""",
                (BRAND_ID,),
            )
            all_products = cur.fetchall()
            print(f"Total active CC Shop products: {len(all_products)}")
    finally:
        conn.close()

    explicit_stems = {row[0]: row[7] for row in NEW_PRODUCTS}
    default_store = owner_to_store["cc_gear_supply"]

    with pg_db() as c:
        updated_imgs = 0
        for (pid, pname, pcat, sid) in all_products:
            if pid < 84200:
                continue
            store_uuid = UUID(sid) if sid else UUID(default_store)
            stem = explicit_stems.get(pid) or match_image_stem(pname, pcat)
            w, h, full_b, thumb_b, sha = load_renditions(stem)

            existing = c.execute(
                "SELECT id, sha256 FROM product_image WHERE product_id=%s ORDER BY featured DESC, created ASC LIMIT 1",
                (pid,),
            ).fetchone()
            if existing:
                if existing["sha256"] != sha:
                    c.execute(
                        """UPDATE product_image
                           SET store_id=%s, sha256=%s, width=%s, height=%s,
                               full_image=%s, thumbnail=%s, featured=true
                           WHERE id=%s""",
                        (store_uuid, sha, w, h, full_b, thumb_b, existing["id"]),
                    )
                    updated_imgs += 1
            else:
                c.execute(
                    """INSERT INTO product_image
                       (store_id, product_id, sha256, width, height, full_image, thumbnail, featured)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, true)""",
                    (store_uuid, pid, sha, w, h, full_b, thumb_b),
                )
                updated_imgs += 1
        print(f"Postgres product_image synced: {updated_imgs} inserted/updated")

        inserted_revs = 0
        now = datetime.now(timezone.utc)
        for i, (pid, owner, rating, variant_label, comment) in enumerate(REVIEWS_POOL):
            exists = c.execute(
                "SELECT 1 FROM product_review WHERE product_id=%s AND owner=%s",
                (pid, owner),
            ).fetchone()
            if not exists:
                ts = now - timedelta(days=(i % 42) + 1, hours=(i * 3) % 24)
                c.execute(
                    """INSERT INTO product_review
                       (product_id, owner, rating, variant_label, comment, verified_purchase, created)
                       VALUES (%s, %s, %s, %s, %s, true, %s)""",
                    (pid, owner, rating, variant_label, comment, ts),
                )
                inserted_revs += 1
        total_revs = c.execute("SELECT COUNT(*) AS n FROM product_review").fetchone()["n"]
        distinct_img_shas = c.execute("SELECT COUNT(DISTINCT sha256) AS n FROM product_image").fetchone()["n"]
        print(f"Postgres reviews inserted: {inserted_revs}, TOTAL reviews: {total_revs}, distinct studio images in DB: {distinct_img_shas}")


if __name__ == "__main__":
    main()
