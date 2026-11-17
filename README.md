# text-based

文字冒险游戏的后端服务：FastAPI → Redis → Celery worker → Postgres（pgvector），
叙事生成时会从世界设定知识库里检索相关设定（RAG），并提供 MCP 接口给 AI 客户端调用。

## 目录结构

```
src/text_based/
├── config.py        配置（pydantic-settings，读取环境变量 / .env）
├── db.py            数据库 engine
├── models.py        SQLAlchemy 模型（Game / Turn / LoreChunk）
├── schemas.py       API 的请求与响应模型
├── game_logic.py    调用 OpenAI 生成叙事（play_turn）
├── main.py          FastAPI 应用
├── tasks.py         Celery 任务（process_turn：检索设定 + 生成叙事）
├── mcp_server.py    MCP 服务（stdio / streamable-http），通过 HTTP 调用 FastAPI
└── rag/
    ├── embeddings.py      文本向量化
    ├── ingest.py          设定文档 → 分块 → 向量化 → 入库
    ├── retrieval.py       search_lore（纯向量）、rrf、search_lore_hybrid（混合检索）
    ├── keyword_search.py  字符二元组关键词打分
    └── eval_retrieval.py  检索评估脚本
alembic/                 数据库迁移
data/lore/world.md       世界设定文档（RAG 的知识库来源）
tests/                   pytest 测试
scripts/                 练习 / 调试用的小脚本
docker-compose.yml       基础容器编排（本地开发）
docker-compose.prod.yml  线上差异配置（加入 Caddy、去掉对外端口、自动重启）
Caddyfile                Caddy 反向代理 / 自动 HTTPS 配置
.github/workflows/deploy.yml   CI/CD：测试通过后自动部署
```

## 常用命令

```powershell
uv sync                                   # 安装依赖
copy .env.example .env                    # 然后填好 .env（不要提交）

docker compose up -d --build --wait       # 启动整套服务
uv run pytest -v                          # 跑测试（不依赖外部服务）
uv run alembic upgrade head               # 手动迁移（compose 里 migrate 服务会自动做）

uv run python -m text_based.rag.ingest    # 把 data/lore/world.md 入库
uv run python -m text_based.rag.retrieval # 检索演示

uv run python -m text_based.mcp_server    # MCP（stdio）
uv run mcp dev src/text_based/mcp_server.py   # MCP Inspector
```

## 端口

| 服务 | 地址 |
|---|---|
| FastAPI | http://127.0.0.1:8000/docs |
| MCP（streamable-http） | http://127.0.0.1:8001/mcp |
| Postgres | 127.0.0.1:5432 |

Redis 不对外开放端口，仅 Docker 内部网络访问。

以上是本地开发时的地址。线上只对公网开放 80/443（由 Caddy 提供 HTTPS），API、MCP、数据库和 Redis 的端口都不对外暴露，详见"部署"一节。

## 检索与评估（RAG）

游戏叙述前，会先根据玩家的行动从世界设定文档（`data/lore/world.md`）里检索相关段落，放进提示词。本节记录检索是怎么做的、怎么评估的、结果如何，以及它的局限。

### 流程

1. **分块**：按 Markdown `## ` 标题切分，一个标题一块，标题和正文保持在同一块里（`rag/ingest.py`）。超过 300 字的节按长度再切，每一片都带着标题。没有 `## ` 标题的文本目前会直接报错，暂不支持。
2. **入库**：用 OpenAI embedding 生成向量，存进 Postgres（pgvector）的 `lore_chunks` 表。
3. **检索**：混合搜索（`rag/retrieval.py: search_lore_hybrid`）：
   - 向量路：余弦距离排序（`<=>`，越小越近）。
   - 关键词路：中文字符二元组（bigram）匹配，按"稀有二元组权重更高"打分（`rag/keyword_search.py`）。
   - 融合：RRF（Reciprocal Rank Fusion），`score = Σ 1/(k+rank)`，`k=60`。
4. **使用**：取前 3 个命中，**全部**放进提示词；不做距离阈值过滤。提示词里写明"设定仅在与玩家行动相关时参考，不相关的忽略"。

为什么不过滤：余弦距离的绝对值不能可靠地区分对错。在我们的评估里，正确的第 1 名距离在 0.43～0.77 之间，错误的第 1 名在 0.56～0.65 之间，两者重叠，任何阈值都会误伤。

### 评估方法

- 评估集是 `(问题, 关键词)` 的列表。检索结果里的前 K 块只要包含关键词，就算命中。关键词必须只出现在目标那一节里，脚本启动时会检查关键词确实存在于 `world.md`。
- **hit@1**：目标节排第 1 名。**hit@3**：目标节在前 3 名内。线上实际放进提示词的是前 3 名，所以 hit@3 更接近"模型能不能看到正确设定"，hit@1 衡量的是排序质量。
- 两套题：
  - **开发集（21 题）**：用来设计和调试分块、混合搜索。**混合搜索是看过其中失败案例之后才设计的**，所以这套题上的提升偏乐观。
  - **留出集（10 题）**：在混合搜索实现并评估之后单独写的，写完没有改过题和关键词。这套题的结果更接近真实水平。

### 结果

| 版本 | 题集 | 题数 | hit@1 | hit@3 |
|---|---|---|---|---|
| 5 块（按段落合并），纯向量 | 开发集（早期 12 题） | 12 | 8 | 11 |
| 10 块（按标题），纯向量 | 开发集 | 21 | 17 | 20 |
| 10 块（按标题），混合 | 开发集 | 21 | 19 | 21 |
| 10 块（按标题），纯向量 | **留出集** | 10 | 7 | 8 |
| 10 块（按标题），混合 | **留出集** | 10 | 8 | 10 |

注：早期 12 题的数字是在其中一题的标注改成"接受两个关键词"之前测的，之后同一题集的纯向量结果略有变化。

### 发现

- **分块比检索算法影响更大。** 按段落合并会产生孤立的标题块和混合了多个主题的块；改成按标题切分后，同样的向量检索在更大的题集上依然更准。
- **混合搜索没有让任何一题变差。** 开发集和留出集上，纯向量答对的题，混合搜索也都答对。它的提升主要体现在**把正确答案拉进前 3 名**（留出集 8→10；开发集 20→21），把它排到第 1 的能力提升较小（留出集 7→8；开发集 17→19）。
- **开发集的提升不能直接当作泛化证据。** 开发集上 17→19，但留出集上只有 7→8。
- **剩下的两个没排到第 1 的留出题**（"草原上的人是怎么生活的"、"我想查一份土地契约"）在混合搜索里都排第 3，仍在提示词里；"北方有什么矿产"在纯向量里排第 3、混合里排第 1，因为"北方"这个二元组在目标节里出现。
- 评估脚本和线上一致：线上日志里的 `score=` 是 RRF 分数（0.016 表示只有一路给分，0.033 表示两路都排第 1）。

### 局限

- **样本很小**（共 31 题），所有百分比都带很大的不确定性，不要当成精确数字。
- 关键词匹配只判断"检索到的块是否含关键词"，**不判断叙述最终有没有用对设定**，也没有评估模型有没有编造设定之外的内容。
- 实现上：每次查询都扫描全部块、重新建关键词索引（10 块时没有问题，块多了需要改）；`lore_chunks` 没有按游戏隔离；分块目前只支持有 `## ` 标题的 Markdown。
- 关键词路用字符二元组，不做分词；对没有字面重叠的同义表达（如"矿产"和"铁矿山脉"）帮不上忙，依赖向量路。

### 复现

```bash
# 入库（需要数据库和 OPENAI_API_KEY）
uv run python -m text_based.rag.ingest

# 评估（PowerShell 先设置 $env:PYTHONUTF8="1"）
uv run python -m text_based.rag.eval_retrieval                      # 开发集，纯向量
uv run python -m text_based.rag.eval_retrieval --hybrid             # 开发集，混合
uv run python -m text_based.rag.eval_retrieval --heldout            # 留出集，纯向量
uv run python -m text_based.rag.eval_retrieval --heldout --hybrid   # 留出集，混合
```

## 世界观文本格式

世界观设定是一份 Markdown 文本，**每个设定条目对应一个 `## ` 二级标题**。系统按标题把文本切成条目，每个条目单独做向量和关键词检索。目前这份文本放在 `data/lore/world.md`，用 `python -m text_based.rag.ingest` 入库。

### 基本规则

1. 每个条目以 `## 标题` 开头（`##` 后面必须有一个空格），标题下面写正文。
2. **一个条目只讲一件事**（一个地点、一个人物、一个势力、一条规则或一个事件）。检索是按条目返回的，一个条目里混了多个主题，会让检索变得不准。
3. 标题要写清楚主题。标题和正文一起被用于检索，所以"## 白鸦港"比"## 地点 3"好。
4. 正文可以有多个段落（段落之间空行）。条目内部可以用 `###` 小标题，它们不会被当作新条目。
5. 中文和英文都可以。
6. 文本里**至少要有一个** `## ` 条目，否则入库会报错（`ValueError`）。

### 长度

- 每个条目（标题加正文）**建议不超过 300 字**。
- 超过 300 字的条目会被**按长度硬切成多块**，每一块都会带上原标题。切分点不考虑句子边界，可能切在句子中间，所以请尽量把条目写短，别依赖自动切分。
- 条目太短（只有一两句）也可以，但太零碎的条目内容太少，检索时区分度会下降。

### 开头部分

第一个 `## ` 之前可以写一行 `# 世界名称` 作为文档标题，它会被忽略，不会入库。**不要在这行之后、第一个 `## ` 之前写别的正文**，那段文字会被当成一个没有 `## ` 标题的条目。

### 示例

```markdown
# 破碎王冠

## 1. 地点：白鸦港

白鸦港是西海岸最大的贸易港口，由十二个商会代表组成的议事会管理。
任何领主都不能在没有议事会许可的情况下带领军队进入城市。

## 2. 人物：伊莎贝尔修女

伊莎贝尔是白塔修道院的院长。修道院不拥有大规模军队，
却掌握着大陆最完整的历史档案和土地契约。

## 3. 规则：战争与补给

军队需要粮食、马匹和薪水。领主可以征召农民，
但农民离开土地太久会影响收成。
```

标题里的编号（"1."）和"类别："前缀只是 `world.md` 采用的写法，方便人阅读和在日志里辨认，不是必须的。

### 写设定时的建议

- 写**事实和状态**（"白鸦港由议事会管理"），不要写给叙述者的指令（"叙述者必须让玩家去白鸦港"）。设定会被原样放进提示词，指令性的文字会干扰故事生成。
- 同一件事不要在多个条目里重复，容易让检索返回重复内容。
- 条目之间有联系时，用名字互相提到即可（如在"艾德温"条目里写"向自由商人同盟借款"），检索会同时找到相关条目。

### 尚未实现

- 目前只能通过修改 `data/lore/world.md` 并重新运行入库来更新设定；**还没有让玩家提交设定的 API**。
- 设定还没有按游戏隔离（所有游戏共用同一份设定库）。
- 没有对提交内容的长度、条目数量做限制，也没有针对恶意内容（例如试图改写叙述者行为的提示词注入）的过滤。
- 不支持没有 `## ` 标题的纯文本；这类输入需要先做结构化，是之后的计划。

## 部署

线上运行在一台 AWS Lightsail 实例（Ubuntu 24.04，2 GB 内存）上，用 Docker Compose 编排。

### 架构

- **Caddy**：唯一对公网开放的入口（80/443），自动申请和续期 HTTPS 证书，反向代理到 API。
- **API / worker / Redis / Postgres**：只在 Docker 内部网络里互相访问，数据库和 Redis 端口不对外暴露。
- **MCP 服务**：只在本地开发时启动（`profiles: ["local"]`），线上不运行；本地客户端通过 stdio 启动 MCP 进程，再用 API 密钥访问线上接口。

配置分两层：`docker-compose.yml` 是基础配置，`docker-compose.prod.yml` 只写线上的差异（加入 Caddy、去掉对外端口、容器自动重启）。服务器的 `.env` 里设置 `COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml`，所以服务器上直接 `docker compose up -d` 就会同时应用两个文件。

### 安全

- 所有接口要求请求头 `X-API-Key`，缺失返回 422，错误返回 401；比较用 `secrets.compare_digest`，避免时序攻击。
- 密钥和 OpenAI key 只存在服务器的 `.env`（权限 600）和 GitHub Secrets 里，不进仓库、不进镜像（`.dockerignore` 排除）。
- 输入长度有上限（行动 ≤ 500 字，世界设定 ≤ 1000 字），超出直接 422，不会进入队列。
- 服务器拉取代码用只读 deploy key；GitHub Actions 登录服务器用专用的 SSH 密钥。

### 自动部署（CI/CD）

推送到 `main` 后，GitHub Actions 依次执行：

1. `test`：安装依赖，运行 pytest（用占位环境变量，测试不连接真实外部服务）。
2. `deploy`：测试全部通过后，SSH 登录服务器，`git pull` 然后 `docker compose up -d --build`。

测试失败时不会部署。

### 首次部署步骤

```bash
git clone <repo> && cd text_based
# 创建 .env（参见 .env.example，另需 API_KEY 和 COMPOSE_FILE）
chmod 600 .env
docker compose up -d --build
docker compose exec api python -m text_based.rag.ingest
```

### 已知局限

- 单台服务器，没有高可用；数据库没有自动备份。
- 部署时 `--build` 会让服务短暂重启，没有做零停机。
- 没有监控和告警（阶段 5 未做）。