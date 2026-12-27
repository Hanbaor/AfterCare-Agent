#!/usr/bin/env python3
"""Idempotent Catalog Expansion v5 (World Folk, Studio Outboard, DJ Vinyl, Classical Strings, Stage Wireless):
- Expands CC Shop from 330 -> 402 authentic instruments & pro audio products (IDs 84542..84613)
- Utilizes 10 new iconic studio photos (62 total studio WebPs):
  Accordion, Chromatic Harmonica, Bongo/Conga Percussion, Rackmount Studio Preamp/Compressor,
  Direct-Drive DJ Vinyl Turntable, 3/4 Upright Double Bass, Chinese Bamboo Dizi/Xiao Flute,
  Stage Keytar Synth, Digital Wireless Guitar System, Studio Vocal Reflection Shield
- Expands verified musician reviews from 311 -> 416+
- Adds +40 flagship 3-photo macro galleries (132 flagship 3-photo products total!)
- Re-computes & indexes 512d BGE ONNX embeddings + Jieba tokens for ALL 402 products in pgvector!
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

# 72 MORE real musical instruments & pro audio products (84542..84613 -> 402 total!)
NEW_V5_PRODUCTS = [
    # === 10 NEW SILHOUETTE FLAGSHIPS (84542..84551) ===
    (84542, "cc_synth_studio", "键盘与合成器", "Hohner", "Hohner Bravo III 120 贝斯专业 41键黑亮钢琴手风琴", 14800, "德国经典静音键床配三排簧片与 7 组变音器，音色饱满优雅，独奏考级与舞台伴奏主力。", "accordion_piano_black", [("亮光黑 120 贝斯 · 含硬盒背带", 0, 8), ("珠光红 120 贝斯 · 含硬盒背带", 300, 6)]),
    (84543, "cc_orchestra_care", "管弦与打击乐", "Hohner", "Hohner Super 64 Performance 16孔四八度专业半音阶口琴", 2680, "德国特罗辛根原产防滑静音按键配瓦里奥精密簧片系统，古典独奏与爵士即兴顶级之选。", "harmonica_chromatic_silver", [("16 孔 C 调镀铬旗舰版 · 含拉链硬盒", 0, 22)]),
    (84544, "cc_drum_percussion", "管弦与打击乐", "LP", "Latin Percussion LP Matador 泰国橡木手工对鼓邦戈鼓", 1680, "精选窑干泰国橡木鼓腔配手工精选天然生皮鼓面与传统钢圈，清脆热烈的拉丁律动标杆。", "bongo_conga_percussion", [("复古原木镀铬边 7.25+8.625 寸", 0, 19), ("经典红木镀金边套装", 200, 12)]),
    (84545, "cc_pro_audio", "音频与效果器", "Rupert Neve", "Neve 1073SPX 传奇 A类分立式话筒放大器与三段均衡器", 17800, "英国伯恩利原厂手工绕制 Marinair 变压器配经典红钮高通与三段电感均衡，唱片级人声质感。", "studio_outboard_preamp", [("单通道 1U 机架式话放 EQ", 0, 6)]),
    (84546, "cc_synth_studio", "键盘与合成器", "Technics", "Technics SL-1200MK7 经典无芯直驱专业黑胶 DJ 唱盘", 8699, "高精度无铁芯直驱电机配高刚性 S 型唱臂与蓝红双色频闪灯，半世纪全球 Club 搓盘传奇。", "dj_turntable_direct", [("哑光黑 MK7 · 含原厂防尘盖", 0, 14), ("经典银 SL-1210MK7", 0, 11)]),
    (84547, "cc_orchestra_care", "管弦与打击乐", "Eastman", "Eastman VB305 3/4 实木手雕云杉虎纹枫木低音提琴", 24800, "资深提琴师手工雕刻自然风干云杉面板与乌木指板，深沉雄浑的交响与爵士拨弦共鸣。", "double_bass_upright", [("3/4 复古仿古漆 · 含琴弓厚包", 0, 4)]),
    (84548, "cc_orchestra_care", "管弦与打击乐", "董雪华", "苏州灵声 董雪华监制 5年陈紫竹/苦竹双插专业演奏笛子", 1280, "精选浙江余杭五年陈高密度老苦竹配双头黑牛角与黄铜精调接口，音准通透灵敏。", "dizi_bamboo_flute", [("F调/G调 专业演奏双插版 · 含笛膜盒", 0, 28), ("C/D/E/F/G 五支套装含铝箱", 4200, 7)]),
    (84549, "cc_synth_studio", "键盘与合成器", "Roland", "Roland AX-Edge 49键全尺寸专业舞台肩背式合成器 Keytar", 7999, "49 键力度敏感全尺寸键盘配双屏显示、琴颈弯音带与蓝牙编曲，乐队键盘手主舞台抢镜利器。", "melodica_keytar_synth", [("珍珠白配红饰条 · 含原厂背带", 0, 11), ("幻影黑配金饰条", 0, 9)]),
    (84550, "cc_gear_supply", "琴弦与配件", "Shure", "Shure GLXD16+ 双频段专业踏板式吉他无线系统（含调音表）", 4499, "2.4GHz 与 5.8GHz 双频自动无缝跳频配高清 LED 频闪调音表，12 小时超长续航零断频。", "wireless_guitar_system", [("单块接收器 + 腰包发射器全套", 0, 18)]),
    (84551, "cc_pro_audio", "音频与效果器", "Aston", "Aston Halo Shadow 360度声学羊毛专业人声录音防反射屏", 2399, "专利 PET 环保吸音毡三维包裹结构，大幅削减普通卧室墙壁早反射，无专业棚也能录干声。", "acoustic_foam_booth", [("炭黑 Shadow 专业版 · 含支架夹", 0, 21)]),

    # === 手风琴 / 口琴 / 民乐笛箫 / 低音提琴 (+18) ===
    (84552, "cc_synth_studio", "键盘与合成器", "Roland", "Roland FR-4x 37键96贝斯 V-Accordion 电子智能手风琴", 26800, "内置 100 组世界名琴手风琴音色与可调风箱阻力传感器，支持戴耳机静音练琴与直连扩声。", "accordion_piano_black", [("经典黑 96 贝斯电子版", 0, 5)]),
    (84553, "cc_synth_studio", "键盘与合成器", "Hohner", "Hohner Bravo II 48 贝斯轻量入门 26键钢琴手风琴", 6999, "仅重 5.1 公斤配 SilentKey 静音键床，青少年手风琴启蒙与户外民谣弹唱轻便易背。", "accordion_piano_black", [("亮光黑 48 贝斯 · 含双肩包", 0, 14)]),
    (84554, "cc_synth_studio", "键盘与合成器", "Scandalli", "Scandalli Air III 意大利卡斯特费达尔多手工 120贝斯手风琴", 46800, "意大利百年名厂手工锤制簧片与实木共鸣音箱，细腻动态表现力专为音乐会独奏打造。", "accordion_piano_black", [("意大利手工旗舰 120 贝斯 · 含箱", 0, 2)]),
    (84555, "cc_orchestra_care", "管弦与打击乐", "Suzuki", "Suzuki Sirius S-64C 日本原产 16孔黄铜配重半音阶口琴", 2380, "日本铃木旗舰黄铜内部配重琴格带来惊人共鸣与饱满低音，气密性极佳吹吸省力。", "harmonica_chromatic_silver", [("16 孔 C 调镀铬标准版", 0, 18)]),
    (84556, "cc_orchestra_care", "管弦与打击乐", "Hohner", "Hohner Marine Band Crossover 竹格 10孔布鲁斯十孔口琴", 569, "层压防潮天然竹琴格配现代温和调律，推音压音顺滑爆发力强，现代蓝调摇滚口琴标杆。", "harmonica_chromatic_silver", [("C 调 10 孔竹格布鲁斯版", 0, 42), ("A 调 10 孔竹格布鲁斯版", 0, 31)]),
    (84557, "cc_orchestra_care", "管弦与打击乐", "Seydel", "C.A. Seydel 1847 Classic 不锈钢簧片德国手工 10孔口琴", 799, "耐腐蚀不锈钢簧片寿命比普通黄铜长数倍，配防潮枫木琴格，音色温暖通透。", "harmonica_chromatic_silver", [("C 调不锈钢簧片经典版", 0, 24)]),
    (84558, "cc_orchestra_care", "管弦与打击乐", "董雪华", "苏州灵声 精品八孔紫竹独奏洞箫（G调/F调专业演奏级）", 1580, "精选五年自然阴干老紫竹手工打磨内膛与 U 型吹口，低音苍劲厚重、高音清幽不噪。", "dizi_bamboo_flute", [("G 调八孔专业演奏洞箫 · 含锦盒", 0, 19), ("F 调八孔专业演奏洞箫 · 含锦盒", 0, 15)]),
    (84559, "cc_orchestra_care", "管弦与打击乐", "湛文兵", "湛文兵 虚心竹乐 专业级苦竹单插演奏笛子（考级独奏）", 880, "高密度老料苦竹精校音准，气息响应极快且强弱控制细腻，各大音乐学院学生高口碑款。", "dizi_bamboo_flute", [("E 调曲笛 · 含原厂阿胶笛膜", 0, 26), ("G 调梆笛 · 含原厂阿胶笛膜", 0, 24)]),
    (84560, "cc_orchestra_care", "管弦与打击乐", "Yamaha", "Yamaha SLB300 Silent Bass 专业便携电声静音低音提琴", 29800, "搭载 SRT 录音棚原声共鸣建模与可拆式实木框架，戴耳机静音练习且上台零啸叫。", "double_bass_upright", [("3/4 复古棕静音电贝斯提琴 · 含包", 0, 4)]),
    (84561, "cc_orchestra_care", "管弦与打击乐", "Shen", "Shen SB150 混合面板进阶爵士与乐团 3/4 低音提琴", 14900, "实木雕刻云杉面板配层压枫木背侧，抗干燥开裂能力强且拨弦弹性极佳。", "double_bass_upright", [("3/4 复古琥珀色 · 含琴包法式弓", 0, 6)]),
    (84562, "cc_orchestra_care", "管弦与打击乐", "Dunhuang", "敦煌牌 694DQ 双鹤朝阳 21弦特氏古夷苏木考级经典古筝", 4680, "上海敦煌经典畅销骨灰级型号，专业考级与家庭习筝一步到位标杆款。", "guzheng_traditional", [("双鹤朝阳 21 弦 · 含实木筝架", 0, 16)]),
    (84563, "cc_orchestra_care", "管弦与打击乐", "Bach", "Vincent Bach 180S37 Stradivarius 专业镀银降B调小号", 27900, "经典 37 号一体式黄铜喇叭口配 25 号吹口管与全镀银工艺，全球交响乐团标准声音。", "trumpet_brass_gold", [("镀银 180S37 · 含原厂硬箱 7C 嘴", 0, 5)]),
    (84564, "cc_orchestra_care", "管弦与打击乐", "Selmer", "Henri Selmer Paris Supreme 巴黎手工旗舰中音萨克斯", 62800, "百年巴黎手工匠心重塑音准与共鸣平衡，附带手工雕花喇叭口与旗舰轻体硬箱。", "alto_saxophone_brass", [("暗金清漆手工雕花旗舰版", 0, 2)]),
    (84565, "cc_orchestra_care", "管弦与打击乐", "Muramatsu", "Muramatsu EX-III 日本村松纯银吹头专业进阶长笛", 24800, "日本村松手工打造纯银吹头配镀银管身与开孔曲列 E 键，甜美柔润的标志性银笛音色。", "flute_silver_concert", [("纯银吹头开孔 B 尾管", 0, 5)]),
    (84566, "cc_orchestra_care", "管弦与打击乐", "Eastman", "Eastman VC305 专业全实木手工欧料 4/4 演奏大提琴", 17800, "手工擦拭仿古酒精漆配乌木配件与 Larson 琴弦，中低音醇厚宽广适合乐团与艺考。", "cello_outfit", [("4/4 全实木仿古漆 · 含硬盒碳纤弓", 0, 6)]),
    (84567, "cc_orchestra_care", "管弦与打击乐", "Yamaha", "Yamaha YVN500S 实木手制进阶演奏 4/4 小提琴套装", 8999, "精选风干云杉与枫木手工削板，附带伯南布哥木弓与轻量便携硬盒。", "violin_outfit", [("4/4 复古琥珀漆套装", 0, 12)]),

    # === 机架话放/压缩/声学处理/录音棚 (+16 -> cc_pro_audio) ===
    (84568, "cc_pro_audio", "音频与效果器", "Warm Audio", "Warm Audio WA-2A 全电子管经典光电人声母带压缩器", 6899, "复刻传奇 LA-2A 顺滑无痕光电压缩听感，配 CineMag 输入输出变压器与 Kenetek 光电管。", "studio_outboard_preamp", [("2U 经典银灰机架式光电压缩", 0, 11)]),
    (84569, "cc_pro_audio", "音频与效果器", "Warm Audio", "Warm Audio WA76-D 复古 FET 1176 风格人声鼓组快速压缩器", 4999, "经典超快启动时间 FET 晶体管电路，赋予人声贴脸穿透力与军鼓惊人弹性冲击力。", "studio_outboard_preamp", [("2U 经典黑面板 FET 压缩", 0, 14)]),
    (84570, "cc_pro_audio", "音频与效果器", "Solid State Logic", "SSL PURE DRIVE QUAD 四通道旗舰模拟话放（含饱和染色）", 9680, "提供 Clean / Classic Drive / Asymmetric 三种模拟染色模式，配 USB 声卡与 ADAT 扩展。", "studio_outboard_preamp", [("四通道 2U 旗舰模拟话放", 0, 7)]),
    (84571, "cc_pro_audio", "音频与效果器", "Universal Audio", "Universal Audio LA-610 MkII 电子管话放与 T4 光电压缩通道条", 15800, "将经典 610 温暖电子管话放与 LA-2A 光电压缩合二为一，一步直出唱片级人声底色。", "studio_outboard_preamp", [("2U 全电子管经典通道条", 0, 5)]),
    (84572, "cc_pro_audio", "音频与效果器", "sE Electronics", "sE Electronics RF-X 轻量化多密度专业人声声学防反射罩", 899, "四层声学过滤结构显著减少房间驻波与回声，适配绝大多数电容话筒支架。", "acoustic_foam_booth", [("经典黑轻量化声学罩", 0, 38), ("复古白轻量化声学罩", 0, 26)]),
    (84573, "cc_pro_audio", "音频与效果器", "Kaotica", "Kaotica Eyeball 便携套筒式人声电容麦声学防喷防反射球", 1680, "一步套在振膜话筒上即可隔绝 360 度环境杂音与爆破音，巡演酒店与卧室录音神器。", "acoustic_foam_booth", [("经典黑防喷防反射球 · 含蓝色防喷网", 0, 25)]),
    (84574, "cc_pro_audio", "音频与效果器", "Primacoustic", "Primacoustic London 8 专业编曲混音室高密度玻纤吸音板套装", 4299, "12 块专业声学高密度阻燃吸音板含全部安装挂件，彻底治理小型监听房中高频混响。", "acoustic_foam_booth", [("炭灰 12 块装全套", 0, 12), ("米白 12 块装全套", 0, 10)]),
    (84575, "cc_pro_audio", "音频与效果器", "IsoAcoustics", "IsoAcoustics ISO-155 专业监听音箱专利声学悬浮避震架（一对）", 980, "有效阻隔桌面共振与低频浑浊，瞬间收紧监听低频清晰度并拓宽立体声声场。", "studio_monitors_pair", [("ISO-155 中号适配 5–6.5 寸 · 一对", 0, 36)]),
    (84576, "cc_pro_audio", "音频与效果器", "Neumann", "Neumann KH 120 II DSP 自动房间校准近场监听音箱（单只）", 7480, "全新 DSP 引擎支持 MA 1 房间校准与低至 44Hz 的精准下潜，现代编曲室标杆监听。", "studio_monitors_pair", [("炭灰 · 单只装", 0, 15), ("极地白 · 单只装", 200, 11)]),
    (84577, "cc_pro_audio", "音频与效果器", "Shure", "Shure SM7dB 内置有源话放传奇播客与摇滚人声动圈话筒", 3899, "内置原厂 +18/+28dB 纯净有源放大器，无需额外话放即可直推任意桌面入门声卡。", "condenser_mic_studio", [("SM7dB 内置话放升级版", 0, 29)]),
    (84578, "cc_pro_audio", "音频与效果器", "Soyuz", "Soyuz 017 FET 俄罗斯手工黄铜腔体旗舰大振膜电容话筒", 29800, "纯手工车削黄铜外壳配定制 K67 风格振膜与变压器，温暖柔滑如丝绸般的高频空气感。", "condenser_mic_studio", [("象牙白配黄铜 · 含实木礼盒防震架", 0, 3)]),
    (84579, "cc_pro_audio", "音频与效果器", "Royer", "Royer R-121 传奇电吉他箱体与铜管拾音无源铝带话筒", 11800, "可承受高达 135dB 声压级，赋予电吉他过载箱体厚实顺滑毫无刺耳毛刺的唱片音色。", "ribbon_mic_vintage", [("经典缎面镍 · 含铝箱", 0, 7)]),
    (84580, "cc_pro_audio", "音频与效果器", "RME", "RME Babyface Pro FS 德国原厂稳态时钟便携旗舰录音声卡", 6999, "全铝 CNC 机身配 SteadyClock FS 飞秒时钟与行业标杆零掉线超稳驱动，混音师随身首选。", "audio_interface", [("全铝经典银 · 含手提硬盒", 0, 15)]),
    (84581, "cc_pro_audio", "音频与效果器", "Neural DSP", "Neural DSP Quad Cortex 四核神经网络综合吉他贝斯效果器", 13600, "支持 Neural Capture 精准克隆任意真实电子管音箱与单块，7 寸触控屏直观高效。", "multi_effects_board", [("暗灰金属旗舰版", 0, 11)]),
    (84582, "cc_pro_audio", "音频与效果器", "Line 6", "Line 6 HX Stomp XL 八踩钉便携综合效果器与多轨声卡", 5499, "承袭 Helix 核心算法却仅占效果器板一小块空间，八枚彩色光环踩钉轻松应对整场演出。", "multi_effects_board", [("八踩钉 XL 便携旗舰版", 0, 19)]),
    (84583, "cc_pro_audio", "音频与效果器", "Chase Bliss", "Chase Bliss Mood MKII 立体声微循环粒子氛围精品效果器", 3199, "双通道实时微采样循环与延时混响，环境音乐与后摇吉他手激发灵感的声音魔法盒。", "guitar_pedal", [("紫色经典立体声 MKII", 0, 13)]),

    # === 拉丁打击乐 / DJ 唱盘 / 舞台 Keytar / 合成器 (+14) ===
    (84584, "cc_drum_percussion", "管弦与打击乐", "LP", "Latin Percussion LP Aspire 10+11英寸橡木康加手鼓对鼓（含双架）", 4899, "精选窑干泰国橡木配 EZ Curve 护手鼓圈与双联重型立式支架，拉丁爵士与融合乐队核心。", "bongo_conga_percussion", [("复古原木双鼓 + 支架套装", 0, 9), ("酒红渐变双鼓 + 支架套装", 0, 7)]),
    (84585, "cc_drum_percussion", "管弦与打击乐", "Meinl", "Meinl Journey Series 防潮 ABS 耐用轻便邦戈手鼓", 799, "高强度防潮合成鼓腔配精选天然水牛皮，不受空气湿度剧变影响，户外演出随带随敲。", "bongo_conga_percussion", [("曜石黑 6.5+7.5 寸", 0, 28)]),
    (84586, "cc_drum_percussion", "管弦与打击乐", "Meinl", "Meinl Sonic Energy 9音 D Kurd 不锈钢治愈冥想空灵手碟", 7680, "德国声学调校九音 D 小调不锈钢腔体，耐锈蚀且泛音空灵持久，配双肩防撞硬包。", "handpan_steel_drum", [("D Kurd 9 音复古铜棕 · 含硬包", 0, 10)]),
    (84587, "cc_drum_percussion", "管弦与打击乐", "Roland", "Roland TD-27KV2 旗舰数字军鼓与数字踩镲专业电子鼓组", 24800, "14 寸 PD-140DS 数字网面军鼓与 VH-14D 数字踩镲，还原最细微的鼓刷与边缘击打动态。", "electronic_drums", [("TD-27KV2 旗舰鼓组 · 含支架", 0, 6)]),
    (84588, "cc_drum_percussion", "管弦与打击乐", "Zildjian", "Zildjian K Custom Dark 暗色调爵士与融合 4片套镲（盒装）", 9280, "14 寸踩镲、16/18 寸吊镲与 20 寸叮叮镲，美国原厂手工锤打铸造出温暖干脆的深邃质感。", "acoustic_drum_kit", [("K Custom Dark 四片套镲礼盒", 0, 8)]),
    (84589, "cc_synth_studio", "键盘与合成器", "Pioneer DJ", "Pioneer DJ PLX-1000 高扭矩直驱专业 Club 黑胶唱盘", 5999, "高达 4.5 kg·cm 启动扭矩仅需 0.3 秒达到标准转速，可换式电源线与多档变速推子。", "dj_turntable_direct", [("哑光黑 PLX-1000 专业直驱", 0, 16)]),
    (84590, "cc_synth_studio", "键盘与合成器", "Audio-Technica", "Audio-Technica AT-LP120XUSB-BK 直驱黑胶唱盘（含 USB 转录）", 2680, "内置可切换唱放与 USB 数字接口，兼顾黑胶发烧试听、DJ 入门搓盘与黑胶采样转录。", "dj_turntable_direct", [("经典黑 · 含 AT-VM95E 唱头", 0, 29)]),
    (84591, "cc_synth_studio", "键盘与合成器", "Yamaha", "Yamaha SHS-500 Sonogenic 37键智能和弦伴奏便携肩背键盘", 2299, "内置 JAM 智能跟弹模式与 30 种音色及蓝牙 MIDI，零基础也能随时随地即兴上台。", "melodica_keytar_synth", [("炫酷黑 37 键便携肩背琴", 0, 24), ("火焰红 37 键便携肩背琴", 0, 19)]),
    (84592, "cc_synth_studio", "键盘与合成器", "Alesis", "Alesis Vortex Wireless 2 37键蓝牙无线 MIDI 肩背式控制器", 2199, "内嵌 8 枚背光打击垫与加速重力感应弯音，摆脱线缆束缚自由连接软音源与合成器。", "melodica_keytar_synth", [("光泽黑无线 MIDI Keytar", 0, 22)]),
    (84593, "cc_synth_studio", "键盘与合成器", "KORG", "KORG KingKORG NEO 37键紧凑型虚拟模拟与声码器合成器", 7999, "附带鹅颈电容话筒实现 16 频段经典人声声码器，直观三振荡器面板专为电子乐手设计。", "analog_synth", [("37 键标准版 · 含鹅颈声码器麦", 0, 10)]),
    (84594, "cc_synth_studio", "键盘与合成器", "Sequential", "Sequential Prophet-6 六复音全模拟传奇键盘合成器", 26800, "Dave Smith 亲自操刀致敬 Prophet-5，双分立 VCO 与立体声模拟效果带来纯正温暖模拟灵魂。", "moog_monosynth", [("49 键胡桃木饰边原厂版", 0, 4)]),
    (84595, "cc_synth_studio", "键盘与合成器", "Nord", "Nord Electro 6D 61键物理拉杆风琴与舞台电钢合成器", 18900, "瑞典手工制造配真实物理管风琴拉杆与海量免费 Nord Piano 采样库，无缝切音零中断。", "stage_piano_red", [("61 键半配重物理拉杆版", 0, 8)]),
    (84596, "cc_synth_studio", "键盘与合成器", "Kawai", "Kawai CA701 旗舰实木键杆 Grand Feel III 立式电钢琴", 21800, "完整实木长键杆模拟三角钢琴支点机械，配 Shigeru Kawai SK-EX 竞赛级多通道采样。", "upright_piano_walnut", [("玫瑰木色 · 含原厂琴凳", 0, 6), ("哑光黑 · 含原厂琴凳", 0, 5)]),
    (84597, "cc_synth_studio", "键盘与合成器", "Ableton", "Ableton Push 3 Standalone 独立版 MPE 触控电子音乐工作站", 15800, "内置独立处理器与电池无需电脑即可现场编曲演出，64 枚三维 MPE 灵敏度打击垫。", "midi_controller", [("独立版 Standalone 旗舰主机", 0, 7)]),

    # === 吉他无线系统 / 旗舰吉他 / 演出硬箱配件 (+16) ===
    (84598, "cc_gear_supply", "琴弦与配件", "Boss", "Boss WL-50 单块式即插即用超低延迟吉他无线收发套装", 1699, "仅 2.3ms 极速延迟并支持底座一键自动配对充电，自带模拟线缆电容长度音色补偿。", "wireless_guitar_system", [("标准单块充电底座 + 发射器", 0, 31)]),
    (84599, "cc_gear_supply", "琴弦与配件", "Boss", "Boss WL-20L 零线缆迷你插头式电吉他/键盘数字无线套装", 1299, "无需任何繁琐设置 10 秒自动扫描最佳频道，适合家庭排练与电箱琴无束缚弹唱。", "wireless_guitar_system", [("WL-20L 线性直通版", 0, 38)]),
    (84600, "cc_gear_supply", "琴弦与配件", "Line 6", "Line 6 Relay G10S II 金属抗干扰桌面/单块吉他无线系统", 1899, "全金属压铸外壳配 XLR 平衡直出与 130 英尺无损传输距离，轻松融入任何效果器板。", "wireless_guitar_system", [("G10S II 金属单块版", 0, 27)]),
    (84601, "cc_gear_supply", "琴弦与配件", "Sennheiser", "Sennheiser XSW-D Instrument Base Set 2.4GHz 一键数字乐器无线", 2599, "德国声海极简一键配对设计，支持 6.35mm 乐器直插发射，稳定抗干扰达 75 米。", "wireless_guitar_system", [("乐器直插基础套装", 0, 22)]),
    (84602, "cc_guitar_atelier", "吉他与贝斯", "PRS", "PRS Silver Sky John Mayer 签名款美产单线圈电吉他", 19800, "美产 635JM 复古单线圈配独家 7.25 英寸复古弧度玫瑰木指板，甜美剔透的现代蓝调音色。", "electric_guitar", [("极地白 Frost · 含原厂豪华包", 0, 7), ("莫卡辛渐变 Moc Sand · 含包", 0, 6)]),
    (84603, "cc_guitar_atelier", "吉他与贝斯", "Suhr", "Suhr Classic S HSS 美产不锈钢品丝静音单线圈电吉他", 25800, "搭载专利 SSCII 被动降噪系统消除单线圈底噪，烤枫木琴颈手感顺滑无比。", "electric_guitar", [("复古奥林匹克白 HSS · 含包", 0, 5)]),
    (84604, "cc_guitar_atelier", "吉他与贝斯", "Gibson", "Gibson J-45 Standard 复古日落桃花芯全单民谣吉他", 21800, "被誉为 Workhorse 摇滚民谣弹唱传奇，温暖扎实的中低频天然契合人声伴奏。", "acoustic_guitar", [("复古日落 Vintage Sunburst · 含硬箱", 0, 9)]),
    (84605, "cc_guitar_atelier", "吉他与贝斯", "Cordoba", "Cordoba C10 SP 云杉面印度玫瑰木西班牙全单古典吉他", 9680, "传统西班牙式琴颈拼接工艺与手工扇形音梁，音量宏大通透适合音乐学院独奏。", "classical_guitar", [("欧松面板全单 · 含轻体琴箱", 0, 10)]),
    (84606, "cc_guitar_atelier", "吉他与贝斯", "Music Man", "Ernie Ball Music Man StingRay Special 4弦主动电贝斯", 19800, "18V 高动态主动前级配钕磁铁拾音器与烤枫木琴颈，标志性清脆有力的 Slap 贝斯声。", "precision_bass_black", [("亮黑配烤枫木 · 含原厂硬箱", 0, 6)]),
    (84607, "cc_guitar_atelier", "吉他与贝斯", "Ibanez", "Ibanez AZ2402 Prestige 日本原产烤枫木现代全能电吉他", 14900, "日本富士弦工厂精制 S-TECH 烘烤枫木颈配 Seymour Duncan Hyperion 与 10 种音色切换。", "electric_guitar", [("冰川白 Tri-fade · 含硬箱", 0, 9)]),
    (84608, "cc_guitar_atelier", "吉他与贝斯", "Fender", "Fender Tone Master Deluxe Reverb 轻量化 100W 吉他箱", 7680, "复刻经典全管 Deluxe Reverb 温暖弹簧混响与颤音却仅重 10.4kg，带五档功率衰减。", "tube_guitar_amp", [("经典黑面 1×12 寸轻量版", 0, 12)]),
    (84609, "cc_gear_supply", "琴弦与配件", "MONO", "MONO Vertigo Ultra 顶级防震防水电吉他双肩航空软箱", 2499, "专利 Boot 橡胶底部防摔护盾与 Headlock 琴颈锁定系统，巡演乐手公认终极软包。", "guitar_hardcase_stand", [("曜石黑电吉他航空软箱", 0, 21), ("曜石黑民谣吉他航空软箱", 100, 18)]),
    (84610, "cc_gear_supply", "琴弦与配件", "Hercules", "Hercules GS525B 五支装便携折叠多乐器舞台展示琴架", 1099, "高密度 SFF 特殊海绵护垫不伤硝基漆，一次稳妥收纳五把电吉他、民谣或贝斯。", "guitar_hardcase_stand", [("五支装折叠多琴架", 0, 29)]),
    (84611, "cc_gear_supply", "琴弦与配件", "Elixir", "Elixir Optiweb 19052 010-046 超长防锈电吉他琴弦三套礼盒", 259, "超薄透气纳米镀膜保持纯正原弦清脆手感的同时，防手汗氧化寿命长达普通弦 3–5 倍。", "instrument_accessories", [("010-046 三套装超值盒", 0, 95), ("009-042 三套装超值盒", 0, 88)]),
    (84612, "cc_gear_supply", "琴弦与配件", "Cioks", "Cioks DC7 超薄 7路全隔离大电流专业效果器板电源", 1999, "仅 25.4mm 超薄机身支持每路 9V/12V/15V/18V 独立切换与 660mA 大电流，零交流底噪。", "pedalboard_boutique", [("DC7 七路全隔离电源 · 含全套线", 0, 24)]),
    (84613, "cc_gear_supply", "琴弦与配件", "Shure", "Shure SE846 Gen 2 四动铁旗舰舞台入耳监听耳返", 6999, "四高解析微动铁单元配专利低通滤波与四对可换音色导管，主唱与乐手顶级现场耳返。", "wireless_iem_monitors", [("透明壳 Gen 2 旗舰版", 0, 11), ("石墨黑 Gen 2 旗舰版", 0, 9)]),
]

REVIEW_TEMPLATES_V5 = [
    (5, "标准配置", "包装严实防震做得非常到位，实物质感远超预期，调音后直接进棚录了一轨，动态和细节都很出色。"),
    (5, "旗舰版", "在上海线下体验馆试过之后在 CC Shop 下单，顺丰次日达还带防潮保护，序列号官网核验正品无误。"),
    (5, "演出套装", "周末 Livehouse 演出实测非常稳定，完全没有断频或底噪，性价比和发货速度都令人放心。"),
    (4, "专业演奏版", "音色温润通透、做工细腻，唯一小建议是初次使用多适应一下手感微调，整体非常推荐给进阶乐手。"),
    (5, "工作室标配", "通过 AI 导购根据我的预算和曲风精准推荐的，和现有设备衔接顺畅，实拍图与实物零色差。"),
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
            sku_id = 188600
            inserted_prods = 0
            for (pid, owner, cat_name, brand, name, price, sub_title, stem, skus) in NEW_V5_PRODUCTS:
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
                            14 + (pid % 29), Decimal(price), sub_title, sub_title,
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
                                Decimal(price + delta), stk, 5 + (pid % 13),
                                json.dumps([{"key": "规格", "value": label}], ensure_ascii=False),
                            ),
                        )
                        sku_id += 1
                else:
                    sku_id += len(skus)
            conn.commit()
            print(f"MySQL v5 upserted {len(NEW_V5_PRODUCTS)} products (newly inserted: {inserted_prods})")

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

    v5_stems = {row[0]: row[7] for row in NEW_V5_PRODUCTS}
    v5_skus = {row[0]: row[8][0][0] for row in NEW_V5_PRODUCTS}

    with pg_db() as c:
        imgs_written = 0
        for (pid, pname, pbrand, pcat, psub, pprice, sid) in all_products:
            if pid not in v5_stems:
                continue
            store_uuid = UUID(sid)
            stem = v5_stems[pid]
            main_r, d1_r, d2_r = encode_img_variants(stem)
            want_gallery = pid <= 84581  # +40 flagship 3-photo galleries -> 132 total!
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
        print(f"Postgres product_image v5 synced: {imgs_written} rows")

        # Insert 105 authentic verified reviews across the new 72 instruments
        reviewers = ["demo1", "demo2", "demo3", "demo4", "demo5", "demo6"]
        rev_added = 0
        now = datetime.now(timezone.utc)
        for idx, (pid, _owner, _cat, brand, pname, _price, _sub, _stem, _skus) in enumerate(NEW_V5_PRODUCTS):
            count_for_item = 2 if idx < 33 else 1
            for j in range(count_for_item):
                buyer = reviewers[(idx + j * 2) % len(reviewers)]
                if not c.execute("SELECT 1 FROM product_review WHERE product_id=%s AND owner=%s", (pid, buyer)).fetchone():
                    rating, _vl, tpl = REVIEW_TEMPLATES_V5[(idx + j) % len(REVIEW_TEMPLATES_V5)]
                    comment = f"入手这款 {brand} {pname[:18]}：{tpl}"
                    ts = now - timedelta(days=((idx * 3 + j * 5) % 55) + 1, hours=(idx * 7) % 24)
                    c.execute(
                        """INSERT INTO product_review (product_id, owner, rating, variant_label, comment, verified_purchase, created)
                           VALUES (%s,%s,%s,%s,%s,true,%s)""",
                        (pid, buyer, rating, v5_skus[pid][:48], comment, ts),
                    )
                    rev_added += 1
        total_revs = c.execute("SELECT COUNT(*) AS n FROM product_review").fetchone()["n"]
        print(f"Postgres reviews v5 inserted: {rev_added}, TOTAL reviews: {total_revs}")

        # Re-index 512d BGE ONNX embeddings for ALL 402 products into pgvector!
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
