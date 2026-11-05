# 大规模商城数据与公开零售数据

## 商城运行数据

scale-v1 在用户的 WSL2 Ubuntu 中实际生成并写入 mall 专用数据库。所有会员、商品和交易均为合成数据，固定业务时钟为 2026-11-04，数码、随行和居家分类包含不同系列、规格、价格、库存、数量、订单日期及处理状态。

| 新增记录 | 实际数量 |
| --- | ---: |
| 商品 | 10,000 |
| SKU | 30,000 |
| 商城会员 | 10,000 |
| 订单 | 100,000 |
| 订单明细 | 250,000 |
| 历史售后申请 | 10,000 |

当前网页目录包含原演示集合的 12 件商品，共 10,012 件，每页返回 24 件。搜索、分类、排序与分页交由 mall 查询。商品图片复用类型插画，系列名称和价格由固定生成器产生。图片数量并非商品数量。

命名账号 scale-demo 绑定自己的 100 笔订单，其他会员的订单继续受归属检查保护。普通「一键体验」建立个人独立账号，适合演示从空购物车开始购买。PowerShell 中读取规模账号密码。

```powershell
wsl -d Ubuntu --cd /mnt/d/AfterCare-Agent -- /home/lzy/.local/bin/uv run --locked python scripts/demo-user.py scale-demo
```

根目录的 Ubuntu shell 可复现数据并验证。

```bash
uv sync --locked
uv run --locked alembic upgrade head
uv run --locked python -m aftercare.scale_data
uv run --locked python scripts/verify-scale.py
```

生成器仅管理 SC1 命名空间，在写入前拒绝非本版本数据冲突。批次支持重复执行，库存和已有业务记录不被重置。复跑已核对记录数、明细归属、商品与 SKU 对应关系，以及历史售后数量和金额。历史售后先预留自增编号上界，避免并发的新申请占用尚未生成的编号。相关查询添加会员时间、订单明细、商品筛选、SKU 归属和申请订单索引。[生成器](../aftercare/scale_data.py) · [实际清单](../data/manifests/scale-v1.json) · [复跑记录](../artifacts/scale/repeat.txt)

## 公开企业历史交易

UCI Online Retail 由 Daqing Chen 提供，来源是英国一家非实体网店在 2010–2011 年的交易，采用 CC BY 4.0 许可。本项目已实际下载、校验 SHA-256 并导入 PostgreSQL 的 retail_research.uci_transaction，金额保留原始英镑单位。公开顾客编码保留在研究表中，和商城登录身份分别管理。[UCI 数据集](https://archive.ics.uci.edu/dataset/352/online+retail) · [署名与许可](https://doi.org/10.24432/C5BW33)

| 实测数据项 | 数量 |
| --- | ---: |
| 交易明细行 | 541,909 |
| 不同票据号 | 25,900 |
| 不同商品编码 | 4,070 |
| 非空顾客编码 | 4,372 |
| 缺失顾客编号的行 | 135,080 |
| 取消票据的明细行 | 9,288 |
| 负数量的行 | 10,624 |
| 非正单价的行 | 2,517 |

票据数包含取消记录；负数量与取消记录存在交叉。原始数据中的缺失和冲销保留。商家名称、当前库存和现代中文商品政策无法从该来源确认，商城演示采用上面的模拟经营数据。

```bash
uv run --locked python -m aftercare.public_retail
```

下载的 23,715,478 字节压缩包位于 .cache/retail，受 Git 忽略。导入脚本、许可出处、文件哈希和统计清单已提交。相同来源指纹重复执行会复用已完整导入的事务数据，下载内容改变则拒绝导入。[导入器](../aftercare/public_retail.py) · [实测来源清单](../data/manifests/uci-online-retail.json)

## 页面与性能核验

新版手机端提供首页、分类、购物车、我的底部导航；详情页的客服和购买操作固定在底部，购物车合计位于导航上方。客服在手机上使用全屏会话。已在 360、390、430、768 和 1366 像素视口核对布局，并模拟缩小视口检查输入区。浏览器验收使用 WSL Chromium 触屏模拟，Windows 侧 localhost HTTP 返回 200，未进行实体手机触控测试。

规模校验实际请求首两页、最后一页、三个分类、关键字、价格排序、规模商品详情和本人两页订单。本次顺序 HTTP 样本中位数 116.71 毫秒、最大 1,868.01 毫秒。它包含客户端与服务调用耗时，属于本机顺序样本；并发容量仍需单独测试。[查询测量](../artifacts/scale/verification.json) · [手机页面流程](../artifacts/scale/mobile.txt) · [32 项回归](../artifacts/scale/critical.txt)

## Agent 效果状态

本次完整 Agent 在原来的 24 个保留场景上运行两轮，26/48 通过。该集合此前已用于分析，所以本次按回归结果记录。简单基线完成 47 个场景中的 10 个，最后一项触及累计预算阈值。根据用户新的用量授权提高累计阈值后，单独续跑又遇到读取超时。原始批次、暂停和续跑失败都保留，尚无新的完全成功的配对验收。

模型请求新增数据库共享的发出时间，当前间隔为 8 秒，原本的累计用量和 429 冷却记录保留。新的实例应根据自己的供应商限制配置 MODEL_MIN_INTERVAL。后续还需处理泛化任务中的订单定位、资格证据完整性与超时问题，再在新的保留任务上验收。并发数据生成与评测曾在同一实例运行，本轮不将延迟差异归因于 Agent 算法。[本轮原始评测](../artifacts/scale/evaluation/)
