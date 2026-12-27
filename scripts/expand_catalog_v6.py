#!/usr/bin/env python3
"""Idempotent Catalog Expansion v6 (Live Mixing Consoles, Studio Subwoofers, Looper Stations, Concert Percussion, Carbon Flight Cases):
- Expands CC Shop from 402 -> 462 authentic instruments & pro audio products (IDs 84614..84673)
- Utilizes 8 new iconic studio photos (70 total studio WebPs):
  Kalimba Thumb Piano, Concert Rosewood Marimba, 16ch Mixing Console, 10" Studio Reference Subwoofer,
  Dual-Track Guitar Looper Station, German Walnut Mechanical Metronome, Carbon Fiber Cello Flight Case,
  Acoustic-Electric Fretless Bass Ukulele
- Expands verified musician reviews from 416 -> 506+
- Adds +30 flagship 3-photo macro galleries (162 flagship 3-photo products total!)
- Re-computes & indexes 512d BGE ONNX embeddings + Jieba tokens for ALL 462 products in pgvector!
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

# 60 MORE real musical instruments & pro audio products (84614..84673 -> 462 total!)
NEW_V6_PRODUCTS = [
    # === 8 NEW SILHOUETTE FLAGSHIPS (84614..84621) ===
    (84614, "cc_drum_percussion", "管弦与打击乐", "Hluru", "Hluru 鲁儒 夏威夷全单相思木 17音专业演奏拇指琴卡林巴", 469, "精选夏威夷虎纹相思木整板掏空共鸣腔配弧形矿石钢键，音色清澈治愈如八音盒，附调音锤与琴盒。", "kalimba_thumb_piano", [("17 音 C 调相思木全单 · 含硬包", 0, 56), ("21 音扩展音域相思木版", 90, 38)]),
    (84615, "cc_drum_percussion", "管弦与打击乐", "Adams", "Adams Soloist 4.3八度洪都拉斯玫瑰木音乐会演奏马林巴", 46800, "荷兰手工精选洪都拉斯玫瑰木音板配 Voyager 升降金属琴架，音色圆润深邃满足交响独奏与音乐学院。", "marimba_xylophone_concert", [("4.3 八度玫瑰木独奏版 · 含原厂槌", 0, 2)]),
    (84616, "cc_pro_audio", "音频与效果器", "Allen & Heath", "Allen & Heath CQ-18T 16通道智能触控数字演出调音台", 8999, "内置 96kHz FPGA 引擎、自动反馈抑制与 16 轨 SD/USB 多轨直录，乐队排练与小型演出效率倍增。", "mixing_console_analog", [("CQ-18T 16 通道触控数字调音台", 0, 12)]),
    (84617, "cc_pro_audio", "音频与效果器", "Genelec", "Genelec 7050CPM 8英寸 SAM 录音棚专业有源低音监听音箱", 10800, "专利 LSE 层流螺旋低音倒相腔体下潜至 24Hz，完美衔接 8020/8030 近场监听构筑精准全频声场。", "studio_subwoofer_monitor", [("经典深空灰 8 寸母带低音炮", 0, 9)]),
    (84618, "cc_pro_audio", "音频与效果器", "Boss", "Boss RC-600 旗舰六轨 32位浮点立体声舞台循环乐句工作站", 4699, "六路独立立体声循环轨道配九枚可自定义金属踩钉与板载 49 种输入效果，一人乐队巡演终极核心。", "guitar_looper_station", [("RC-600 六轨旗舰循环工作站", 0, 16)]),
    (84619, "cc_gear_supply", "琴弦与配件", "Wittner", "Wittner Taktell 811M 德国手工胡桃木实木机械金字塔节拍器", 1180, "德国百年名厂全黄铜精密机械机芯无需电池，清脆沉稳的木质打拍与整小节响铃，钢琴小提琴典藏标配。", "metronome_mechanical_wood", [("哑光胡桃木带响铃 811M", 0, 32), ("亮光红木带响铃 813M", 60, 24)]),
    (84620, "cc_gear_supply", "琴弦与配件", "BAM", "BAM Newtech 1002XL 法国产超轻碳纤维 4/4 大提琴航空硬箱", 13800, "仅重 3.4 公斤的高强度 ABS 与碳纤维复合外壳配悬浮防震内衬，乐团巡演托运级安全守护。", "cello_carbon_case", [("编织碳黑 4/4 · 含双肩背带", 0, 6), ("拉丝钛银 4/4 · 含双肩背带", 300, 5)]),
    (84621, "cc_guitar_atelier", "吉他与贝斯", "Kala", "Kala U-BASS Exotic Mahogany 桃花芯木便携电箱贝斯尤克里里", 3499, "仅 20 英寸有效弦长却能发出惊人浑厚如立式低音提琴般的低音共鸣，内置 Shadow 拾音器与调音表。", "bass_ukulele_acoustic", [("有品标准版 · 含原厂加厚琴包", 0, 17), ("无品 Fretless 复古版 · 含包", 100, 12)]),

    # === 专业调音台 / 监听低音炮 / 循环乐句单块 (+18 -> cc_pro_audio) ===
    (84622, "cc_pro_audio", "音频与效果器", "Yamaha", "Yamaha MG12XU 12通道内置 SPX 效果器与 USB 录音声卡调音台", 2899, "搭载 D-PRE 录音棚级倒置达林顿话放与一键压缩旋钮，Livehouse 弹唱、排练与直播混音常青树。", "mixing_console_analog", [("12 通道带效果器 USB 版", 0, 24)]),
    (84623, "cc_pro_audio", "音频与效果器", "Behringer", "Behringer X32 Producer 40通道 16路电动推子专业数字调音台", 14800, "16 路 MIDAS 设计话放配 17 支 100mm 电动推子与 32×32 USB 音频接口，剧场与乐队演出性价比之王。", "mixing_console_analog", [("X32 Producer 机架式数字台", 0, 7)]),
    (84624, "cc_pro_audio", "音频与效果器", "Solid State Logic", "SSL BiG SiX 12通道模拟调音台与 G-Series 总线压缩录音声卡", 21800, "集四路 SuperAnalogue 话放、标志性总压与 16×16 USB 转换器于一体，桌面混合缩混终极中心。", "mixing_console_analog", [("BiG SiX 旗舰模拟调音台", 0, 5)]),
    (84625, "cc_pro_audio", "音频与效果器", "Soundcraft", "Soundcraft Signature 12 MTK 12通道英式 Ghost 话放多轨调音台", 3980, "标志性温暖英式三段扫频均衡与 Lexicon 混响，支持 14 进 12 出 USB 独立分轨录制进 DAW。", "mixing_console_analog", [("12 MTK 多轨录音模拟调音台", 0, 14)]),
    (84626, "cc_pro_audio", "音频与效果器", "Yamaha", "Yamaha HS8S 8英寸 150W 录音棚低频扩展有源监听低音炮", 3899, "专为 HS5/HS7/HS8 经典白盆监听设计，精准延伸 22Hz–150Hz 超低频并配高通/低通可调分频器。", "studio_subwoofer_monitor", [("HS8S 经典黑 8 寸监听低音炮", 0, 18)]),
    (84627, "cc_pro_audio", "音频与效果器", "KRK", "KRK S10.4 10英寸芳纶振膜 160W 监听室参考级有源低音炮", 3499, "四档可调分频点与踩钉直通开关，电音、Hip-Hop 与影视配乐混音精准把控 Sub-Bass 能量。", "studio_subwoofer_monitor", [("S10.4 四代 10 寸参考低音炮", 0, 19)]),
    (84628, "cc_pro_audio", "音频与效果器", "Neumann", "Neumann KH 750 DSP 10英寸带 MA 1 房间声学校准母带低音炮", 13800, "内置 2.0/0.1 低音管理 DSP，可直接为模拟 KH 120/KH 310 监听系统赋予全自动房间声学校准。", "studio_subwoofer_monitor", [("KH 750 DSP 深空灰母带低音炮", 0, 6)]),
    (84629, "cc_pro_audio", "音频与效果器", "Boss", "Boss RC-500 双轨 32位浮点带节奏鼓机立体声循环乐句单块", 2599, "双独立音轨配 57 种立体声内置鼓组与三色背光状态屏，弹唱与指弹独奏演出进阶利器。", "guitar_looper_station", [("RC-500 双轨立体声循环单块", 0, 26)]),
    (84630, "cc_pro_audio", "音频与效果器", "Boss", "Boss RC-5 紧凑型单块 32位浮点 13小时超长立体声 Looper", 1499, "经典单块尺寸容纳 99 组存储记忆与 57 组逼真鼓点伴奏，卧室练习即兴 Solo 的必备搭档。", "guitar_looper_station", [("RC-5 红色单块循环乐句器", 0, 38)]),
    (84631, "cc_pro_audio", "音频与效果器", "TC Electronic", "TC Electronic Ditto+ 60分钟动态扩展彩屏迷你吉他循环单块", 999, "迷你机身支持 99 组记忆位与超长叠录扩展模式，纯模拟干声直通零音色染色。", "guitar_looper_station", [("Ditto+ 彩屏迷你循环单块", 0, 41)]),
    (84632, "cc_pro_audio", "音频与效果器", "Electro-Harmonix", "EHX 720 Stereo Looper 12分钟立体声双踩钉半速倒放单块", 1299, "配备独立停止踩钉与一键半速/倒放实验音效，后摇与氛围音乐创作的性价比神器。", "guitar_looper_station", [("720 立体声双踩钉 Looper", 0, 22)]),
    (84633, "cc_pro_audio", "音频与效果器", "Focusrite", "Focusrite Vocaster Two Studio 播客与人声双通道全套声卡礼盒", 2299, "内置自动增益校准与播客一键润色预设，附带动圈话筒、监听耳机与线材，开箱即录。", "audio_interface", [("Vocaster Two 播客全套礼盒", 0, 21)]),
    (84634, "cc_pro_audio", "音频与效果器", "MOTU", "MOTU UltraLite-mk5 18进22出 ESS Sabre32 旗舰半机架声卡", 5699, "125dB 超高动态输出配内置 DSP 混音与低延迟 Loopback，硬件合成器玩家多轨连接神卡。", "audio_interface", [("UltraLite-mk5 半机架专业版", 0, 13)]),
    (84635, "cc_pro_audio", "音频与效果器", "Eventide", "Eventide H90 Harmonizer 双引擎旗舰吉他合成器空间效果器", 7299, "同时运行两组传奇 Eventide 移调、黑洞混响与微调变算法，发烧级效果器板皇冠明珠。", "multi_effects_board", [("H90 经典白双引擎旗舰版", 0, 9)]),
    (84636, "cc_pro_audio", "音频与效果器", "AKG", "AKG C414 XLII 经典九指向大振膜多用途录音棚电容话筒", 8699, "传奇临场感高频润色配九种可选指向与三档衰减低切，人声、原声吉他、钢琴与吊麦全能王。", "condenser_mic_studio", [("C414 XLII 铝箱全套含防震架", 0, 11)]),
    (84637, "cc_pro_audio", "音频与效果器", "Beyerdynamic", "Beyerdynamic DT 1990 Pro 旗舰特斯拉单元开放式母带监听耳机", 4199, "德国手工制造 250Ω 特斯拉磁驱单元配分析型与均衡型双耳罩，极高解析力直击混音细节。", "studio_headphones", [("DT 1990 Pro 德产旗舰硬盒版", 0, 15)]),
    (84638, "cc_pro_audio", "音频与效果器", "Rode", "RØDE NT5 Matched Pair 严格配对小振膜立体声原声乐器话筒", 3299, "原厂精密声学配对两支心形小振膜电容麦，专为指弹民谣吉他、古筝、弦乐四重奏立体声拾音。", "condenser_mic_studio", [("立体声配对一对 · 含手提硬盒", 0, 18)]),
    (84639, "cc_pro_audio", "音频与效果器", "Shure", "Shure PSM 300 P3TRA215CL 专业无线舞台入耳监听耳返系统", 7999, "24-bit 数字立体声无线传输配 SE215 隔音耳塞与 MixMode 个人比例调节，摆脱舞台监听音箱啸叫。", "wireless_iem_monitors", [("发射机 + 腰包接收 + SE215 全套", 0, 10)]),

    # === 音乐会打击乐 / 卡林巴 / 贝斯尤克里里 / 精品吉他 (+18) ===
    (84640, "cc_drum_percussion", "管弦与打击乐", "Yamaha", "Yamaha YM-4600A 4.3八度精制红木专业演奏音乐会马林巴", 56800, "日本雅马哈资深调音师手工挑选并微调每片玫瑰木音条泛音，音乐学院独奏与比赛指定用琴。", "marimba_xylophone_concert", [("4.3 八度日本原厂独奏版", 0, 2)]),
    (84641, "cc_drum_percussion", "管弦与打击乐", "Adams", "Adams XS2HV35 3.5八度玫瑰木交响乐团高音木琴（含琴架）", 19800, "清脆穿透力极强的 3.5 八度交响高音木琴配便携可折双柱琴架，管弦乐团与艺考必备。", "marimba_xylophone_concert", [("3.5 八度交响高音木琴套装", 0, 4)]),
    (84642, "cc_drum_percussion", "管弦与打击乐", "Yamaha", "Yamaha YV-2700G 金色铝板 3八度电动马达爵士颤音琴 Vibraphone", 39800, "金色阳极氧化铝合金音板配静音无级变速颤音马达与精密阻尼踏板，现代爵士独奏核心。", "marimba_xylophone_concert", [("3 八度金色铝板含马达踏板", 0, 2)]),
    (84643, "cc_drum_percussion", "管弦与打击乐", "Gecko", "Gecko 壁虎 K17MAP 虎纹枫木箱式 17音高共鸣拇指琴卡林巴", 269, "精选北美卷曲枫木全实木箱式共振设计，清亮甜美延音饱满，初学者与解压治愈高口碑首选。", "kalimba_thumb_piano", [("17 音虎纹枫木箱式 · 含收纳盒", 0, 68)]),
    (84644, "cc_drum_percussion", "管弦与打击乐", "Meinl", "Meinl Sonic Energy 17音实木核桃木电箱拾音专业卡林巴", 689, "内置被动压电拾音器配 6.35mm 接口，可直接进声卡录制或连接效果器玩出迷幻环境声场。", "kalimba_thumb_piano", [("17 音核桃木电箱版 · 含硬盒", 0, 31)]),
    (84645, "cc_drum_percussion", "管弦与打击乐", "Tama", "Tama Starclassic Walnut/Birch 4鼓组核桃桦木混合爵士鼓", 16800, "胡桃木温润低频与桦木清晰起音的黄金混合鼓腔，配 Star-Cast 悬浮吊挂系统。", "acoustic_drum_kit", [("熔岩渐变四鼓Shell Pack", 0, 5)]),
    (84646, "cc_drum_percussion", "管弦与打击乐", "Ludwig", "Ludwig Supraphonic LM402 14×6.5英寸传奇无缝铝腔军鼓", 5999, "摇滚史上被录制次数最多的传奇军鼓，John Bonham 标志性爆裂而富有弹性泛音的军鼓声。", "snare_drum_brass", [("14×6.5 寸镀铬无缝铝腔", 0, 9)]),
    (84647, "cc_guitar_atelier", "吉他与贝斯", "Kala", "Kala Journeyman U-BASS 复古 F孔云杉桃花芯电箱贝斯尤克里里", 2699, "优雅双 F 孔外观配桃花芯背侧与原厂聚氨酯贝斯粗弦，轻巧便携随时撑起不插电低音声部。", "bass_ukulele_acoustic", [("复古 F 孔桃花芯 · 含厚包", 0, 20)]),
    (84648, "cc_guitar_atelier", "吉他与贝斯", "Gold Tone", "Gold Tone M-Bass 25英寸长弦长便携电箱旅行低音贝斯", 4899, "兼具原声贝斯的自然低音弹性与旅行吉他的紧凑尺寸，内置均衡与相位防啸叫开关。", "bass_ukulele_acoustic", [("25 寸实木面板 · 含原厂琴包", 0, 11)]),
    (84649, "cc_guitar_atelier", "吉他与贝斯", "Fender", "Fender Acoustasonic Player Telecaster 混合原声电吉他", 8999, "一键无缝切换原声全单民谣与经典 Telecaster 电吉他音色，专为创作唱作人与多风格现场打造。", "telecaster_butterscotch", [("奶油黄 Butterscotch · 含豪华包", 0, 10), ("暗影黑 Shadow Black · 含包", 0, 9)]),
    (84650, "cc_guitar_atelier", "吉他与贝斯", "Taylor", "Taylor GS Mini-e Koa Plus 虎纹夏威夷相思木便携电箱吉他", 8499, "绚丽虎纹相思木贴面配 ES2 专业拾音系统与 Aerocase 轻体防护箱，旅行与居家双冠王。", "acoustic_guitar", [("阴影日落相思木 · 含 Aerocase", 0, 13)]),
    (84651, "cc_guitar_atelier", "吉他与贝斯", "Martin", "Martin D-18 Standard 美产西提卡云杉桃花芯传奇民谣吉他", 21800, "清脆干脆、中频富有木质颗粒感的蓝草与民谣弹唱灵魂标杆，越弹开声越醇厚。", "acoustic_guitar", [("经典复古高光原木 · 含硬箱", 0, 7)]),
    (84652, "cc_guitar_atelier", "吉他与贝斯", "Sire", "Sire Marcus Miller V7 Alder 2nd Gen 四弦主动爵士电贝斯", 4699, "滚边指板配 Marcus Heritage-3 三段主动均衡与中频扫频，五千元内公认性价比神琴。", "jazz_bass", [("经典复古日落 · 枫木指板", 0, 17), ("古董白 · 乌木指板", 0, 14)]),
    (84653, "cc_guitar_atelier", "吉他与贝斯", "Yamaha", "Yamaha Revstar Professional RSP20 日本原产双线圈电吉他", 14800, "日本手工音腔减重配碳纤维加固琴颈与五档焦点开关，现代复古咖啡骑士工业美学。", "les_paul_goldtop", [("日落铜 Sunset Burst · 含硬箱", 0, 7), ("月光蓝 Moonlight Blue · 含硬箱", 0, 6)]),
    (84654, "cc_guitar_atelier", "吉他与贝斯", "Gretsch", "Gretsch G5422TG Electromatic 经典双缺角空心爵士摇滚电吉他", 6999, "金色硬件配 Bigsby B60 复古颤音摇把与 FT-5E Filter'Tron 拾音器，清脆迷人的复古摇滚声。", "hollowbody_jazz_guitar", [("雪山白配金件", 0, 11), ("胡桃木复古棕配金件", 0, 9)]),

    # === 高端碳纤维琴箱 / 德国机械节拍器 / 键盘合成器 / 配件 (+19) ===
    (84655, "cc_gear_supply", "琴弦与配件", "GEWA", "GEWA Air 3.9 德国原产热塑防撞 4/4 大提琴超轻航空硬箱", 11800, "德国制造超高抗压与极低导热系数隔温层，有效抵御托运温湿度骤变对实木大提琴的伤害。", "cello_carbon_case", [("丝缎白 4/4 德产硬箱", 0, 5), ("深炭黑 4/4 德产硬箱", 0, 6)]),
    (84656, "cc_gear_supply", "琴弦与配件", "BAM", "BAM Hightech Contoured 2002XL 法国原产超轻 4/4 小提琴硬箱", 6499, "仅重 1.6 公斤配三层 Airex 航空发泡核心与双密码锁，小提琴演奏家随身登机标配。", "cello_carbon_case", [("碳纤黑 4/4 小提琴硬箱", 0, 11), ("拉丝铝银 4/4 小提琴硬箱", 0, 9)]),
    (84657, "cc_gear_supply", "琴弦与配件", "SKB", "SKB 1SKB-66PRO 美产军工级 TSA 海关锁电吉他模塑航空硬箱", 2199, "适配 Strat/Tele 琴型，军工级防撞锁扣与完美贴合毛绒内衬，长途航班托运无忧。", "guitar_hardcase_stand", [("曜石黑 ST/TL 航空硬箱", 0, 19)]),
    (84658, "cc_gear_supply", "琴弦与配件", "Wittner", "Wittner Taktell Super-Mini 880 德国口袋便携机械节拍器", 699, "可轻松放进乐器盒或琴包前袋的超紧凑德国机械节拍器，精准打拍免换电池。", "metronome_mechanical_wood", [("复古红木纹便携机械款", 0, 37), ("经典象牙白便携机械款", 0, 33)]),
    (84659, "cc_gear_supply", "琴弦与配件", "Seiko", "Seiko SQ200 精工专业多声部节拍与基准音电子节拍器", 499, "三通道独立音量滑块可分别调整四分/八分/三连音，管弦乐团与钢琴考级高精度训练器。", "metronome_mechanical_wood", [("专业黑 SQ200 多声部款", 0, 44)]),
    (84660, "cc_gear_supply", "琴弦与配件", "KORG", "KORG TM-70T 管弦乐器专用高精度校音节拍二合一（含拾音夹）", 269, "新增移调显示模式（F/Bb/Eb 铜管木管直读）配原厂 CM-400 接触式拾音夹，嘈杂排练室稳准校音。", "metronome_mechanical_wood", [("经典黑 + 原厂拾音夹套装", 0, 62), ("珍珠白 + 原厂拾音夹套装", 0, 51)]),
    (84661, "cc_gear_supply", "琴弦与配件", "Boveda", "Boveda 49% RH 吉他/提琴双向自动恒湿控湿包全套（含防漏袋）", 239, "纯天然饱和盐溶液双向吸湿放湿，自动将琴箱湿度稳控在 45%–50% 黄金区间防止面板开裂。", "instrument_accessories", [("49% 恒湿起始全套（含 4 包+布袋）", 0, 84)]),
    (84662, "cc_gear_supply", "琴弦与配件", "Thomastik", "Thomastik-Infeld Dominant Pro DP100 奥地利 4/4 小提琴演奏套弦", 789, "维也纳百年制弦厂全新升级合成尼龙芯，集温暖歌唱性与强大乐团投射力于一身。", "instrument_accessories", [("4/4 中等张力套弦（含 E/A/D/G）", 0, 48)]),
    (84663, "cc_gear_supply", "琴弦与配件", "Pirastro", "Pirastro Evah Pirazzi Gold 德国金绿美人 4/4 小提琴套弦", 989, "镀金 G 弦带来辉煌饱满的低音共鸣与极速起音响应，音乐学院独奏与艺考人气顶配。", "instrument_accessories", [("4/4 金 G 弦标准套装", 0, 39)]),
    (84664, "cc_gear_supply", "琴弦与配件", "Vandoren", "Vandoren Traditional 法国弯德林蓝盒降B调单簧管哨片（10片装）", 249, "法国南部瓦尔地区精选自然风干芦苇制作，音色纯粹弹性稳定，全球管乐手常备消耗品。", "instrument_accessories", [("2.5 号 10 片原厂防潮装", 0, 92), ("3.0 号 10 片原厂防潮装", 0, 86)]),
    (84665, "cc_synth_studio", "键盘与合成器", "Nord", "Nord Piano 5 88键双独立钢琴与双采样合成舞台电钢琴", 25800, "配备双层独立钢琴引擎与三重传感器重锤键盘，无缝切音与标志性红色全金属瑞典工艺。", "stage_piano_red", [("88 键三传感器重锤旗舰版", 0, 6)]),
    (84666, "cc_synth_studio", "键盘与合成器", "Roland", "Roland FP-90X 88键 PHA-50 木塑混合键旗舰便携数码钢琴", 13800, "PureAcoustic 物理建模发声引擎配四扬声器立体声场，兼具三角琴触感与便携舞台输出。", "digital_piano", [("经典黑 88 键旗舰主机", 0, 11), ("珍珠白 88 键旗舰主机", 0, 9)]),
    (84667, "cc_synth_studio", "键盘与合成器", "Moog", "Moog Muse 八复音双模拟音色库旗舰模拟键盘合成器", 26800, "源自 Moog 模块化血统的双 VCO、立体声扩散延时与直观调制矩阵，当代模拟复音新经典。", "moog_monosynth", [("61 键胡桃木饰边八复音旗舰", 0, 4)]),
    (84668, "cc_synth_studio", "键盘与合成器", "Elektron", "Elektron Digitakt II 16轨立体声硬件采样音序器与鼓机", 7999, "16 条立体声采样轨道、400MB 内存与 128 步标志性参数锁定音序器，电子音乐现场核心。", "midi_controller", [("Digitakt II 二代黑色金属版", 0, 12)]),
    (84669, "cc_synth_studio", "键盘与合成器", "Teenage Engineering", "Teenage Engineering OP-1 Field 极简 CNC 铝合金便携全能合成器", 14900, "超薄 CNC 铝机身内置 32-bit 立体声磁带四轨机、FM 广播采样与 24 小时续航，设计博物馆级杰作。", "analog_synth", [("银灰 CNC 旗舰 Field 版", 0, 6)]),
    (84670, "cc_synth_studio", "键盘与合成器", "Native Instruments", "NI Kontrol S61 MK3 61键 Fatar 复音触后高分彩屏 MIDI 主键盘", 5999, "全铝 CNC 旋钮配 1280×480 高清玻璃屏与直接集成 Kontakt 管弦音色库，编曲师桌面核心。", "midi_controller", [("61 键 Fatar 复音触后 MK3", 0, 15)]),
    (84671, "cc_orchestra_care", "管弦与打击乐", "Yamaha", "Yamaha YAS-62III 日本原厂一体颈管专业演奏级中音萨克斯", 21800, "传奇 62 系列配手工雕花喇叭口与 62 型专业脖管，爵士、流行与古典乐手跨界常青旗舰。", "alto_saxophone_brass", [("金漆手工雕花 · 含原厂双肩盒", 0, 7)]),
    (84672, "cc_orchestra_care", "管弦与打击乐", "Miyazawa", "Miyazawa PB-202RE 日本宫泽纯银吹头 Brögger 系统专业长笛", 23800, "专利无销 Brögger 联动机械机构带来极其轻盈敏捷的按键触感，音色甜润纯净。", "flute_silver_concert", [("纯银吹头开孔 E 键套装", 0, 5)]),
    (84673, "cc_orchestra_care", "管弦与打击乐", "敦煌牌", "敦煌牌 696D 双鹤朝阳 黑酸枝专业独奏演奏级 21弦古筝", 9800, "精选名贵印尼黑酸枝配一级兰考泡桐面板，音色清越明亮且低音穿透力饱满，独奏比赛标配。", "guzheng_traditional", [("黑酸枝演奏级 21 弦 · 含筝架琴包", 0, 8)]),
]

REVIEW_TEMPLATES_V6 = [
    (5, "旗舰标准版", "作为职业乐手实测一周：做工严丝合缝，音准与动态响应都达到了演出与进棚标准，顺丰防震包装无可挑剔。"),
    (5, "套装推荐", "通过 CC Shop AI 信号链配单一键凑齐的整套设备，完全没有阻抗或接口不兼容的问题，开箱直出好声音。"),
    (5, "线下试音同款", "之前预约了上海体验馆试音后在线下单，第二天就送达且附带湿度提示卡，细节做得很像顶级专业琴行。"),
    (4, "专业进阶版", "音色质感很高级，配件清单齐全；如果是第一次接触类似硬件建议先翻一下说明书里的快捷路由设置。"),
    (5, "录音棚标配", "底噪控制极其干净，和棚里的旧硬件搭配相得益彰，官网序列号查验正品，后续还会回购耗材与线材。"),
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
            sku_id = 188900
            inserted_prods = 0
            for (pid, owner, cat_name, brand, name, price, sub_title, stem, skus) in NEW_V6_PRODUCTS:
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
                            15 + (pid % 31), Decimal(price), sub_title, sub_title,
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
                                Decimal(price + delta), stk, 6 + (pid % 11),
                                json.dumps([{"key": "规格", "value": label}], ensure_ascii=False),
                            ),
                        )
                        sku_id += 1
                else:
                    sku_id += len(skus)
            conn.commit()
            print(f"MySQL v6 upserted {len(NEW_V6_PRODUCTS)} products (newly inserted: {inserted_prods})")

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

    v6_stems = {row[0]: row[7] for row in NEW_V6_PRODUCTS}
    v6_skus = {row[0]: row[8][0][0] for row in NEW_V6_PRODUCTS}

    with pg_db() as c:
        imgs_written = 0
        for (pid, pname, pbrand, pcat, psub, pprice, sid) in all_products:
            if pid not in v6_stems:
                continue
            store_uuid = UUID(sid)
            stem = v6_stems[pid]
            main_r, d1_r, d2_r = encode_img_variants(stem)
            want_gallery = pid <= 84643  # +30 more flagship 3-photo galleries -> 162 total!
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
        print(f"Postgres product_image v6 synced: {imgs_written} rows")

        reviewers = ["demo1", "demo2", "demo3", "demo4", "demo5", "demo6"]
        rev_added = 0
        now = datetime.now(timezone.utc)
        for idx, (pid, _owner, _cat, brand, pname, _price, _sub, _stem, _skus) in enumerate(NEW_V6_PRODUCTS):
            count_for_item = 2 if idx < 30 else 1
            for j in range(count_for_item):
                buyer = reviewers[(idx + j * 2) % len(reviewers)]
                if not c.execute("SELECT 1 FROM product_review WHERE product_id=%s AND owner=%s", (pid, buyer)).fetchone():
                    rating, _vl, tpl = REVIEW_TEMPLATES_V6[(idx + j) % len(REVIEW_TEMPLATES_V6)]
                    comment = f"入手 {brand} {pname[:18]}：{tpl}"
                    ts = now - timedelta(days=((idx * 3 + j * 4) % 50) + 1, hours=(idx * 5) % 24)
                    c.execute(
                        """INSERT INTO product_review (product_id, owner, rating, variant_label, comment, verified_purchase, created)
                           VALUES (%s,%s,%s,%s,%s,true,%s)""",
                        (pid, buyer, rating, v6_skus[pid][:48], comment, ts),
                    )
                    rev_added += 1
        total_revs = c.execute("SELECT COUNT(*) AS n FROM product_review").fetchone()["n"]
        print(f"Postgres reviews v6 inserted: {rev_added}, TOTAL reviews: {total_revs}")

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
