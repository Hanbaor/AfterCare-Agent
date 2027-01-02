"""HippoRAG 2 Musical Gear Knowledge Graph + Personalized PageRank (PPR) Multi-Hop Compatibility Engine."""

from __future__ import annotations

import logging
import time
from collections import defaultdict
from typing import Any

import psycopg
from fastapi import APIRouter, HTTPException

from .db import db
from .product_images import cover_images
from .semantic_cache import KG_CACHE

logger = logging.getLogger(__name__)
router = APIRouter(tags=["gear-knowledge-graph"])

# 22 Typed Musical Signal-Chain Roles: (role_id, label_zh, keyword_patterns)
ROLE_TAXONOMY: list[tuple[str, str, tuple[str, ...]]] = [
    ("monitor_isolation", "监听音箱隔离减震架", ("隔离减震架", "悬浮避震架", "IsoAcoustics", "ISO-155", "音箱避震")),
    ("acoustic_treatment", "声学防反射与吸音处理", ("防反射", "吸音板", "声学罩", "防喷防反射", "Aston Halo", "RF-X", "Kaotica", "Primacoustic")),
    ("studio_stand_acc", "录音支架与平衡卡农线", ("话筒支架", "话筒架", "麦架", "210/9", "防喷罩", "Mogami Gold Studio", "Canare", "L-4E6S", "卡农", "XLR", "话筒线")),
    ("wireless_mic", "舞台无线话筒系统", ("无线手持", "无线领夹", "SLXD", "BLX288", "EW-DX", "Wireless PRO", "BETA 58A")),
    ("condenser_mic", "录音棚电容/铝带话筒", ("电容话筒", "电容录音麦", "电容麦", "录音麦", "麦克风", "铝带话筒", "动圈话筒", "话筒", "SM7", "SM58", "U 87", "U 67", "TLM 10", "C414", "NT5", "NT1", "TF51", "C-800G", "4038", "R-121", "AT2020", "AT4040", "LCT 440", "WA-47", "WA-87", "Soyuz 017")),
    ("audio_interface", "桌面录音声卡接口", ("声卡", "音频接口", "Apollo", "Focusrite", "SSL 2", "Clarett", "Babyface", "UltraLite", "iD44", "Lyra 2", "Zen Quadro")),
    ("outboard_preamp", "机架话放与母带压缩", ("话筒放大器", "话放", "压缩器", "1073", "WA-2A", "WA76", "LA-610", "Distressor", "CL 1B", "3124V", "Shelford", "Variable Mu")),
    ("studio_monitor", "近场监听音箱", ("监听音箱", "Genelec 8", "KRK Rokit", "Neumann KH 120", "Focal Solo6", "ATC SCM25", "Barefoot", "Dynaudio")),
    ("studio_subwoofer", "录音棚监听低音炮", ("低音炮", "低音监听", "7050CPM", "HS8S", "S10.4", "KH 750", "KS118")),
    ("closed_studio_headphones", "封闭式录音监听耳机", ("封闭式", "DT 770", "M50x", "AONIC 50", "SRH840", "K371", "MDR-7506", "SE846", "IE 400", "U4s", "入耳监听")),
    ("studio_headphones", "参考级混音监听耳机", ("开放式", "参考级监听耳机", "混音监听耳机", "母带监听耳机", "母带混音耳机", "参考耳机", "DT 1990", "DT 900", "HD 490", "HD 650", "HD 600", "HD 660", "MM-500", "Clear MG", "MDR-MV1")),
    ("live_mixer", "现场与录音调音台", ("调音台", "CQ-18T", "MG12XU", "X32", "BiG SiX", "Signature 12", "DM3", "M32R", "LiveTrak", "SQ-5")),
    ("pa_speaker", "舞台有源 PA 主扩", ("有源舞台", "有源 PA", "主扩音箱", "QSC K12", "DXR12", "EON712", "ZLX-12P")),
    ("electric_guitar", "电吉他", ("电吉他", "Stratocaster", "Telecaster", "Les Paul", "SG Standard", "ES-335", "ES-175", "Jazzmaster", "Silver Sky", "Custom 24", "Revstar", "AZ2402", "Gretsch G5422")),
    ("acoustic_guitar", "民谣 / 古典原声吉他", ("民谣吉他", "古典吉他", "电箱吉他", "静音吉他", "Taylor", "Martin", "Gibson J-45", "Cordoba", "Collings", "Lowden", "LL16", "Ramírez", "12弦", "曼陀林", "班卓", "尤克里里")),
    ("bass_guitar", "电贝斯与便携低音", ("电贝斯", "Jazz Bass", "Precision Bass", "StingRay", "U-BASS", "M-Bass", "Dingwall", "Sadowsky", "Höfner")),
    ("guitar_amp", "电子管 / 舞台吉他音箱", ("吉他音箱", "吉他箱头", "箱头", "Marshall", "Friedman", "Tone Master", "AC30", "Mark VII", "Twin Reverb", "DSL40")),
    ("spatial_fx", "立体声混响与空间效果器", ("BigSky", "Eventide", "Microcosm", "Chase Bliss", "Strymon", "立体声混响", "空间混响")),
    ("guitar_fx", "吉他综合与单块效果器", ("效果器", "单块", "Looper", "循环", "Quad Cortex", "HX Stomp", "FM9", "Cali76", "Dream '65", "ACS1", "箱模", "Radial J48", "DI 盒")),
    ("guitar_wireless", "乐器数字无线系统", ("吉他无线", "乐器无线", "GLXD16", "WL-50", "WL-20L", "Relay G10", "XSW-D")),
    ("keyboard_piano", "数码钢琴与舞台电钢", ("数码钢琴", "电钢琴", "舞台电钢", "Nord", "Clavinova", "FP-90X", "CA701", "LX-6", "YC88", "Privia", "Montage", "FANTOM", "Nautilus", "手风琴")),
    ("analog_synth", "模拟合成器与工作站", ("合成器", "Moog", "Prophet", "OB-X8", "PolyBrute", "JUNO-X", "KingKORG", "Multi/Poly", "AstroLab", "Summit", "OP-1", "Keytar", "AX-Edge", "MIDI", "Push 3", "Digitakt", "Syntakt", "MPC X")),
    ("dj_gear", "DJ 控台与黑胶唱盘", ("黑胶", "唱盘", "DJ", "SL-1200", "PLX-1000", "AT-LP120", "CDJ-3000", "XDJ-AZ", "Opus-Quad", "DDJ-GRV6", "Rane Twelve")),
    ("drums_percussion", "爵士鼓 / 电鼓与打击乐", ("爵士鼓", "电子鼓", "军鼓", "套镲", "卡洪", "手碟", "邦戈", "康加", "马林巴", "木琴", "颤音琴", "卡林巴", "拇指琴", "RAV Vast", "SPD-SX")),
    ("chinese_folk", "中国民族乐器", ("古筝", "琵琶", "二胡", "古琴", "笛子", "洞箫", "敦煌", "虎丘", "朱雀", "龙凤", "钧天坊", "虞山", "董雪华", "湛文兵")),
    ("orchestral_wind_string", "交响管弦乐器", ("小提琴", "大提琴", "低音提琴", "萨克斯", "长笛", "单簧管", "双簧管", "大管", "巴松", "小号", "圆号", "长号", "大号", "上低音号", "竖琴", "口琴")),
    ("case_stand_care", "琴箱 / 支架 / 线材与养护", ("硬箱", "软箱", "琴架", "节拍器", "调音表", "恒湿", "琴弦", "哨片", "电源", "耳罩", "耳返", "工作台", "工作桌", "脚架", "吉他线", "背带", "拨片", "BAM", "GEWA", "MONO", "Wittner", "Boveda", "Cioks", "Zuma", "Mogami", "Pedaltrain", "Zaor", "Output Platform")),
]

ROLE_LABELS: dict[str, str] = {r[0]: r[1] for r in ROLE_TAXONOMY}

# Typed Musical Signal-Chain Compatibility Schema: (src_role, dst_role, relation, weight, rationale_zh)
COMPATIBILITY_SCHEMA: list[tuple[str, str, str, float, str]] = [
    ("condenser_mic", "audio_interface", "REQUIRES", 1.5, "需要 48V 幻象供电与洁净话放"),
    ("condenser_mic", "acoustic_treatment", "PAIRS_WITH", 1.35, "抑制卧室墙面早反射，直出棚级干声"),
    ("condenser_mic", "closed_studio_headphones", "PAIRS_WITH", 1.25, "封闭式零漏音人声录制监听"),
    ("closed_studio_headphones", "condenser_mic", "PAIRS_WITH", 1.25, "人声录音与播客录制零漏音搭档"),
    ("closed_studio_headphones", "audio_interface", "PAIRS_WITH", 1.3, "高推力耳放精准驱动封闭式人声监听"),
    ("condenser_mic", "outboard_preamp", "UPGRADES_WITH", 1.1, "模拟电子管/变压器话放质感升级"),
    ("audio_interface", "condenser_mic", "PAIRS_WITH", 1.4, "搭配大振膜话筒发挥话放动态"),
    ("audio_interface", "studio_monitor", "PAIRS_WITH", 1.35, "直连近场监听构建精准混音声场"),
    ("audio_interface", "studio_headphones", "PAIRS_WITH", 1.25, "开放/参考级精准声场混音监听"),
    ("audio_interface", "closed_studio_headphones", "PAIRS_WITH", 1.2, "人声贴唱录制零漏音监听搭档"),
    ("audio_interface", "acoustic_treatment", "COMPLEMENTS", 1.0, "改善桌面声学反射提升听感"),
    ("outboard_preamp", "condenser_mic", "PAIRS_WITH", 1.4, "释放传奇模拟话放与光电压缩特性"),
    ("outboard_preamp", "audio_interface", "REQUIRES", 1.3, "接入高精度 AD/DA 录进 DAW"),
    ("outboard_preamp", "studio_monitor", "PAIRS_WITH", 1.15, "母带级监听实时回放模拟染色"),
    ("studio_monitor", "studio_subwoofer", "UPGRADES_WITH", 1.35, "延伸 24Hz 超低频完整监听频响"),
    ("studio_monitor", "audio_interface", "REQUIRES", 1.3, "平衡线路输出精准驱动监听音箱"),
    ("studio_monitor", "monitor_isolation", "PAIRS_WITH", 1.35, "桌面声学退耦消除共振，收紧中低频结像"),
    ("studio_monitor", "acoustic_treatment", "COMPLEMENTS", 1.1, "治理房内驻波提升声场清晰度"),
    ("monitor_isolation", "studio_monitor", "PAIRS_WITH", 1.35, "适配桌面近场监听音箱隔离桌面共振"),
    ("studio_headphones", "audio_interface", "PAIRS_WITH", 1.35, "高推力耳放充分驱动 250Ω 单元"),
    ("studio_headphones", "outboard_preamp", "PAIRS_WITH", 1.15, "母带级参考耳机直听模拟话放细节"),
    ("live_mixer", "pa_speaker", "PAIRS_WITH", 1.45, "构筑完整 Livehouse / 乐队现场主扩"),
    ("live_mixer", "wireless_mic", "PAIRS_WITH", 1.35, "多通道无线人声与乐器抗啸叫混音"),
    ("pa_speaker", "wireless_mic", "PAIRS_WITH", 1.4, "演出主持与乐队主唱即插即演"),
    ("pa_speaker", "live_mixer", "PAIRS_WITH", 1.35, "多轨乐队排练与现场调音中枢"),
    ("wireless_mic", "pa_speaker", "PAIRS_WITH", 1.4, "舞台演出扩声零断频主力搭档"),
    ("wireless_mic", "live_mixer", "PAIRS_WITH", 1.25, "多路无线话筒统一均衡与防啸叫"),
    ("electric_guitar", "guitar_amp", "REQUIRES", 1.5, "电子管/舞台音箱释放完整电声动态"),
    ("electric_guitar", "guitar_fx", "PAIRS_WITH", 1.35, "单块/综合效果器拓展现代音色矩阵"),
    ("electric_guitar", "guitar_wireless", "PAIRS_WITH", 1.25, "摆脱线缆束缚实现舞台自由走位"),
    ("electric_guitar", "case_stand_care", "COMPLEMENTS", 1.15, "巡演航空软箱、隔离电源与镀膜弦守护"),
    ("acoustic_guitar", "case_stand_care", "REQUIRES", 1.45, "49% 双向恒湿包、调音表与硬箱防开裂"),
    ("acoustic_guitar", "condenser_mic", "PAIRS_WITH", 1.25, "小/大振膜电容麦精准拾取木质原声"),
    ("acoustic_guitar", "guitar_fx", "COMPLEMENTS", 1.15, "箱琴 DI 盒与立体声 Looper 弹唱扩声"),
    ("bass_guitar", "guitar_fx", "PAIRS_WITH", 1.35, "贝斯压缩、前级与综合效果器塑形"),
    ("bass_guitar", "guitar_wireless", "PAIRS_WITH", 1.25, "舞台低音律动零延迟无线连接"),
    ("bass_guitar", "case_stand_care", "COMPLEMENTS", 1.2, "航空防护软箱与录音棚级低损连线"),
    ("guitar_amp", "electric_guitar", "PAIRS_WITH", 1.45, "经典电吉他直插释放标志性过载"),
    ("guitar_amp", "guitar_fx", "PAIRS_WITH", 1.3, "周边混响延时与推子激励音箱潜能"),
    ("guitar_fx", "electric_guitar", "PAIRS_WITH", 1.4, "单块/综合效果器核心信号源"),
    ("guitar_fx", "case_stand_care", "REQUIRES", 1.35, "全隔离大电流电源与效果器板消除底噪"),
    ("guitar_wireless", "electric_guitar", "PAIRS_WITH", 1.45, "电吉他/贝斯舞台零延迟无线搭档"),
    ("guitar_wireless", "guitar_fx", "PAIRS_WITH", 1.25, "直接集成上效果器板省空间"),
    ("keyboard_piano", "studio_headphones", "PAIRS_WITH", 1.4, "深夜公寓练琴不扰民高还原监听"),
    ("keyboard_piano", "case_stand_care", "REQUIRES", 1.35, "重型钢制琴架与德国机械节拍器"),
    ("keyboard_piano", "studio_monitor", "PAIRS_WITH", 1.2, "立式/舞台电钢立体声近场扩声"),
    ("analog_synth", "audio_interface", "REQUIRES", 1.4, "多轨立体声无损录进编曲宿主"),
    ("analog_synth", "studio_monitor", "PAIRS_WITH", 1.3, "精准还原模拟滤波器与超低频谐波"),
    ("analog_synth", "spatial_fx", "UPGRADES_WITH", 1.25, "搭配立体声混响与颗粒空间效果器拓展合成器声场"),
    ("analog_synth", "studio_headphones", "PAIRS_WITH", 1.15, "夜间创作精准监听模拟滤波器细节"),
    ("spatial_fx", "analog_synth", "PAIRS_WITH", 1.25, "适配模拟合成器立体声输入拓展环境音色"),
    ("spatial_fx", "electric_guitar", "PAIRS_WITH", 1.35, "立体声周边混响延时单块主力搭档"),
    ("condenser_mic", "studio_stand_acc", "REQUIRES", 1.3, "稳固录音话筒支架与平衡卡农线防震拾音"),
    ("studio_stand_acc", "condenser_mic", "PAIRS_WITH", 1.3, "适配主流录音棚电容与动圈话筒"),
    ("dj_gear", "studio_monitor", "PAIRS_WITH", 1.4, "近场监听音箱精准对拍与低频监听"),
    ("dj_gear", "closed_studio_headphones", "REQUIRES", 1.35, "高隔音封闭式监听耳机预听下一轨节奏"),
    ("dj_gear", "studio_subwoofer", "UPGRADES_WITH", 1.2, "俱乐部级 Sub-Bass 低频下潜体验"),
    ("drums_percussion", "closed_studio_headphones", "PAIRS_WITH", 1.4, "电鼓静音练鼓与高隔音封闭式耳返监听"),
    ("drums_percussion", "condenser_mic", "PAIRS_WITH", 1.25, "铝带/电容吊麦真实收录军鼓与镲片"),
    ("drums_percussion", "case_stand_care", "COMPLEMENTS", 1.2, "节拍器训练与舞台入耳耳返保护听力"),
    ("chinese_folk", "case_stand_care", "REQUIRES", 1.45, "高精度校音表、机械节拍器与恒湿养护"),
    ("chinese_folk", "condenser_mic", "PAIRS_WITH", 1.3, "清澈捕捉古筝/古琴/二胡细腻泛音"),
    ("chinese_folk", "wireless_mic", "COMPLEMENTS", 1.15, "国风演出与短视频录制 32-bit 无线拾音"),
    ("orchestral_wind_string", "case_stand_care", "REQUIRES", 1.5, "碳纤维航空硬箱、恒湿包、高端套弦与节拍器"),
    ("orchestral_wind_string", "condenser_mic", "PAIRS_WITH", 1.25, "音乐会独奏与艺考作品集录音棚拾音"),
    ("orchestral_wind_string", "studio_headphones", "COMPLEMENTS", 1.1, "回听练习录音精雕音准与乐句表现"),
    ("case_stand_care", "electric_guitar", "COMPLEMENTS", 1.25, "热门搭配电吉他主力机型"),
    ("case_stand_care", "acoustic_guitar", "COMPLEMENTS", 1.25, "热门搭配全单原声吉他"),
    ("case_stand_care", "orchestral_wind_string", "COMPLEMENTS", 1.2, "适配交响管弦乐器日常防护与调音"),
]


def classify_product_role(name: str, category: str = "") -> str:
    """Assign a musical instrument / audio item to its canonical signal-chain KG role."""
    low = (name or "").lower()
    for role_id, _label, keywords in ROLE_TAXONOMY:
        if any(kw.lower() in low for kw in keywords):
            return role_id
    # Category fallback
    if "吉他" in category:
        return "electric_guitar" if "电" in name else "acoustic_guitar"
    if "键盘" in category:
        return "keyboard_piano"
    if "音频" in category:
        return "audio_interface"
    if "管弦" in category:
        return "orchestral_wind_string"
    return "case_stand_care"


def sync_gear_knowledge_graph() -> dict[str, int]:
    """Populate Postgres `gear_kg_edge` across all live products + signal-chain compatibility rules."""
    t0 = time.perf_counter()
    edges: list[tuple[str, str, str, float, str]] = []

    # 1. Domain schema compatibility edges between signal-chain roles
    for src_r, dst_r, rel, w, why in COMPATIBILITY_SCHEMA:
        edges.append((f"role:{src_r}", f"role:{dst_r}", rel, w, why))

    # 2. Product -> Role & Product -> Brand edges from live 608-product embedding table
    with db() as c:
        rows = c.execute(
            "SELECT product_id, title, brand, category FROM product_embedding ORDER BY product_id ASC"
        ).fetchall()
        for r in rows:
            pid = int(r["product_id"])
            role = classify_product_role(r["title"], r["category"] or "")
            pnode = f"product:{pid}"
            rnode = f"role:{role}"
            edges.append((pnode, rnode, "HAS_ROLE", 1.0, ROLE_LABELS.get(role, role)))
            edges.append((rnode, pnode, "INCLUDES_PRODUCT", 0.9, r["title"][:48]))
            brand = (r["brand"] or "").strip()
            if brand and brand != "CC Shop":
                bnode = f"brand:{brand.lower()}"
                edges.append((pnode, bnode, "MADE_BY", 0.6, brand))
                edges.append((bnode, pnode, "BRAND_OFFERS", 0.5, brand))

        c.execute("DELETE FROM gear_kg_edge")
        with c.cursor() as cur:
            cur.executemany(
                """INSERT INTO gear_kg_edge(src_node, dst_node, relation, weight, rationale, updated_at)
                   VALUES(%s, %s, %s, %s, %s, now())
                   ON CONFLICT (src_node, dst_node, relation)
                   DO UPDATE SET weight=EXCLUDED.weight, rationale=EXCLUDED.rationale, updated_at=now()""",
                edges,
            )

    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    return {"products_indexed": len(rows), "edges_synced": len(edges), "elapsed_ms": elapsed_ms}


def run_personalized_pagerank(
    adj: dict[str, list[tuple[str, float]]],
    seeds: dict[str, float],
    *,
    alpha: float = 0.85,
    iterations: int = 12,
) -> dict[str, float]:
    """HippoRAG 2 style Personalized PageRank over the musical gear adjacency graph."""
    seed_sum = sum(seeds.values()) or 1.0
    p0 = {k: v / seed_sum for k, v in seeds.items()}
    scores = dict(p0)

    out_sum = {u: sum(w for _, w in nbrs) for u, nbrs in adj.items()}
    for _ in range(iterations):
        nxt: dict[str, float] = {k: (1.0 - alpha) * v for k, v in p0.items()}
        for u, mass in scores.items():
            if mass <= 1e-9:
                continue
            nbrs = adj.get(u)
            if not nbrs:
                continue
            denom = out_sum[u] or 1.0
            share = alpha * mass / denom
            for v, w in nbrs:
                nxt[v] = nxt.get(v, 0.0) + share * w
        scores = nxt
    return scores


def get_product_kg_recommendations(product_id: int, *, companion_limit: int = 4) -> dict[str, Any]:
    """Run HippoRAG 2 multi-hop PPR from a product node to surface compatible gear & same-role upgrades."""
    t0 = time.perf_counter()
    _ck = f"{product_id}:{companion_limit}"
    _hit = KG_CACHE.get(_ck)
    if _hit is not None:
        return _hit
    with db() as c:
        prod = c.execute(
            "SELECT product_id, title, brand, category, price_cents FROM product_embedding WHERE product_id = %s",
            (product_id,),
        ).fetchone()
        if not prod:
            raise HTTPException(404, "未找到该乐器的图谱节点")

        edge_cnt = int(c.execute("SELECT COUNT(*) AS n FROM gear_kg_edge").fetchone()["n"] or 0)
        if edge_cnt == 0:
            sync_gear_knowledge_graph()

        all_edges = c.execute(
            "SELECT src_node, dst_node, relation, weight, rationale FROM gear_kg_edge"
        ).fetchall()
        all_prods = c.execute(
            "SELECT product_id, title, brand, category, price_cents FROM product_embedding"
        ).fetchall()

    prod_map = {int(r["product_id"]): r for r in all_prods}
    adj: dict[str, list[tuple[str, float]]] = defaultdict(list)
    role_compat_why: dict[tuple[str, str], tuple[str, str]] = {}
    for e in all_edges:
        adj[e["src_node"]].append((e["dst_node"], float(e["weight"])))
        if e["src_node"].startswith("role:") and e["dst_node"].startswith("role:"):
            role_compat_why[(e["src_node"], e["dst_node"])] = (e["relation"], e["rationale"])

    src_role = classify_product_role(prod["title"], prod["category"] or "")
    src_role_node = f"role:{src_role}"
    src_pnode = f"product:{product_id}"

    # Seed PPR at product node + its signal-chain role node for crisp 2-hop compatibility diffusion
    ppr_scores = run_personalized_pagerank(
        adj,
        {src_pnode: 0.45, src_role_node: 0.55},
        alpha=0.85,
        iterations=10,
    )

    # Identify compatible target roles (directly linked from src_role via REQUIRES/PAIRS_WITH/etc.)
    compat_roles: dict[str, tuple[str, str]] = {}
    for (r_s, r_d), (rel, why) in role_compat_why.items():
        if r_s == src_role_node:
            compat_roles[r_d.removeprefix("role:")] = (rel, why)

    # Pick top 1-2 best-scoring products per compatible role for diverse signal-chain coverage!
    by_role: dict[str, list[tuple[float, int]]] = defaultdict(list)
    same_role_candidates: list[tuple[float, int]] = []
    src_price = int(prod["price_cents"] or 0)

    for pid, r in prod_map.items():
        if pid == product_id:
            continue
        p_role = classify_product_role(r["title"], r["category"] or "")
        sc = ppr_scores.get(f"product:{pid}", 0.0)
        if p_role in compat_roles:
            # Prefer items with realistic budget proportionality to the seed instrument
            p_price = int(r["price_cents"] or 0)
            ratio = p_price / max(10000, src_price)
            if 0.12 <= ratio <= 2.6:
                budget_fit = 1.45
            elif 0.04 <= ratio <= 4.5:
                budget_fit = 1.05
            elif ratio > 8.0 or ratio < 0.015:
                budget_fit = 0.25
            else:
                budget_fit = 0.65
            by_role[p_role].append((sc * budget_fit, pid))
        elif p_role == src_role:
            same_role_candidates.append((sc, pid))

    companions_raw: list[tuple[str, str, str, int, float]] = []
    # Order compatible roles by their schema weight (REQUIRES first, then PAIRS_WITH)
    rel_priority = {"REQUIRES": 3, "PAIRS_WITH": 2, "UPGRADES_WITH": 1.5, "COMPLEMENTS": 1}
    ordered_roles = sorted(
        compat_roles.items(),
        key=lambda kv: -rel_priority.get(kv[1][0], 1),
    )
    for target_role, (rel, why) in ordered_roles:
        cands = sorted(by_role.get(target_role, []), key=lambda x: (-x[0], x[1]))
        if cands:
            best_sc, best_pid = cands[0]
            companions_raw.append((target_role, rel, why, best_pid, best_sc))
        if len(companions_raw) >= companion_limit:
            break

    # Pick 2 interesting same-role alternatives (1 higher-tier upgrade, 1 closer value rival)
    same_role_candidates.sort(key=lambda x: -x[0])
    alt_pids: list[int] = []
    higher = [pid for _, pid in same_role_candidates if int(prod_map[pid]["price_cents"] or 0) > src_price]
    closer = [
        pid
        for _, pid in same_role_candidates
        if pid not in higher and int(prod_map[pid]["price_cents"] or 0) <= src_price
    ]
    if higher:
        alt_pids.append(min(higher, key=lambda pid: int(prod_map[pid]["price_cents"] or 0)))
    if closer:
        alt_pids.append(max(closer, key=lambda pid: int(prod_map[pid]["price_cents"] or 0)))

    needed_pids = [x[3] for x in companions_raw] + alt_pids
    covers = cover_images(needed_pids) if needed_pids else {}

    rel_badge_zh = {
        "REQUIRES": "核心必配",
        "PAIRS_WITH": "黄金搭档",
        "UPGRADES_WITH": "进阶升级",
        "COMPLEMENTS": "周边护琴",
    }

    companions = []
    for target_role, rel, why, pid, ppr_sc in companions_raw:
        pr = prod_map[pid]
        companions.append(
            {
                "id": pid,
                "name": pr["title"],
                "brand": pr["brand"] or "CC Shop",
                "category": pr["category"] or "",
                "price_cents": int(pr["price_cents"] or 0),
                "image_url": covers.get(pid, ""),
                "product_url": f"/products/{pid}",
                "relation": rel,
                "relation_badge": rel_badge_zh.get(rel, "推荐搭配"),
                "target_role_label": ROLE_LABELS.get(target_role, target_role),
                "rationale": why,
                "hop_path": f"{ROLE_LABELS.get(src_role, src_role)} ─[{rel_badge_zh.get(rel, rel)}]→ {ROLE_LABELS.get(target_role, target_role)}",
                "ppr_score": round(ppr_sc * 1000, 3),
            }
        )

    alternatives = []
    for pid in alt_pids:
        pr = prod_map[pid]
        p_price = int(pr["price_cents"] or 0)
        alternatives.append(
            {
                "id": pid,
                "name": pr["title"],
                "brand": pr["brand"] or "CC Shop",
                "category": pr["category"] or "",
                "price_cents": p_price,
                "image_url": covers.get(pid, ""),
                "product_url": f"/products/{pid}",
                "tag": "旗舰升级" if p_price > src_price else "同系优选",
            }
        )

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    _res = {
        "product_id": product_id,
        "role": src_role,
        "role_label": ROLE_LABELS.get(src_role, src_role),
        "algorithm": "HippoRAG-2 Personalized PageRank (alpha=0.85, 2-hop KG)",
        "elapsed_ms": elapsed_ms,
        "companions": companions,
        "alternatives": alternatives,
    }
    KG_CACHE.put(_ck, _res, ttl_seconds=180.0, compute_ms=(time.perf_counter() - t0) * 1000)
    return _res


@router.get("/api/kg/product/{product_id}")
def kg_product_endpoint(product_id: int):
    return get_product_kg_recommendations(product_id)


@router.get("/api/kg/stats")
def kg_stats_endpoint():
    try:
        with db() as c:
            row = c.execute(
                """SELECT COUNT(*) AS edges,
                          COUNT(DISTINCT src_node) AS nodes,
                          COUNT(DISTINCT relation) AS relations
                   FROM gear_kg_edge"""
            ).fetchone()
        return {
            "edges": int(row["edges"] or 0),
            "nodes": int(row["nodes"] or 0),
            "relations": int(row["relations"] or 0),
            "roles": len(ROLE_TAXONOMY),
            "schema_links": len(COMPATIBILITY_SCHEMA),
        }
    except (OSError, RuntimeError, ValueError, KeyError, psycopg.Error):
        return {"edges": 0, "nodes": 0, "relations": 0, "roles": len(ROLE_TAXONOMY), "schema_links": len(COMPATIBILITY_SCHEMA)}
