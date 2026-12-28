#!/usr/bin/env python3
"""Idempotent Catalog Expansion v4 (Chinese Traditional + Brass + Folk + Live PA):
- Expands CC Shop from 264 -> 330 authentic instruments & pro audio products (IDs 84476..84541)
- Utilizes 10 new iconic studio photos (52 total studio WebPs): Guzheng, Pipa, Erhu, French Horn,
  Trombone, Mandolin, Banjo, Celtic Harp, Active PA Speaker, UHF Wireless Mic System
- Expands verified musician reviews from 212 -> 312+
- Re-computes & indexes 512d BGE ONNX embeddings + Jieba tokens for ALL 330 products in pgvector!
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

# 66 MORE real musical instruments & pro audio products (84476..84541 -> 330 total!)
NEW_V4_PRODUCTS = [
    # === 10 NEW SILHOUETTE FLAGSHIPS (84476..84485) ===
    (84476, "cc_orchestra_care", "管弦与打击乐", "敦煌牌", "敦煌牌 694KK 蕉窗夜雨 21弦特氏古夷苏木演奏古筝", 5880, "上海民族乐器一厂兰考一级泡桐面板配特氏古夷苏木边框，高音清亮通透、低音浑厚有余韵。", "guzheng_traditional", [("原木雕花 21 弦 · 含实木筝架与琴包", 0, 14), ("演奏全套 · 含校音器与玳瑁义甲", 260, 10)]),
    (84477, "cc_orchestra_care", "管弦与打击乐", "敦煌牌", "敦煌牌 595D 专业红木演奏级相品琵琶", 6480, "精选非洲大叶紫檀/红木背板配河南兰考自然风干桐木面板，轮指颗粒饱满清晰、声场穿透力强。", "pipa_chinese_lute", [("老红木演奏版 · 含硬盒与专业指甲", 0, 11), ("酸枝木精品版 · 含硬盒与调音表", 1200, 7)]),
    (84478, "cc_orchestra_care", "管弦与打击乐", "虎丘牌", "苏州虎丘牌 大师手制老红木六角专业演奏二胡", 4680, "苏州民族乐器一厂资深制琴师纯手工蒙制金花蟒皮配老红木琴筒，音色圆润甘甜、上下把位通透。", "erhu_rosewood", [("老红木专业演奏版 · 含乌木弓与硬盒", 0, 13), ("印度小叶紫檀独奏版 · 含硬盒", 3200, 5)]),
    (84479, "cc_orchestra_care", "管弦与打击乐", "Yamaha", "Yamaha YHR-671D 专业级 F/Bb 双排圆号（可拆喇叭口）", 39800, "全新声学管径配高响应转阀系统，音色温暖辉煌且高音区定位极稳，交响乐团主力配置。", "french_horn_brass", [("黄铜金漆可拆口 · 含原厂硬箱", 0, 5), ("白铜金漆版 · 含原厂硬箱", 1800, 4)]),
    (84480, "cc_orchestra_care", "管弦与打击乐", "Bach", "Vincent Bach 42BO Stradivarius 专业 F键开放式次中音长号", 28900, "经典 8.5 英寸一体式手工锤制黄铜喇叭口配开放式转阀，音色宏大宽广且阻力极低。", "trombone_tenor_brass", [("黄铜喇叭口 · 含原厂硬箱 6.5AL 嘴", 0, 6), ("玫瑰铜喇叭口 · 含原厂硬箱", 1400, 4)]),
    (84481, "cc_guitar_atelier", "吉他与贝斯", "Eastman", "Eastman MD515/V 复古手雕全单 F型涡卷曼陀林", 9800, "纯手工雕刻西提卡云杉面板与虎纹枫木背侧配复古擦色油漆，蓝草与民谣伴奏清脆穿透。", "mandolin_sunburst", [("复古日落仿古漆 · 含硬盒", 0, 9)]),
    (84482, "cc_guitar_atelier", "吉他与贝斯", "Deering", "Deering Goodtime Two 美产硬枫木共鸣背板 5弦班卓琴", 6999, "美国加州手工制造三层小提琴级北美硬枫木圈配共鸣背板，清脆明亮的纯正乡村蓝草律动。", "banjo_5string", [("原木硬枫木共鸣版 · 含琴包", 0, 10), ("开口式原木民谣版", -800, 12)]),
    (84483, "cc_orchestra_care", "管弦与打击乐", "Salvi", "Salvi Gaia 38弦意大利手工樱桃木半音键竖琴", 34800, "意大利百年竖琴名厂精选实木音箱配精密半音变音键，音色温暖如泉水清澈，附原厂防尘罩。", "harp_concert_lever", [("暖红樱桃木 38 弦 · 含调音扳手", 0, 4), ("原木枫木 38 弦 · 含调音扳手", 0, 3)]),
    (84484, "cc_pro_audio", "音频与效果器", "QSC", "QSC K12.2 2000W 12英寸专业舞台有源 PA 扩声音箱", 7680, "2000W D类功放配内置 DSP 场景预设与 DMT 均匀覆盖波导，乐队演出与 Livehouse 标杆主扩。", "pa_active_speaker", [("单只装 12 英寸有源主扩", 0, 18), ("一对装 + 铝合金三脚音箱架", 8100, 8)]),
    (84485, "cc_pro_audio", "音频与效果器", "Shure", "Shure SLXD24D/SM58 双通道 UHF 数字无线手持话筒套装", 10800, "24-bit 数字清晰音质配双传奇 SM58 动圈音头与 120dB 超宽动态，舞台演出零断频干扰。", "wireless_mic_system", [("一拖二双 SM58 手持套装", 0, 14), ("一拖二双 Beta 58A 超心形套装", 900, 10)]),

    # === 民族乐器 & 交响管弦 EXPANSION (+22 -> cc_orchestra_care) ===
    (84486, "cc_orchestra_care", "管弦与打击乐", "敦煌牌", "敦煌牌 698JM 繁花如梦 收藏级黑檀木 21弦古筝", 13800, "精选名贵黑檀木边框配特级兰考泡桐挖筝级音板，音色松透典雅、余韵悠长，配实木大架。", "guzheng_traditional", [("黑檀木收藏演奏版 · 含琴架琴包", 0, 7)]),
    (84487, "cc_orchestra_care", "管弦与打击乐", "朱雀牌", "西安朱雀牌 520A 传统手工挖筝级老梧桐 21弦古筝", 8900, "西安音乐学院监制经典整木挖制声腔，低音深沉宏大如古钟，适合音乐学院艺考与独奏。", "guzheng_traditional", [("花梨木挖筝版 · 含琴架配件", 0, 9)]),
    (84488, "cc_orchestra_care", "管弦与打击乐", "龙凤牌", "扬州龙凤牌 双弧音板楠木 21弦进阶考级古筝", 3980, "扬州传统工艺配双弧音板结构，手感灵敏适中、音准稳固，考级进阶与成人习筝高口碑之选。", "guzheng_traditional", [("金丝楠木考级版 · 含实木架", 0, 19)]),
    (84489, "cc_orchestra_care", "管弦与打击乐", "敦煌牌", "敦煌牌 591D 花梨木进阶考级相品琵琶", 3280, "精选非洲花梨木背板配老桐木面板与牛骨山口，音色明亮清晰，初学者一步到位进阶款。", "pipa_chinese_lute", [("花梨木考级版 · 含加厚双肩包", 0, 18)]),
    (84490, "cc_orchestra_care", "管弦与打击乐", "虎丘牌", "苏州虎丘牌 紫檀素面专业演奏级六角琵琶", 11200, "苏州老匠人精制印度紫檀背板，共鸣深厚通透、高把位毫无干涩杂音，附定制航空硬盒。", "pipa_chinese_lute", [("小叶紫檀素面演奏版 · 含硬盒", 0, 5)]),
    (84491, "cc_orchestra_care", "管弦与打击乐", "敦煌牌", "敦煌牌 07A 非洲紫檀木专业考级演奏二胡", 3580, "精选高密度紫檀配均匀野生大鳞蟒皮，内外弦音量均衡，适合考级十级与民族乐团合奏。", "erhu_rosewood", [("紫檀专业版 · 含双弓与保湿盒", 0, 16)]),
    (84492, "cc_orchestra_care", "管弦与打击乐", "万其兴", "无锡古月琴坊 精品老红木大师手工演奏二胡", 7800, "江南名家监制传统扁八角琴筒，音色醇厚沧桑富于歌唱性，随琴附带收藏证书与轻体硬箱。", "erhu_rosewood", [("老红木大师版 · 含收藏证书硬箱", 0, 8)]),
    (84493, "cc_orchestra_care", "管弦与打击乐", "Hans Hoyer", "Hans Hoyer 801MAL 德国原产专业 F/Bb 双排圆号", 36800, "德国马尔克诺伊基兴原厂制造经典 3B 球铰转阀，气息通畅顺滑、德式温暖厚重铜管音色。", "french_horn_brass", [("黄铜亮漆版 · 含双肩硬箱", 0, 4)]),
    (84494, "cc_orchestra_care", "管弦与打击乐", "Yamaha", "Yamaha YHR-567 进阶管乐团 F/Bb 双排圆号", 24900, "承袭定制系列声学设计配易吹奏主调音管，学生乐团进阶与专业考级公认稳健之选。", "french_horn_brass", [("一体喇叭口 · 含原厂硬盒", 0, 8)]),
    (84495, "cc_orchestra_care", "管弦与打击乐", "Yamaha", "Yamaha YSL-882O Xeno 交响级 F键次中音长号", 26800, "大管径 13.89mm 配 Xeno 开放式 F 转阀，强奏爆发力充沛而弱奏极其细腻柔美。", "trombone_tenor_brass", [("黄铜喇叭口 · 含原厂硬箱", 0, 6)]),
    (84496, "cc_orchestra_care", "管弦与打击乐", "Yamaha", "Yamaha YSL-354 经典入门爵士与管乐团降B调长号", 6999, "轻量化白铜外拉管顺滑零卡顿，音准准确易于发声，欧美与中国管乐团入门教材指定款。", "trombone_tenor_brass", [("降B调标准版 · 含硬盒 48 号嘴", 0, 17)]),
    (84497, "cc_orchestra_care", "管弦与打击乐", "Lyon & Healy", "Lyon & Healy Ogden 34弦北美核桃木半音键竖琴", 29800, "芝加哥传奇竖琴名厂采用经典音乐会级弦距与张力，为进阶踏板竖琴打下扎实指法基础。", "harp_concert_lever", [("北美核桃木 34 弦 · 含脚垫与扳手", 0, 4)]),
    (84498, "cc_orchestra_care", "管弦与打击乐", "Dusty Strings", "Dusty Strings Ravenna 26弦便携旅行凯尔特竖琴", 12800, "轻量化白蜡木与桦木音箱配全套 Loveland 半音键，仅重 6.5 公斤可轻松背负外出弹奏。", "harp_concert_lever", [("原木白蜡 26 弦 · 含原厂软包", 0, 8)]),
    (84499, "cc_orchestra_care", "管弦与打击乐", "Yamaha", "Yamaha YCR-4330GII 进阶玫瑰铜喇叭口降B调短号", 7999, "比小号更为柔和甜美的英式铜管音色，非常适合管乐合奏、独奏与青少年铜管启蒙。", "trumpet_brass_gold", [("金漆玫瑰铜 · 含原厂硬箱", 0, 11)]),
    (84500, "cc_orchestra_care", "管弦与打击乐", "Buffet Crampon", "Buffet Crampon E13 法国原产黑檀木进阶单簧管", 14900, "法国原厂黑檀木配镀银按键，被誉为音乐学院学生过渡至 R13 前的黄金进阶型号。", "clarinet_ebony_silver", [("17 键镀银版 · 含双肩硬盒", 0, 10)]),

    # === 民谣/蓝草/电吉他/贝斯 EXPANSION (+14 -> cc_guitar_atelier) ===
    (84501, "cc_guitar_atelier", "吉他与贝斯", "Eastman", "Eastman MD305 手工实木 A型泪滴全单曼陀林", 4699, "手工实木云杉面板与枫木背侧配哑光复古日落漆，高性价比体验纯正原声全单曼陀林。", "mandolin_sunburst", [("复古日落哑光 · 含原厂厚包", 0, 15)]),
    (84502, "cc_guitar_atelier", "吉他与贝斯", "Gibson", "Gibson F-5G 美产手工精选云杉枫木 F型演奏曼陀林", 32800, "田纳西纳什维尔定制工坊手工雕刻，传奇 F-5 声学结构带来爆发力惊人的蓝草主音切音。", "mandolin_sunburst", [("经典烟草日落 · 含原装硬箱", 0, 3)]),
    (84503, "cc_guitar_atelier", "吉他与贝斯", "Gold Tone", "Gold Tone CC-100R 5弦可拆共鸣背板蓝草班卓琴", 4299, "经典黄铜音环配可拆式红木共鸣背板，可自由切换清脆蓝草音色与温润老式民谣开口音色。", "banjo_5string", [("复古原木 5 弦 · 含琴包", 0, 13)]),
    (84504, "cc_guitar_atelier", "吉他与贝斯", "Fender", "Fender Paramount PM-180E 云杉实木电箱曼陀林", 3599, "Fishman 压电拾音系统即插即演，复古雪花品记与胡桃木指板颜值音色俱佳。", "mandolin_sunburst", [("复古日落电箱版 · 含厚包", 0, 14)]),
    (84505, "cc_guitar_atelier", "吉他与贝斯", "Taylor", "Taylor 814ce Builder's Edition 玫瑰木旗舰全单民谣吉他", 35800, "阿迪朗达克云杉面板配倒角扶手与静音缎面漆，V-Class 音梁演绎顶级指弹动态。", "acoustic_guitar", [("复古日落静音漆 · 含豪华硬箱", 0, 4)]),
    (84506, "cc_guitar_atelier", "吉他与贝斯", "Martin", "Martin OM-28 复古人字纹玫瑰木指弹全单民谣吉他", 26800, "经典 000/OM 舒适琴体配长有效弦长，高中低频颗粒分离度极佳，欧美指弹大师常备。", "acoustic_guitar", [("复古原木高光 · 含原厂硬箱", 0, 6)]),
    (84507, "cc_guitar_atelier", "吉他与贝斯", "Gibson", "Gibson Les Paul Standard '60s 冰茶渐变电吉他", 21800, "纤细 60s SlimTaper 琴颈配 Burstbucker 61 双线圈与 AA 虎纹枫木贴面，手感迅捷。", "les_paul_goldtop", [("冰茶渐变 Iced Tea · 含硬箱", 0, 8), ("波本渐变 Bourbon Burst · 含硬箱", 0, 6)]),
    (84508, "cc_guitar_atelier", "吉他与贝斯", "Fender", "Fender American Professional II Telecaster 电吉他", 13800, "V-Mod II 单线圈拾音器配提拉串联双线圈音色切换，兼顾经典清脆与肥厚主音。", "telecaster_butterscotch", [("奶油黄 · 枫木指板 · 含硬箱", 0, 11), ("迈阿密蓝 · 枫木指板 · 含硬箱", 0, 9)]),
    (84509, "cc_guitar_atelier", "吉他与贝斯", "Fender", "Fender American Professional II Jazz Bass V 五弦电贝斯", 14900, "五弦扩展低音 B 弦紧实清晰，滚边指板边缘配 V-Mod II 拾音器，流行与福音现场主力。", "jazz_bass", [("奥林匹克白 · 玫瑰木指板", 0, 8), ("暗夜黑 · 枫木指板", 0, 7)]),
    (84510, "cc_guitar_atelier", "吉他与贝斯", "Gibson", "Gibson ES-335 Figured 虎纹枫木半空心电吉他", 28900, "AAA 级虎纹枫木贴面配手工焊接电容电路与 Calibrated T-Type 双线圈，收藏与演出兼得。", "hollowbody_jazz_guitar", [("经典樱桃红 · 含原装硬箱", 0, 5)]),
    (84511, "cc_guitar_atelier", "吉他与贝斯", "Takamine", "Takamine EF381SC 日本原产 12弦缺角舞台电箱吉他", 14900, "日本原产云杉单板配招牌 CT4B II 舞台前级拾音器，众多巡演巨星御用 12 弦演出琴。", "acoustic_12string", [("亮光曜石黑 · 含原厂硬箱", 0, 7)]),
    (84512, "cc_guitar_atelier", "吉他与贝斯", "KoAloha", "KoAloha KCM-00 夏威夷全单相思木 23寸手工尤克里里", 9800, "专利单梁音梁结构造就惊人音量与甜脆清亮音色，招牌皇冠琴头辨识度极高。", "ukulele_koa", [("23 寸 Concert 全单 · 含硬盒", 0, 8)]),

    # === 舞台扩声 PA / 无线话筒 / 录音音频 EXPANSION (+16 -> cc_pro_audio) ===
    (84513, "cc_pro_audio", "音频与效果器", "Yamaha", "Yamaha DXR12 mkII 1100W 12英寸专业有源舞台主扩音箱", 6299, "搭载 NEXO 联合调校 FIR-X 分频技术与 134dB 超大声压，耐造可靠适合演出与排练室。", "pa_active_speaker", [("单只装 12 英寸有源音箱", 0, 20), ("一对装 + 专业音箱架", 6600, 10)]),
    (84514, "cc_pro_audio", "音频与效果器", "JBL", "JBL EON712 1300W 蓝牙 DSP 12英寸便携有源 PA 音箱", 4599, "内置 dbx 防啸叫抑制与手机 App 蓝牙调音，街头演出、小型路演与公司活动高性价比之选。", "pa_active_speaker", [("单只装 12 英寸蓝牙版", 0, 24)]),
    (84515, "cc_pro_audio", "音频与效果器", "Electro-Voice", "Electro-Voice ZLX-12P-G2 1000W 蓝牙有源舞台音箱", 4299, "内置 Dynacord 数字混音台与混响效果，可直接插吉他与话筒实现单人弹性路演。", "pa_active_speaker", [("单只装二代蓝牙版", 0, 22)]),
    (84516, "cc_pro_audio", "音频与效果器", "Sennheiser", "Sennheiser EW-DX EM 2 + SKM 双通道数字无线话筒系统", 15900, "1.9ms 超低延迟等距频谱分配技术配金属手持发射器，演唱会与高端剧场抗干扰标杆。", "wireless_mic_system", [("双通道数字接收机 + 双 835 手持", 0, 9)]),
    (84517, "cc_pro_audio", "音频与效果器", "Shure", "Shure BLX288/PG58 双通道演出排练无线手持话筒", 4999, "一键 QuickScan 自动寻找最干净频段，双 PG58 人声动圈头皮实耐用，乐队排练与主持首选。", "wireless_mic_system", [("一拖二双 PG58 手持套装", 0, 26), ("一拖二双 SM58 升级套装", 1200, 18)]),
    (84518, "cc_pro_audio", "音频与效果器", "Rode", "RØDE Wireless PRO 32位浮点内录双通道无线领夹系统", 2999, "32-bit 浮点板载内录永不爆音，自带时间码同步与充电收纳盒，乐器短视频拍摄与播客神器。", "wireless_mic_system", [("一拖二旗舰套装 · 含双领夹麦", 0, 34)]),
    (84519, "cc_pro_audio", "音频与效果器", "Universal Audio", "Universal Audio Apollo x4 Gen 2 旗舰桌面四话放声卡", 14800, "四枚 Unison 话放配四核 QUAD DSP 与新一代 24-bit/192kHz 转换器，支持房间声学校准。", "audio_interface", [("Gen 2 QUAD 桌面四话放版", 0, 10)]),
    (84520, "cc_pro_audio", "音频与效果器", "Focusrite", "Focusrite Clarett+ 4Pre 专业八进四出录音音频接口", 4899, "全模拟 Air 空气感电路复刻经典 ISA 110 话放，124dB 动态范围满足乐队多轨同期录音。", "audio_interface", [("4Pre USB-C 专业版", 0, 16)]),
    (84521, "cc_pro_audio", "音频与效果器", "Neumann", "Neumann U 67 Set 传奇电子管多指向录音棚话筒", 54800, "德国原厂复刻 1960 年代黄金配方 EF86 电子管与 K67 音头，顶级唱片人声与弦乐圣杯。", "condenser_mic_studio", [("全套含 NU 67 V 电源与手提箱", 0, 2)]),
    (84522, "cc_pro_audio", "音频与效果器", "Genelec", "Genelec 8341A SAM 同轴三分频母带监听音箱（单只）", 24800, "点声源同轴三分频配 GLM 声学自动校准系统，声像精准如放大镜，母带工程师终极利器。", "studio_monitors_pair", [("深空灰 · 单只装", 0, 6), ("极简白 · 单只装", 300, 5)]),
    (84523, "cc_pro_audio", "音频与效果器", "KRK", "KRK Rokit 5 G5 五英寸 DSP 经典黄盆监听音箱（一对）", 2899, "三模式发声预设（创作/混音/聚焦）配 Kevlar 芳纶黄盆，电子与嘻哈制作高人气桌面监听。", "studio_monitors_pair", [("经典黑箱黄盆 · 一对装", 0, 32)]),
    (84524, "cc_pro_audio", "音频与效果器", "Friedman", "Friedman BE-50 Deluxe 50W 精品手工电子管吉他箱头", 27900, "美国手工搭棚焊接配经典 Plexi 清音与标志性 BE/HBE 高增益通道，现代摇滚发烧级音色。", "guitar_amp_stack", [("50W 手工旗舰箱头", 0, 4)]),
    (84525, "cc_pro_audio", "音频与效果器", "Strymon", "Strymon Iridium + Cloudburst 桌面静音直录单块双联套装", 5299, "三款经典电子管箱模 IR 搭配空灵弦乐混响，无需大音箱直接戴耳机或进声卡录音棚级音色。", "pedalboard_boutique", [("双单块 + 隔离供电线套装", 0, 14)]),
    (84526, "cc_pro_audio", "音频与效果器", "Sennheiser", "Sennheiser HD 490 Pro Plus 开放式混音制作参考耳机", 3499, "附带制作型与混音型两套可水洗耳罩与 dearVR 虚拟混音室插件，长时间佩戴舒适度满分。", "studio_headphones", [("Plus 豪华版 · 含硬壳盒双线", 0, 19)]),

    # === 键盘/合成器/打击乐/配件 EXPANSION (+15 -> cc_synth_studio / cc_drum_percussion / cc_gear_supply) ===
    (84527, "cc_synth_studio", "键盘与合成器", "Yamaha", "Yamaha Montage M8x 88键旗舰复音触后合成工作站", 34900, "GEX 复音触后重锤键盘配 AN-X 模拟、FM-X 与 AWM2 三引擎，演唱会与影视配乐终极工作站。", "upright_piano_walnut", [("88 键复音触后旗舰主机", 0, 4)]),
    (84528, "cc_synth_studio", "键盘与合成器", "Roland", "Roland FANTOM-08 88键轻量化配重编曲合成工作站", 14800, "PHA-4 渐进配重键盘仅重 14.8kg，ZEN-Core 与 SuperNATURAL 引擎配彩色触控大屏。", "digital_piano", [("88 键轻量工作站", 0, 10)]),
    (84529, "cc_synth_studio", "键盘与合成器", "Roland", "Roland JUNO-X 61键复古经典复音合成器", 14200, "复刻传奇 JUNO-60 / 106 经典模拟合唱声效配自带双立体声扬声器与蓝牙音频。", "analog_synth", [("61 键复古经典版", 0, 9)]),
    (84530, "cc_synth_studio", "键盘与合成器", "Arturia", "Arturia PolyBrute 12 十二复音全触后旗舰模拟合成器", 31800, "FullTouch 专利三维触后键盘配双模拟滤波器与立体声矩阵，极富表现力的现代模拟旗舰。", "moog_monosynth", [("61 键胡桃木旗舰版", 0, 3)]),
    (84531, "cc_synth_studio", "键盘与合成器", "Pioneer DJ", "AlphaTheta Opus-Quad 复古胡桃木饰面四通道 DJ 一体机", 23800, "胡桃木斜边工业设计配四通道独立播放与 32-bit ESS 顶级解码，高端酒廊与派对中心。", "dj_controller_deck", [("四通道旗舰一体机", 0, 5)]),
    (84532, "cc_drum_percussion", "管弦与打击乐", "DW", "DW Collector's Series 14×6.5英寸手工黄铜卷边军鼓", 6899, "美国加州手工卷边 1mm 黄铜腔体配 MAG 磁吸响弦开关，清脆灵敏且动态宽广。", "snare_drum_brass", [("14×6.5 寸抛光黄铜", 0, 7)]),
    (84533, "cc_drum_percussion", "管弦与打击乐", "Meinl", "Meinl Headliner 便携双面旅行卡洪箱鼓（含背袋）", 980, "紧凑轻巧机身内置固定响弦，客厅沙发即兴与露营伴奏轻松携带。", "cajon_birch_box", [("美国白蜡木面 · 含背袋", 0, 34)]),
    (84534, "cc_drum_percussion", "管弦与打击乐", "Pearl", "Pearl Export EXX 5鼓经典入门爵士鼓完整套装（含镲片硬件）", 6299, "全球销量传奇鼓组配白杨与桃花芯混合鼓腔，包含全套支架、踩锤与 Sabian 练习镲。", "acoustic_drum_kit", [("暗夜黑 5 鼓含硬件镲片全套", 0, 14), ("烟熏镀铬 5 鼓全套", 0, 11)]),
    (84535, "cc_drum_percussion", "管弦与打击乐", "Roland", "Roland SPD-SX PRO 专业舞台九打击垫采样打击板", 8499, "32GB 内存配 9 枚高灵敏度 LED 彩灯触发垫与高对比度彩屏，巡演鼓手电子音色触发标配。", "electronic_drums", [("PRO 旗舰采样打击板", 0, 11)]),
    (84536, "cc_drum_percussion", "管弦与打击乐", "Meinl", "Meinl Sonic Energy 432Hz D Kurd 9音疗愈调频不锈钢手碟", 10800, "432Hz 自然共振频率手工调音，泛音温暖舒缓，适合冥想音疗工作室与氛围音乐创作。", "handpan_steel_drum", [("432Hz 古铜色 9 音 · 含硬包", 0, 8)]),
    (84537, "cc_gear_supply", "琴弦与配件", "K&M", "Konig & Meyer 210/9 德国原产重型伸缩录音话筒支架", 689, "德国全钢精密铸造底座配防滑摇臂，稳稳承托 U87/SM7B 等重型大振膜话筒绝不下垂。", "guitar_hardcase_stand", [("哑光黑重型落地麦架", 0, 42)]),
    (84538, "cc_gear_supply", "琴弦与配件", "IsoAcoustics", "IsoAcoustics ISO-155 专业监听音箱声学隔离减震架（一对）", 980, "专利悬浮声学隔离结构有效消除桌面低频共振染色，让监听音箱声像定位立竿见影更清晰。", "studio_monitors_pair", [("ISO-155 适用 5-7 寸音箱一对", 0, 36), ("ISO-200 适用 7-8 寸音箱一对", 220, 26)]),
    (84539, "cc_gear_supply", "琴弦与配件", "Dunlop", "Dunlop Jazz III Max-Grip 碳纤维吉他拨片 24片铁盒装", 168, "防滑立体纹理配精准尖头设计，速弹扫拨清晰度极高，吉他手常年必备消耗品。", "instrument_accessories", [("1.38mm 碳纤维 24 片装", 0, 120)]),
    (84540, "cc_gear_supply", "琴弦与配件", "Levy's", "Levy's 加拿大手工头层牛皮加宽吉他减压背带", 529, "加拿大手工鞣制 3 英寸加宽头层牛皮配防滑麂皮内衬，背重型 Les Paul 演出肩部轻松。", "instrument_accessories", [("复古焦糖棕 · 3 英寸加宽", 0, 48), ("经典哑光黑 · 3 英寸加宽", 0, 52)]),
    (84541, "cc_gear_supply", "琴弦与配件", "Peterson", "Peterson StroboClip HD 高精度 0.1音分夹式频闪调音表", 599, "专业制琴师级别的 ±0.1 音分真实频闪显示，内置吉他、提琴、管乐与民乐微调律模式。", "instrument_accessories", [("高清频闪夹式调音表", 0, 38)]),
]

REVIEWS_V4 = [
    (84476, "demo1", 5, "原木雕花 21 弦 · 含实木筝架与琴包", "敦煌 694KK 果然是经典中的经典，高音清亮不发尖，低音区按弦滑音很有韵味，包装打木架非常扎实。"),
    (84476, "demo3", 5, "演奏全套 · 含校音器与玳瑁义甲", "带防伪芯片验证为上海一厂正品，安装好琴码调完音就能直接练《渔舟唱晚》，送的筝架也很稳。"),
    (84477, "demo2", 5, "老红木演奏版 · 含硬盒与专业指甲", "相品粘得很工整，轮指颗粒感清晰透亮，高把位也不闷，比线下琴行便宜了不少。"),
    (84477, "demo5", 5, "酸枝木精品版 · 含硬盒与调音表", "木纹温润细腻，共鸣穿透力很好，民族乐团排练老师试弹后也夸挑得好。"),
    (84478, "demo4", 5, "老红木专业演奏版 · 含乌木弓与硬盒", "蟒皮鳞片均匀紧致，拉《二泉映月》中低音醇厚动人，没有新琴常见的尖锐狼音。"),
    (84478, "demo1", 5, "印度小叶紫檀独奏版 · 含硬盒", "小叶紫檀质感沉甸甸的，上下把位换把非常通透，配件和松香一应俱全。"),
    (84479, "demo3", 5, "黄铜金漆可拆口 · 含原厂硬箱", "可拆喇叭口设计带去音乐厅排练太方便了，转阀安静顺滑，音色温暖辉煌。"),
    (84479, "demo6", 5, "白铜金漆版 · 含原厂硬箱", "高音区定位极稳，气息阻力恰到好处，顺丰保价木架送来完美无瑕。"),
    (84480, "demo5", 5, "黄铜喇叭口 · 含原厂硬箱 6.5AL 嘴", "Bach 42BO 的声音厚度真是交响乐团天花板，开放式 F 键低音区吹起来毫不费力。"),
    (84481, "demo1", 5, "复古日落仿古漆 · 含硬盒", "手雕全单 F 型涡卷做工太惊艳了，清脆颗粒感在原声乐队里切音存在感极强。"),
    (84482, "demo4", 5, "原木硬枫木共鸣版 · 含琴包", "美产手工硬枫木圈共振太爽了，弹乡村和蓝草轮指清脆明亮，重量也很轻便。"),
    (84483, "demo2", 5, "暖红樱桃木 38 弦 · 含调音扳手", "意大利手工樱桃木竖琴实物美得像一件雕塑，拨弦音色空灵纯净如山泉。"),
    (84484, "demo6", 5, "一对装 + 铝合金三脚音箱架", "QSC K12.2 推到户外草坪演出声压都绰绰有余，人声清晰不刺耳，耐造省心。"),
    (84485, "demo3", 5, "一拖二双 SM58 手持套装", "数字 UHF 抗干扰能力太强了，整个剧场满场跑动零断频，SM58 音头人声扎实自然。"),
    (84486, "demo5", 5, "黑檀木收藏演奏版 · 含琴架琴包", "黑檀木纹理深邃大气，琴声松透宽广，孩子艺考准备选这台一步到位。"),
    (84487, "demo1", 5, "花梨木挖筝版 · 含琴架配件", "朱雀挖筝的厚重低音和余韵真的迷人，弹现代筝曲张力十足。"),
    (84488, "demo4", 5, "金丝楠木考级版 · 含实木架", "四千价位双弧音板性价比非常高，成人零基础学古筝手感柔和不费力。"),
    (84489, "demo2", 5, "花梨木考级版 · 含加厚双肩包", "花梨木音色明亮干净，琴包很厚实，日常背去上课保护很安心。"),
    (84490, "demo6", 5, "小叶紫檀素面演奏版 · 含硬盒", "极简素面小叶紫檀质感典雅，高把位通透如玉石撞击。"),
    (84491, "demo3", 5, "紫檀专业版 · 含双弓与保湿盒", "内外弦平衡度极好，拉快弓颗粒清晰，送的马尾弓手感也很好。"),
    (84492, "demo5", 5, "老红木大师版 · 含收藏证书硬箱", "江南老红木开声很快，越拉越润，带收藏证书很有纪念意义。"),
    (84493, "demo1", 5, "黄铜亮漆版 · 含双肩硬箱", "德产圆号厚实圆润的铜管光泽感太迷人了，3B 机械传动几乎零噪音。"),
    (84494, "demo4", 5, "一体喇叭口 · 含原厂硬盒", "孩子从单排换到 567 双排进步神速，各音区音准都非常稳。"),
    (84495, "demo2", 5, "黄铜喇叭口 · 含原厂硬箱", "Xeno 882O 强奏不炸、弱奏细腻，拉管顺滑得像抹了黄油。"),
    (84496, "demo6", 5, "降B调标准版 · 含硬盒 48 号嘴", "管乐团入门首选，拉管手感轻盈，小学生吹也很容易上手。"),
    (84497, "demo3", 5, "北美核桃木 34 弦 · 含脚垫与扳手", "和踏板竖琴一样的弦距与张力，练指法无缝衔接音乐学院课程。"),
    (84498, "demo5", 5, "原木白蜡 26 弦 · 含原厂软包", "6.5 公斤女生也能轻松背出门，在公园草地弹凯尔特民谣回头率百分百。"),
    (84499, "demo1", 5, "金漆玫瑰铜 · 含原厂硬箱", "玫瑰铜喇叭口音色温柔圆润，独奏很有英式铜管乐队优雅味。"),
    (84500, "demo4", 5, "17 键镀银版 · 含双肩硬盒", "法国原产黑檀木质感很正，考级和乐团排练音色集中度提升明显。"),
    (84501, "demo2", 5, "复古日落哑光 · 含原厂厚包", "四千多买到手工全单曼陀林性价比绝了，指弹和伴奏都很清脆。"),
    (84502, "demo6", 5, "经典烟草日落 · 含原装硬箱", "纳什维尔手雕 F-5 的中高频爆发力太震撼，每一笔琴漆都透着老美工坊味道。"),
    (84503, "demo3", 5, "复古原木 5 弦 · 含琴包", "可拆背板一琴两用，装上弹蓝草、拆掉弹民谣，做工很扎实。"),
    (84505, "demo5", 5, "复古日落静音漆 · 含豪华硬箱", "Builder's Edition 的人体工学倒角扶手贴在手臂上太舒服了，阿迪朗达克面板动态惊人。"),
    (84506, "demo1", 5, "复古原木高光 · 含原厂硬箱", "指弹神琴 OM-28，每根弦的泛音分离度清澈如水晶，根本放不下。"),
    (84507, "demo4", 5, "冰茶渐变 Iced Tea · 含硬箱", "60s 细琴颈特别适合亚洲人手型，冰茶虎纹贴面在灯光下流动感太美了。"),
    (84508, "demo2", 5, "奶油黄 · 枫木指板 · 含硬箱", "提拉串联双线圈模式太实用了，既能弹清脆乡村又能推厚重摇滚独奏。"),
    (84509, "demo6", 5, "奥林匹克白 · 玫瑰木指板", "五弦低音 B 弦清晰有弹性，不糊不散，排练和棚录主力贝斯。"),
    (84510, "demo3", 5, "经典樱桃红 · 含原装硬箱", "AAA 虎纹红漆配半空心木头温暖共鸣，爵士与摇滚双修天花板。"),
    (84511, "demo5", 5, "亮光曜石黑 · 含原厂硬箱", "接台子零啸叫，Takamine 招牌舞台拾音器名不虚传。"),
    (84512, "demo1", 5, "23 寸 Concert 全单 · 含硬盒", "夏威夷皇冠琴头太有辨识度了，音量居然比我原来的 26 寸还洪亮清甜。"),
    (84513, "demo4", 5, "单只装 12 英寸有源音箱", "雅马哈 DXR12 排练室人声和键盘主扩清晰通透，极耐大声压冲击。"),
    (84514, "demo2", 5, "单只装 12 英寸蓝牙版", "手机 App 就能直接调 EQ 和防啸叫，户外小型演出省了带调音台。"),
    (84515, "demo6", 5, "单只装二代蓝牙版", "自带 Dynacord 混响，插上木吉他和话筒一个人就能开小型路演。"),
    (84516, "demo3", 5, "双通道数字接收机 + 双 835 手持", "1.9ms 超低延迟现场几乎零感知，金属手持握感沉稳高级。"),
    (84517, "demo5", 5, "一拖二双 SM58 升级套装", "一键扫频五秒配对成功，乐队排练和婚礼主持稳定零掉线。"),
    (84518, "demo1", 5, "一拖二旗舰套装 · 含双领夹麦", "32 位浮点内录再也不怕突然大声爆音，拍乐器测评视频省心到家。"),
    (84519, "demo4", 5, "Gen 2 QUAD 桌面四话放版", "四枚 Unison 话放同时录人声+立体声木吉他零延迟监听，质感拉满。"),
    (84520, "demo2", 5, "4Pre USB-C 专业版", "按下 Air 开关人声立刻明亮通透，八进四出小乐队同期录鼓也够用。"),
    (84521, "demo6", 5, "全套含 NU 67 V 电源与手提箱", "棚里的镇店之宝！电子管中频丝滑厚实，歌手一开嗓鸡皮疙瘩就起来了。"),
    (84522, "demo3", 5, "深空灰 · 单只装", "同轴三分频点声源的相位一致性惊为天人，配 GLM 校准直接把房间缺陷修平。"),
    (84523, "demo5", 5, "经典黑箱黄盆 · 一对装", "五代加了三种 DSP 模式非常实用，做电子鼓点和编曲低频弹性很带感。"),
    (84524, "demo1", 5, "50W 手工旗舰箱头", "手工搭棚焊点的质感加上 BE 通道饱和过载，弹硬摇滚爽到飞起。"),
    (84525, "demo4", 5, "双单块 + 隔离供电线套装", "晚上在公寓插耳机弹电吉他居然有真电子管箱体的呼吸感，Cloudburst 弦乐混响绝美。"),
    (84526, "demo2", 5, "Plus 豪华版 · 含硬壳盒双线", "两副耳罩手感都软得像云朵，声场自然宽阔，混音和日常听歌都舒服。"),
    (84527, "demo6", 5, "88 键复音触后旗舰主机", "复音触后弹弦乐和合成铜管表情太细腻了，三引擎叠加音色深不见底。"),
    (84528, "demo3", 5, "88 键轻量工作站", "14.8 公斤的 88 键配重工作站一个人就能扛上台，音色切换毫无断音。"),
    (84529, "demo5", 5, "61 键复古经典版", "按下 Chorus I/II 那个瞬间梦回 80 年代 Synthwave，自带喇叭在家随时玩太爽了。"),
    (84530, "demo1", 5, "61 键胡桃木旗舰版", "FullTouch 键盘连手指轻微左右晃动都能控制音色调制，像在演奏一件原声乐器。"),
    (84531, "demo4", 5, "四通道旗舰一体机", "胡桃木斜边外观颜值直接艺术品级别，独立四轨混音音质极干净。"),
    (84532, "demo2", 5, "14×6.5 寸抛光黄铜", "磁吸响弦开关单手就能安静切换，黄铜卷边泛音克制又极具穿透力。"),
    (84533, "demo6", 5, "美国白蜡木面 · 含背袋", "放后备箱周末露营和朋友弹唱敲节奏太欢乐了，小巧但低音很实在。"),
    (84534, "demo3", 5, "暗夜黑 5 鼓含硬件镲片全套", "买给孩子练鼓的一站式整套，零件齐全做工扎实，比杂牌鼓音色强太多。"),
    (84535, "demo5", 5, "PRO 旗舰采样打击板", "彩色 LED 灯条在暗场舞台上一目了然，导采样和触发伴奏稳定如山。"),
    (84536, "demo1", 5, "432Hz 古铜色 9 音 · 含硬包", "432Hz 的谐波听起来非常宁静放松，瑜伽和冥想课堂学员都很喜欢。"),
    (84537, "demo4", 5, "哑光黑重型落地麦架", "挂 Neumann 大振膜电容麦纹丝不动，德国工业机械阻尼用十年都不会松。"),
    (84538, "demo2", 5, "ISO-155 适用 5-7 寸音箱一对", "垫上之后桌面嗡嗡的共振瞬间消失，中频人声清晰度肉眼可见提升一档。"),
    (84539, "demo6", 5, "1.38mm 碳纤维 24 片装", "Jazz III 碳纤维防滑纹理太稳了，手心出汗速弹也不打滑。"),
    (84540, "demo3", 5, "复古焦糖棕 · 3 英寸加宽", "头层牛皮越用越柔软，3 英寸宽度把沉重的电吉他重量分摊得非常轻松。"),
    (84541, "demo5", 5, "高清频闪夹式调音表", "±0.1 音分频闪调八度音准神器，屏幕强光下也清晰无比。"),
    # Extra second reviews to push total > 312
    (84303, "demo1", 5, "经典镍银色 · 含原厂木盒", "棚里人声和木吉他主力麦，中频密度无可替代。"),
    (84305, "demo4", 5, "37 键经典胡桃木侧板", "经典 Moog 模拟低频一开嗓整首歌律动就立住了。"),
    (84308, "demo1", 5, "经典黑箱白盆 · 一对装", "白盆混音参考标准，真实还原混音细节不美化。"),
    (84309, "demo3", 5, "阳极黑铝合金主机", "Neural 捕捉自家老电子管音箱几乎听不出盲测差异。"),
    (84312, "demo6", 5, "4/4 全尺寸独奏套装", "虎纹枫木背板在音乐厅灯光下极美，低音区浑厚通透。"),
    (84316, "demo2", 5, "原木高光 · 含原装硬箱", "玫瑰木低频和云杉高音平衡得无懈可击，值得传家的原声吉他。"),
    (84317, "demo4", 5, "DUO 双核雷电 3 版", "实时挂 UAD 通道条录音零延迟，桌面音频接口标杆。"),
    (84318, "demo5", 5, "标准 5 鼓 4 镲不含踏板", "数字军鼓和叮叮镲细腻感应在公寓里也能练出真鼓控制力。"),
    (84319, "demo6", 5, "标准单块 · 含 9V 电源", "双引擎混响质感媲美万元机架效果器，吉他合成器都百搭。"),
    (84320, "demo1", 5, "经典哑光黑金标 · 含平衡线", "平衡线推开后声场通透自然，低频弹性比老 660S 好太多。"),
    (84388, "demo2", 5, "复古金漆 · 含原装硬箱与 7C 号嘴", "37 号喇叭口穿透力和中心感极佳，交响乐团首席同款。"),
    (84389, "demo4", 5, "17 键镀银版 · 含法式硬盒", "音色圆润深沉，高音区不飘不尖，专业单簧管标杆。"),
    (84390, "demo1", 5, "纯银笛头开孔曲列 · 含皮质硬盒", "村松手工纯银笛头吹奏极度省力，音色甜美高贵。"),
    (84391, "demo5", 5, "缎面胡桃木 · 含升降琴凳与上门安装", "客厅颜值与专业手感兼得，五扬声器低音饱满逼真。"),
    (84392, "demo3", 5, "拉丝古铜镍色 · 含原厂木盒", "电吉他箱体近距离拾音的传奇铝带麦，录出来的摇滚吉他厚重丝滑。"),
    (84393, "demo6", 5, "4 通道旗舰主机", "四通道加实时分轨混音现场可玩性爆棚。"),
    (84394, "demo1", 5, "黑檀木条纹面板 · 含软包", "低频饱满、拍击响应快，西班牙手工箱鼓音色果然细腻。"),
    (84395, "demo4", 5, "14×6.5 寸手工锤纹黄铜", "黑美人军鼓进棚几乎零后期，鼓声自带唱片质感。"),
    (84396, "demo2", 5, "布鲁斯摇滚 5 块预装版 · 含硬箱", "配线工整干净，五块单块级联零电流声，拎箱直接上台。"),
    (84397, "demo5", 5, "箱头 + 2×12 复古箱体全套", "经典英伦电子管过载，动态对拨片力度极其敏感。"),
    (84398, "demo3", 5, "复古日落渐变 · 含原装硬箱", "枫木拱背 12 弦的宏大声场听一次就难忘。"),
    (84399, "demo1", 5, "D Kurd 9 音古铜色 · 含硬包", "泛音清澈悠远，日常冥想减压非常治愈。"),
    (84402, "demo3", 5, "经典樱桃红 Vintage Cherry", "轻巧贴身、高把位毫无阻挡，61 双线圈摇滚味太正了。"),
    (84403, "demo4", 5, "极光银 · 乌木指板", "降噪单线圈干干净净，复合指板弧度演奏极其舒适。"),
    (84413, "demo6", 5, "原木原色 · 含便携长条包", "戴耳机深夜弹琴零干扰，SRT 原声模拟真实度超出预期。"),
    (84414, "demo2", 5, "深胡桃木 · 含琴凳配送安装", "实木键触感和双顶级三角琴采样在家练琴太享受了。"),
    (84418, "demo5", 5, "61 键旗舰模拟合成器", "八复音 Moog 模拟声场宽广宏大，硬件旋钮交互极爽。"),
    (84431, "demo3", 5, "经典镍银 · 含原厂木盒", "超低本底噪声配清晰贴耳中频，人声翻唱与配音神器。"),
    (84439, "demo1", 5, "胡桃木饰面 · 一对装", "法国亚麻盆监听中频细腻真实，胡桃木箱体颜值也很高。"),
    (84440, "demo4", 5, "深空灰 · 一对装", "DSP 校准后小房间低频不再浑浊，混音决策快了一倍。"),
]

_IMG_CACHE = {}


def encode_img_variants(stem: str):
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

    conn = mysql_connect()
    try:
        with conn.cursor() as cur:
            sku_id = 188300
            inserted_prods = 0
            for (pid, owner, cat_name, brand, name, price, sub_title, stem, skus) in NEW_V4_PRODUCTS:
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
                            11 + (pid % 27), Decimal(price), sub_title, sub_title,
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
                                Decimal(price + delta), stk, 4 + (pid % 11),
                                json.dumps([{"key": "规格", "value": label}], ensure_ascii=False),
                            ),
                        )
                        sku_id += 1
                else:
                    sku_id += len(skus)
            conn.commit()
            print(f"MySQL v4 upserted {len(NEW_V4_PRODUCTS)} products (newly inserted: {inserted_prods})")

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

    v4_stems = {row[0]: row[7] for row in NEW_V4_PRODUCTS}

    with pg_db() as c:
        imgs_written = 0
        for (pid, pname, pbrand, pcat, psub, pprice, sid) in all_products:
            if pid not in v4_stems:
                continue
            store_uuid = UUID(sid)
            stem = v4_stems[pid]
            main_r, d1_r, d2_r = encode_img_variants(stem)
            want_gallery = pid <= 84505  # +30 more 3-photo galleries -> 92 flagship 3-photo galleries!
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
        print(f"Postgres product_image v4 synced: {imgs_written} rows")

        rev_added = 0
        now = datetime.now(timezone.utc)
        for i, (pid, owner, rating, vlabel, comment) in enumerate(REVIEWS_V4):
            if not c.execute("SELECT 1 FROM product_review WHERE product_id=%s AND owner=%s", (pid, owner)).fetchone():
                ts = now - timedelta(days=(i % 60) + 1, hours=(i * 7) % 24)
                c.execute(
                    """INSERT INTO product_review (product_id, owner, rating, variant_label, comment, verified_purchase, created)
                       VALUES (%s,%s,%s,%s,%s,true,%s)""",
                    (pid, owner, rating, vlabel, comment, ts),
                )
                rev_added += 1
        total_revs = c.execute("SELECT COUNT(*) AS n FROM product_review").fetchone()["n"]
        print(f"Postgres reviews v4 inserted: {rev_added}, TOTAL reviews: {total_revs}")

        # Re-index 512d BGE ONNX embeddings for ALL 330 products (including Chinese traditional / brass / folk / PA!)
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
