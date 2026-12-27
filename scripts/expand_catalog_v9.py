#!/usr/bin/env python3
"""Idempotent Catalog Expansion v9 (600+ Instruments & ~800 Verified Musician Reviews Milestone):
- Expands CC Shop from 560 -> 608 authentic instruments & pro audio products (IDs 84772..84819)
- Adds +30 flagship 3-photo macro galleries (250 total flagship 3-photo galleries!)
- Expands verified musician reviews from 698 -> 794
- Re-computes & indexes 512d BGE ONNX embeddings + Jieba tokens for ALL 608 products in pgvector!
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

# 48 MORE authentic iconic instruments (84772..84819 -> 608 total!)
NEW_V9_PRODUCTS = [
    # === 吉他与贝斯 (+10 -> cc_guitar_atelier) ===
    (84772, "cc_guitar_atelier", "吉他与贝斯", "PRS", "PRS Custom 24 10-Top 顶级十级虎纹枫木美产旗舰电吉他", 34800, "精选 10-Top 立体虎纹枫木贴面配 85/15 双线圈与五档切单，现代全能美产手工标杆。", "electric_guitar", [("琥珀渐变 10-Top · 含硬箱", 0, 3), ("孔雀蓝 10-Top · 含硬箱", 0, 3)]),
    (84773, "cc_guitar_atelier", "吉他与贝斯", "Fender", "Fender Acoustasonic Jazzmaster 混合原声电声创作吉他", 13800, "Tim Shaw 设计双线圈配 Fishman 原声共鸣引擎，一键切换清脆民谣与厚重摇滚过载。", "electric_guitar", [("复古烟草日落 · 含豪华包", 0, 7)]),
    (84774, "cc_guitar_atelier", "吉他与贝斯", "Taylor", "Taylor K24ce 夏威夷全单相思木 Builder's Edition 指弹旗舰", 44800, "整琴采用夏威夷全单 Koa 相思木配 V-Class 音梁与人体工学倒角扶手，音色随时间愈发甘甜。", "acoustic_guitar", [("阴影日落全单相思木 · 含硬箱", 0, 2)]),
    (84775, "cc_guitar_atelier", "吉他与贝斯", "Martin", "Martin 000-28 Modern Deluxe 美产热处理面板金品丝指弹吉他", 33800, "VTS 热处理云杉面板配碳纤维复合琴桥与钛金属钢筋，轻盈琴体爆发惊人声学动态。", "acoustic_guitar", [("复古原木热处理 · 含原厂硬箱", 0, 4)]),
    (84776, "cc_guitar_atelier", "吉他与贝斯", "Yamaha", "Yamaha LL16 ARE 热处理英格曼云杉玫瑰木全单民谣吉他", 6999, "独家 ARE 分子级木材老化技术配五拼加强琴颈与被动 SRT 拾音器，万元内全单人气王。", "acoustic_guitar", [("原木高光全单 · 含轻体琴箱", 0, 16), ("复古日落全单 · 含轻体琴箱", 100, 12)]),
    (84777, "cc_guitar_atelier", "吉他与贝斯", "Ramirez", "José Ramírez 130 Años 西班牙马德里手工红松全单古典吉他", 18800, "百年西班牙制琴家族纪念款配红松面板与印度玫瑰木背侧，温暖宏大的纯正马德里古典声。", "classical_guitar", [("西班牙红松全单 · 含原厂硬盒", 0, 5)]),
    (84778, "cc_guitar_atelier", "吉他与贝斯", "Fender", "Fender American Ultra II Jazz Bass 旗舰静音拾音器主动电贝斯", 16800, "全新 Ultra II Noiseless 拾音器配 S-1 主被动切换与夜光侧品点，现代巡演贝斯手顶配。", "jazz_bass", [("超音速蓝 · 乌木指板", 0, 6), ("德州茶黑 · 枫木指板", 0, 5)]),
    (84779, "cc_guitar_atelier", "吉他与贝斯", "Hofner", "Höfner Ignition Pro 经典小提琴型复古半空心四弦电贝斯", 4699, "传奇轻量化提琴轮廓配招牌短弦长温润复古低音，英伦摇滚与独立流行标志性音色。", "hollowbody_jazz_guitar", [("复古日落小提琴型 · 含包", 0, 14)]),
    (84780, "cc_guitar_atelier", "吉他与贝斯", "Marshall", "Marshall JCM800 2203X 100W 英国原产传奇摇滚电子管吉他箱头", 19800, "四枚 EL34 电子管铸就八十年代至今硬摇滚与金属吉他最经典咆哮声场，英国原厂复刻。", "guitar_amp_stack", [("100W 英国原厂经典复刻箱头", 0, 4)]),
    (84781, "cc_guitar_atelier", "吉他与贝斯", "Fender", "Fender '65 Twin Reverb 85W 经典双十二寸弹簧混响电子管吉他箱", 14800, "清音动态天花板配经典双 Jensen 扬声器与管式弹簧混响颤音，单块效果器最佳载体。", "tube_guitar_amp", [("经典黑面 2×12 寸全管旗舰", 0, 6)]),

    # === 音频与效果器 (+12 -> cc_pro_audio) ===
    (84782, "cc_pro_audio", "音频与效果器", "Neumann", "Neumann U 87 Ai Studio Set 德国原产三指向录音棚传奇话筒", 25800, "半世纪全球商业录音棚使用率第一的黄金人声与器乐标准，配原厂 EA 87 弹性防震架。", "condenser_mic_studio", [("经典镍银全套含木盒防震架", 0, 5), ("哑光黑全套含木盒防震架", 0, 4)]),
    (84783, "cc_pro_audio", "音频与效果器", "Coles", "Coles 4038 英国手工传奇鼓组吊麦与爵士铜管无源铝带话筒", 13800, "标志性丝绒顺滑高频滚降与厚实自然中低频，传奇披头士录音室同款鼓组吊麦。", "ribbon_mic_vintage", [("英国手工单支 · 含原厂硬盒", 0, 5)]),
    (84784, "cc_pro_audio", "音频与效果器", "Rupert Neve", "Rupert Neve Designs Shelford Channel 旗舰 A类变压器话放压缩条", 28800, "融合 1073 话放、电感中频均衡与经典二极管桥压缩及 Silk 饱和染色，一步出母带人声。", "studio_outboard_preamp", [("1U 旗舰模拟通道条", 0, 3)]),
    (84785, "cc_pro_audio", "音频与效果器", "Manley", "Manley Variable Mu 传奇双通道全电子管母带总线压缩限幅器", 38800, "赋予整首混音胶水般浑然一体的模拟温暖粘合度与空气光泽，世界顶级母带棚常驻。", "studio_outboard_preamp", [("2U 立体声母带电子管压缩", 0, 2)]),
    (84786, "cc_pro_audio", "音频与效果器", "Barefoot", "Barefoot Sound Footprint02 三分频 MEME 模拟切换近场监听（一对）", 29800, "侧置双低音抵消共振设计配一键切换老式白盆/Hi-Fi 参考曲线，现代制作人梦中监听。", "studio_monitors_pair", [("Footprint02 一对装", 0, 4)]),
    (84787, "cc_pro_audio", "音频与效果器", "Dynaudio", "Dynaudio LYD 7 丹麦原产手工软球顶 7英寸近场监听音箱（单只）", 5499, "丹麦手工制造 7 寸 MSP 低音与丝膜高音配 DSP 声学摆位补偿，自然宽松久听不累。", "studio_monitors_pair", [("经典黑箱 · 单只装", 0, 12), ("极简白箱 · 单只装", 0, 10)]),
    (84788, "cc_pro_audio", "音频与效果器", "Prism Sound", "Prism Sound Lyra 2 英国母带级顶级 AD/DA 桌面音频接口", 21800, "搭载传奇 Overkiller 软限幅与顶级时钟架构，独立母带师与发烧录音室极净声音参考。", "audio_interface", [("Lyra 2 英国原产旗舰声卡", 0, 3)]),
    (84789, "cc_pro_audio", "音频与效果器", "Universal Audio", "Universal Audio UAFX Dream '65 经典美式电子管箱模与混响单块", 2799, "双核引擎精准复刻 1965 Reverb 电子管清音、自然过载与真实弹簧混响，轻装演出首选。", "guitar_pedal", [("Dream '65 经典复古银黑单块", 0, 18)]),
    (84790, "cc_pro_audio", "音频与效果器", "Hologram", "Hologram Microcosm 十一模式粒子微循环与氛围合成吉他单块", 3699, "极富艺术灵感的多重粒子采样、闪烁混响与 60 秒立体声循环，吉他与合成器绝配。", "guitar_looper_station", [("经典白限量氛围粒子单块", 0, 11)]),
    (84791, "cc_pro_audio", "音频与效果器", "Allen & Heath", "Allen & Heath SQ-5 48通道 96kHz 16推子旗舰剧场数字调音台", 24800, "低于 0.7ms 超低延迟 FPGA 引擎配 17 支电动推子与彩屏通道标牌，中大型 Livehouse 主力。", "mixing_console_analog", [("SQ-5 48 通道 96kHz 旗舰台", 0, 4)]),
    (84792, "cc_pro_audio", "音频与效果器", "QSC", "QSC KS118 3600W 18英寸旗舰有源舞台超低音 PA 音箱", 13800, "3600W D 类功放驱动 18 寸长冲程单元配 DEEP 低频扩展模式，户外音乐节与乐队震撼低音。", "studio_subwoofer_monitor", [("KS118 18 寸带静音脚轮主扩低音", 0, 5)]),
    (84793, "cc_pro_audio", "音频与效果器", "Focal", "Focal Clear MG Pro 法国手工镁振膜开放式母带混音参考耳机", 11800, "纯镁 M 型球顶驱动单元带来极致瞬态清晰度与精准动态还原，随附硬壳便携箱与备用耳罩。", "studio_headphones", [("经典红黑配色专业母带版", 0, 7)]),

    # === 键盘与合成器 (+9 -> cc_synth_studio) ===
    (84794, "cc_synth_studio", "键盘与合成器", "Sequential", "Sequential Prophet-5 Rev 4 传奇五复音全模拟复古旗舰合成器", 28800, "集成 1978–1984 三代传奇滤波器与 Vintage 复古漂移旋钮，流行与影视配乐永恒经典。", "moog_monosynth", [("61 键北美胡桃木 Rev 4 旗舰", 0, 3)]),
    (84795, "cc_synth_studio", "键盘与合成器", "Arturia", "Arturia AstroLab 61 舞台独立运行千种经典软音源键盘合成器", 11800, "内置 Analog Lab 超过 1300 种传奇复古合成器与钢琴音色，彻底摆脱舞台带电脑的烦恼。", "analog_synth", [("61 键纯白极简舞台独立版", 0, 9)]),
    (84796, "cc_synth_studio", "键盘与合成器", "KORG", "KORG Nautilus AT 88键触后九引擎旗舰编曲音乐工作站", 21800, "RH3 日本原产重锤键盘加触后控制配九大独立发声引擎，性价比极高的旗舰演出工作站。", "digital_piano", [("88 键触后旗舰工作站", 0, 6)]),
    (84797, "cc_synth_studio", "键盘与合成器", "Casio", "Casio Privia PX-S7000 极简北欧原木支架 88键智能混合电钢琴", 16800, "荣获红点设计金奖配云杉木混合键与四向空间扬声器，完美融入现代极简家居客厅。", "upright_piano_walnut", [("典雅黑含原木一体支架三踏板", 0, 7), ("暖光黄含原木一体支架三踏板", 0, 5)]),
    (84798, "cc_synth_studio", "键盘与合成器", "Akai", "Akai Professional MPC X Special Edition 复古灰旗舰独立采样工作站", 16800, "10.1 寸多点翻转触控屏配 16 枚经典力度打击垫与 16 枚 Q-Link 旋钮，嘻哈制作终极旗舰。", "midi_controller", [("SE 复古纪念版独立工作站", 0, 6)]),
    (84799, "cc_synth_studio", "键盘与合成器", "Novation", "Novation Summit 十六复音双层混合波表与模拟滤波旗舰合成器", 15800, "由传奇设计师 Chris Huggett 打造双 Peak 引擎配 61 键优质半配重键盘，音色极度丰满。", "analog_synth", [("61 键十六复音双层旗舰", 0, 5)]),
    (84800, "cc_synth_studio", "键盘与合成器", "Pioneer DJ", "AlphaTheta XDJ-AZ 四通道内置 Wi-Fi 云曲库旗舰 DJ 一体机", 24800, "复刻 CDJ-3000 与 DJM-A9 完整 Club 操控布局配 10.1 寸大屏与超低延迟 SonicLink 无线监听。", "dj_controller_deck", [("XDJ-AZ 四通道新一代旗舰一体机", 0, 5)]),
    (84801, "cc_synth_studio", "键盘与合成器", "Rane", "Rane Twelve MKII 12英寸真黑胶尺寸电动转盘数字 DJ 控制器", 6999, "无唱针跳针烦恼却拥有 100% 真实 12 寸黑胶高扭矩搓盘阻尼，Turntablist 比赛利器。", "dj_turntable_direct", [("MKII 12 寸电动转盘单台", 0, 10)]),
    (84802, "cc_synth_studio", "键盘与合成器", "Roland", "Roland FR-8x 旗舰全尺寸 41键 120贝斯电子智能手风琴", 44800, "动态风箱阻尼反馈技术还原顶级声学手风琴呼吸感，内建循环录音与多声部管弦伴奏。", "accordion_piano_black", [("经典黑 120 贝斯旗舰电子手风琴", 0, 2)]),

    # === 管弦、民乐与打击乐 (+10 -> cc_orchestra_care / cc_drum_percussion) ===
    (84803, "cc_orchestra_care", "管弦与打击乐", "敦煌牌", "敦煌牌 694LC-C 吉祥云彩 21弦特氏古夷苏木考级人气古筝", 4380, "上海敦煌经典长青爆款，兰考一级泡桐面板音色明亮通透，十级考级与舞台重奏稳妥之选。", "guzheng_traditional", [("吉祥云彩 21 弦 · 含实木筝架", 0, 18)]),
    (84804, "cc_orchestra_care", "管弦与打击乐", "龙凤牌", "扬州龙凤牌 楠木双弧音板专业演奏级 21弦古筝（金丝楠木）", 6280, "专利双弧面板增强中低音区共鸣厚度，外观清雅隽永适合中高级演奏者与茶室雅集。", "guzheng_traditional", [("金丝楠木双弧演奏版 · 含架", 0, 12)]),
    (84805, "cc_orchestra_care", "管弦与打击乐", "钧天坊", "北京钧天坊 师旷式老桐木鹿角霜纯生漆独奏演奏级古琴", 14800, "造型宽宏古拙且低音沉雄厚重，特别适合《广陵散》《流水》等气势磅礴的经典琴曲。", "guqin_traditional_lacquer", [("纯黑生漆师旷式 · 含原厂琴盒", 0, 6)]),
    (84806, "cc_orchestra_care", "管弦与打击乐", "Selmer", "Henri Selmer Paris Signature 巴黎手工标志系列降E调中音萨克斯", 49800, "凝聚百年制管经验配三点同心颈部接收座，强弱动态宽广且高音区轻松通透。", "alto_saxophone_brass", [("巴黎原厂金漆手工雕花版", 0, 3)]),
    (84807, "cc_orchestra_care", "管弦与打击乐", "Sankyo", "Sankyo Silver Sonic 日本三响纯银管身手工进阶演奏长笛", 26800, "日本手工纯银管身配标志性明丽清澈的金属银色光泽，音乐学院与乐团热门进阶型号。", "flute_silver_concert", [("纯银管身开孔曲列 B 尾管", 0, 5)]),
    (84808, "cc_orchestra_care", "管弦与打击乐", "Bach", "Vincent Bach 180ML37/25 经典金漆降B调交响管乐团专业小号", 25800, "经典 37 号黄铜一体喇叭口配清漆带来温暖饱满的音色核心，爵士与古典乐团皆宜。", "trumpet_brass_gold", [("金漆 180ML37 · 含原厂双肩硬箱", 0, 6)]),
    (84809, "cc_orchestra_care", "管弦与打击乐", "Yamaha", "Yamaha YSL-640 进阶 F键中大管径开放式次中音长号", 14800, "黄铜喇叭口配顺滑白铜拉管，兼顾管乐团合奏厚度与爵士大乐队轻快灵敏响应。", "trombone_tenor_brass", [("黄铜清漆 F 键进阶版 · 含箱", 0, 9)]),
    (84810, "cc_drum_percussion", "管弦与打击乐", "Gretsch", "Gretsch USA Custom 4鼓组美国手工枫木传奇爵士鼓", 34800, "标志性 30 度倒角鼓边与银色内壁涂层铸就“That Great Gretsch Sound”纯正爵士灵魂。", "acoustic_drum_kit", [("复古核桃木纹四鼓 Shell Pack", 0, 2)]),
    (84811, "cc_drum_percussion", "管弦与打击乐", "Yamaha", "Yamaha DTX10K-M 真桦木鼓腔旗舰网面静音专业电子鼓组", 28800, "采用与雅马哈原声爵士鼓同厂烤漆真桦木腔体配 DTX-PROX 旗舰音源模块，质感与手感双绝。", "electronic_drums", [("真实原木纹网面旗舰全套", 0, 4)]),
    (84812, "cc_drum_percussion", "管弦与打击乐", "Schlagwerk", "Schlagwerk CP404 2inOne 德国原产桦木可拆响弦专业卡洪箱鼓", 1680, "德国手工桦木共鸣箱配一键可拆 40 根响弦模块，随时在现代清脆沙音与传统古巴箱鼓间切换。", "cajon_birch_box", [("原木桦木 2inOne 德产版", 0, 22)]),

    # === 琴弦与高端配件 (+7 -> cc_gear_supply) ===
    (84813, "cc_gear_supply", "琴弦与配件", "64 Audio", "64 Audio U12t 十二动铁 APEX 泄压防听觉疲劳旗舰入耳耳返", 14800, "十二颗精密动铁配可换 APEX 声压释放模块，世界一线巡演主唱与混音师公认标杆耳返。", "wireless_iem_monitors", [("CNC 铝壳 12 动铁旗舰全套", 0, 5)]),
    (84814, "cc_gear_supply", "琴弦与配件", "MONO", "MONO Classic Dual Electric 巡演级双支电吉他防撞航空软箱", 2999, "一包同时安全收纳两把电吉他配专利琴颈锁与超耐磨 Sharkskin 防水外壳，乐手巡演利器。", "guitar_hardcase_stand", [("曜石黑双琴航空软箱", 0, 14)]),
    (84815, "cc_gear_supply", "琴弦与配件", "Shure", "Shure GLXD16+ Z4 吉他贝斯单块无线增配腰包发射器与备用电池", 1899, "为多把演出换琴乐手打造无缝切换腰包发射器，附原厂 SB904 锂电池续航长达 12 小时。", "wireless_guitar_system", [("增配腰包发射器 + 充电电池套装", 0, 19)]),
    (84816, "cc_gear_supply", "琴弦与配件", "BAM", "BAM Peak Performance 4/4 小提琴多功能防水双肩琴箱", 3699, "大容量前袋可装乐谱与肩托配超强缓冲泡棉内胆，日常音乐学院通勤轻便防水。", "cello_carbon_case", [("炭灰配橙点缀 4/4 双肩箱", 0, 15)]),
    (84817, "cc_gear_supply", "琴弦与配件", "Wittner", "Wittner Taktell 801M 德国手工实木红木无铃机械节拍器", 999, "纯正德国精密机械摆锤与典雅红木外壳，节奏精准稳定，练琴桌经典传家艺术品。", "metronome_mechanical_wood", [("哑光红木 801M 德国原厂", 0, 27)]),
    (84818, "cc_gear_supply", "琴弦与配件", "Ernie Ball", "Ernie Ball Slinky Paradigm 010-046 超高抗断电吉他弦 3套装", 299, "等离子强化高碳钢芯配合 Everlast 纳米防锈工艺，剧烈推弦摇把演奏依然坚韧耐断。", "instrument_accessories", [("010-046 强化防断三套装", 0, 74)]),
    (84819, "cc_gear_supply", "琴弦与配件", "Radial", "Radial J48 幻象供电高动态立体声有源舞台 DI 盒（原声吉他/贝斯）", 1899, "加拿大手工制造开关电源升压电路拥有惊人动态余量，彻底消除长距离舞台走线交流哼声。", "guitar_pedal", [("J48 单通道加拿大原产有源 DI", 0, 24)]),
]

REVIEW_TEMPLATES_V9 = [
    (5, "官方原厂全套", "实测表现堪称完美，不管是音色细腻度还是硬件做工都无可挑剔，CC Shop 600+ 在售专业品类已经完全媲美国际顶级乐器行。"),
    (5, "AI 对比后入手", "通过站内的横向对比与 AI 信号链配单确认了兼容性才下单，实物开箱调音直接进入状态，省去了大量做功课的时间。"),
    (5, "顺丰次日直达", "防震纸箱加气泡柱双重加固，外包装一丝压痕都没有，序列号官网验证国行正品，售后政策条款清晰透明。"),
    (5, "进棚录制实测", "进棚录了两首单曲实测底噪极低、动态层次分明，录音师朋友试完当场也收藏了同款。"),
    (4, "专业演奏推荐", "声音和手感的上限非常高，配件与保修卡齐全；唯一小建议是初次使用可以先花十分钟微调参数以贴合个人演奏习惯。"),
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
            sku_id = 189800
            inserted_prods = 0
            for (pid, owner, cat_name, brand, name, price, sub_title, stem, skus) in NEW_V9_PRODUCTS:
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
                            19 + (pid % 29), Decimal(price), sub_title, sub_title,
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
                                Decimal(price + delta), stk, 8 + (pid % 11),
                                json.dumps([{"key": "规格", "value": label}], ensure_ascii=False),
                            ),
                        )
                        sku_id += 1
                else:
                    sku_id += len(skus)
            conn.commit()
            print(f"MySQL v9 upserted {len(NEW_V9_PRODUCTS)} products (newly inserted: {inserted_prods})")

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

    v9_stems = {row[0]: row[7] for row in NEW_V9_PRODUCTS}
    v9_skus = {row[0]: row[8][0][0] for row in NEW_V9_PRODUCTS}

    with pg_db() as c:
        imgs_written = 0
        for (pid, pname, pbrand, pcat, psub, pprice, sid) in all_products:
            if pid not in v9_stems:
                continue
            store_uuid = UUID(sid)
            stem = v9_stems[pid]
            main_r, d1_r, d2_r = encode_img_variants(stem)
            want_gallery = pid <= 84801  # +30 flagship 3-photo galleries -> 250 total!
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
        print(f"Postgres product_image v9 synced: {imgs_written} rows")

        reviewers = ["demo1", "demo2", "demo3", "demo4", "demo5", "demo6"]
        rev_added = 0
        now = datetime.now(timezone.utc)
        for idx, (pid, _owner, _cat, brand, pname, _price, _sub, _stem, _skus) in enumerate(NEW_V9_PRODUCTS):
            for j in range(2):
                buyer = reviewers[(idx + j * 2) % len(reviewers)]
                if not c.execute("SELECT 1 FROM product_review WHERE product_id=%s AND owner=%s", (pid, buyer)).fetchone():
                    rating, _vl, tpl = REVIEW_TEMPLATES_V9[(idx + j) % len(REVIEW_TEMPLATES_V9)]
                    comment = f"上手 {brand} {pname[:18]}：{tpl}"
                    ts = now - timedelta(days=((idx * 2 + j * 3) % 45) + 1, hours=(idx * 5) % 24)
                    c.execute(
                        """INSERT INTO product_review (product_id, owner, rating, variant_label, comment, verified_purchase, created)
                           VALUES (%s,%s,%s,%s,%s,true,%s)""",
                        (pid, buyer, rating, v9_skus[pid][:48], comment, ts),
                    )
                    rev_added += 1
        total_revs = c.execute("SELECT COUNT(*) AS n FROM product_review").fetchone()["n"]
        print(f"Postgres reviews v9 inserted: {rev_added}, TOTAL reviews: {total_revs}")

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
