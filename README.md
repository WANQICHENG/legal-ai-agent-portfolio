# legal-ai-agent

`legal-ai-agent` 是一个面向中国商事合同场景的 Legal AI Agent MVP，用于学习、作品展示和真实产品链路验证，并为后续可靠性建设、法律知识增强和商业化扩展保留清晰边界。

当前系统已经实现合同上传、解析与索引、Agent 合同分析、结构化风险报告、Evidence Citation，以及从引用跳转至 PDF 原文并高亮定位的完整闭环。

> **免责声明：** 本项目输出仅供学习、研究和辅助分析，不构成正式法律意见，不能替代执业律师。真实业务中的材料完整性、法律适用、规则时效和最终结论仍需法律专业人员复核。

详细架构、设计原则和开发上下文参见 [PROJECT_CONTEXT.md](./PROJECT_CONTEXT.md)。


## 核心功能

| 能力 | 实现 |
| --- | --- |
| 合同审查 | 支持 SaaS、NDA 和服务协议，可选择综合审查、甲方或乙方视角及条款聚焦。Agent 输出结构化风险报告。 |
| 证据追溯 | 合同原文与法规分路检索，风险项绑定证据。PDF 合同支持从报告定位到对应页和高亮原文。 |
| 多轮与人工复核 | 审查报告页支持围绕风险项追问。后端保存会话、风险发现和审批记录，执行前检查审批状态。 |
| 回归评估 | 提供合同审查、检索、引用、Skill 与多轮会话的离线评估。 |

最近的版本标签为 `v0.3-mvp-release`。后续开发版本加入了法律知识索引、专业审查工作流和多轮助手。

## 演示路径

1. 上传仓库中的[合成 SaaS PDF](./evaluation/datasets/scene_skills/runtime_fixtures/synthetic_saas_agreement.pdf)，选择 SaaS 合同与综合审查。
2. 打开分析报告，查看风险项及其证据，点击可用的 PDF 引用定位原文。
3. 在报告页选中一个风险项发起追问，随后刷新页面查看历史。

[演示指南](./docs/demo/DEMO_GUIDE.md)记录了页面操作。新环境请使用下方的本地启动步骤。

## 项目目标

- 上传并管理 PDF、TXT 等合同文件。
- 解析合同文本并建立合同级向量索引。
- 通过 Agent 对指定合同执行问答和风险分析。
- 输出结构化法律风险报告及可追溯 Evidence Citation。
- 将引用定位到真实 PDF 页码和原文片段。
- 在用户、合同和内部服务边界上保持数据隔离。

## 当前已实现功能

### Frontend

- Vue 3 + TypeScript 用户界面。
- JWT 登录认证与受保护路由。
- 合同工作台、搜索、分页及状态展示。
- 合同上传与分析任务创建。
- Task Workspace 与 Agent Workspace。
- Agent 问答和分析状态展示。
- 结构化法律风险报告展示。
- Citation 合同原文查看。
- PDF 页码跳转和文本高亮定位。
- 合同、任务、原始文件及向量数据的删除入口。
- 报告页内嵌追问、会话历史和人工审批面板。

### Backend

- Spring Boot 业务 API Gateway。
- JWT 用户认证与用户数据隔离。
- 合同元数据、分析任务及文件生命周期管理。
- 面向 AI Service 的安全代理与内部服务认证。
- Agent 请求的用户和合同上下文传递。
- Document 删除生命周期编排。
- 会话持久化、风险发现记忆，以及审批决策与执行门禁。

### AI Service

- FastAPI 内部 AI 服务。
- LangGraph Agent Runtime。
- Agent Core v2：Planner、Legal Reasoner、Verifier。
- Contract Review Skill 执行链路。
- DeepSeek 普通文本与结构化 JSON 调用隔离。
- Evidence Binding 与引用完整性约束。
- Structured Legal Risk Report。
- Node-level failure observability。

### RAG

- ChromaDB 合同向量库。
- 文档解析、文本切分、Embedding 和持久化索引。
- `user_id + document_id` 双重作用域检索。
- 页码、chunk、文件名和原文 quote 等 Evidence metadata。
- 删除后的向量 scope 复查，避免孤儿 chunks。

## Demo 已验证流程

真实验证链路：

```text
Browser
  → Spring Boot
  → AI Service
  → LangGraph Agent
  → DeepSeek
  → Risk Report
  → Citation
  → PDF Highlight
```

已完成的真实验证包括：

- Agent Core v2 真实运行。
- DeepSeek API 真实调用成功。
- Evidence 与模型风险项安全绑定。
- Citation 跳转至对应 PDF 页面并高亮原文。
- 单用户、单合同检索隔离。
- Document 删除生命周期及 Chroma 向量清理。
- M1 Demo Stability、M2 Product UI、M2.1 Document Delete Lifecycle 和 M3 Agent Demo 验收。

## 技术架构

```mermaid
flowchart TD
    F[Frontend<br/>Vue 3 + TypeScript] -->|JWT / HTTP| B[Backend<br/>Spring Boot 3 + Java 21]
    B -->|内部服务认证| A[AI Service<br/>FastAPI + LangGraph]
    A --> D[DeepSeek API]
    A --> C[(ChromaDB)]
    B --> M[(MySQL)]
```

- **Frontend** 负责登录、合同管理、任务工作区、Agent 交互、风险报告和 Citation/PDF 展示。
- **Backend** 是浏览器唯一业务入口，负责认证、用户隔离、业务数据、文件与任务生命周期，以及 AI Service 安全代理。
- **AI Service** 负责文档处理、RAG、LangGraph Agent、Legal Skill 执行、证据校验和模型调用。
- **DeepSeek** 负责受 Prompt 与结构化 Schema 约束的推理和生成。
- **ChromaDB** 保存带用户及合同作用域的合同向量与 Evidence metadata。

## 技术栈

| 模块 | 技术 |
| --- | --- |
| Frontend | Vue 3、TypeScript、Vite、Vue Router、Pinia、Axios、Element Plus、PDF.js |
| Backend | Spring Boot 3、Java 21、Spring Security、JWT、MyBatis-Plus、MySQL |
| AI Service | Python、FastAPI、LangChain、LangGraph、OpenAI-compatible SDK |
| RAG | Embedding、Retriever、ChromaDB、Evidence metadata |
| LLM | DeepSeek API |

## 项目结构

```text
legal-ai-agent/
├── frontend/          # Vue 3 Web 应用
├── backend/           # Spring Boot 业务、安全与生命周期服务
├── ai-service/        # FastAPI、LangGraph、RAG 与 Legal Skill
├── evaluation/        # 离线评估、合成数据与结果
├── tests/             # 仓库级评估回归
├── deploy/            # 部署编排占位
├── docs/              # 架构、运行、评估与交接文档
├── PROJECT_CONTEXT.md # 项目长期上下文与架构基线
└── README.md           # 项目入口
```

## 本地启动

需要 Java 21、Maven、MySQL 8、Python 3.11+ 和 Node.js 20.19+。以下命令适用于 Bash，数据库示例使用新的本地 `legal_ai` 库。

### 1. 初始化数据库

使用有建库和建表权限的本地账号，从仓库根目录执行。另为应用配置一个具有本库读写权限的账号。

```bash
mysql -u root -p -e 'CREATE DATABASE IF NOT EXISTS legal_ai CHARACTER SET utf8mb4'
cat docs/sql/users.sql backend/src/main/resources/db/{document_schema,analysis_task_schema,conversation_schema,finding_ledger_schema,approval_schema}.sql |
  mysql -u root -p legal_ai
```

只有旧库缺少 `documents.storage_key` 时才需要评估并执行 [旧库迁移脚本](./backend/src/main/resources/db/document_storage_migration.sql)。

### 2. 启动 AI Service

```bash
cd ai-service
python3 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
cp -n .env.example .env
```

在 `.env` 中配置本地服务令牌 `SERVICE_TOKEN`，启用 `AGENT_CORE_V2_ENABLED=true`，并为实际审查提供可用的模型配置。只使用可发送给模型服务的合成合同。首次生成向量时，Chroma 的默认嵌入模型可能需要下载。

如需演示法规检索，可在同一目录初始化本地法规索引：

```bash
python -m legal_knowledge.ingestion --validate-only
python -m legal_knowledge.ingestion --build-index --manifest ./data/legal-index-manifest.json
python -m legal_knowledge.ingestion --publish-index --manifest ./data/legal-index-manifest.json
```

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 3. 启动 Backend

在另一个终端从仓库根目录执行：

```bash
cd backend
cp -n .env.example .env.local
```

在 `.env.local` 中填入本地数据库账号和密码、至少 32 字节的随机 `JWT_SECRET`，并令 `AI_SERVICE_TOKEN` 与 AI Service 的 `SERVICE_TOKEN` 一致。可以用 `openssl rand -hex 32` 生成随机值。示例配置将 Backend 绑定到 `127.0.0.1`。

```bash
./run-local.sh
```

新库可通过本机 `POST http://localhost:8080/api/users` 创建演示账号，请求体包含 `username`、`password` 和 `email`。演示账号仅用于本地环境。

### 4. 启动 Frontend

在第三个终端从仓库根目录执行：

```bash
cd frontend
npm ci
npm run dev
```

浏览器打开 `http://localhost:5173`。Vite 将 `/api` 请求代理到本机 Spring Boot 服务。三个服务都按本地开发方式启动，仓库中的 Compose 文件是部署占位。

## 验收范围

- [P5.9A 本地验收](./docs/reports/P5_9A_DEMO_UI_RESTYLE_REAL_MULTITURN_FIX.md)记录了一次合成 SaaS 合同的真实模型审查、两轮回复与刷新后的历史恢复。
- [P5.10 内嵌追问验收](./docs/reports/P5_10_INLINE_MULTI_TURN_LEGAL_CHAT_ORIGINAL_CONTRACT_RESTORE.md)覆盖模拟浏览器回归和本地既有任务的 PDF 定位。新版追问的完整真实模型三轮验收、真实审批后继续执行和生产数据库验证仍待完成。
- 本地回归可分别在 `frontend/` 运行 `npm run build`，在 `backend/` 运行 `mvn test`，以及在 `ai-service/` 安装 `pytest` 后运行 `python -m pytest`。离线流程使用合成样例或模拟响应。

## Evaluation

项目包含独立的 Phase N1 黑盒评测框架：

- 使用简单 JSON 维护人工 Gold Cases。
- 通过现有 Agent API 获取结构化报告，不复制 Agent 业务逻辑。
- 自动计算 Risk Detection Score。
- 自动检查 Evidence Citation 的页码、quote 和 document ID。
- 自动检查风险报告结构完整性。
- 生成可版本比较的 JSON 报告。

示例 Case 均位于 `evaluation/examples/` 并明确标注 sample only；单元测试使用 Mock Agent response，不调用真实 DeepSeek。详细说明参见 [evaluation/README.md](./evaluation/README.md)。

Phase N2.1 提供付款、自动续期、违约责任、验收和解除终止五类 sample-only Case；它们不绑定真实合同。Phase N2.2 提供通过现有 Spring Boot JWT Agent 代理运行固定授权合同的能力，Runner 不自动发现合同，缺少 `EVALUATION_JWT_TOKEN` 时安全失败。

Current Evaluation Dataset 已进入 Phase N2.3：Contract Registry 登记首个经过验证的 Real Gold Contract `citation_v1_gold_contract.pdf`，并提供付款、自动续期、违约责任三个真实 Gold Case。确定性评分除 Risk/Citation/Structure 外，增加 Evidence Page Match 与 Evidence Keyword Match；测试仍全部使用 Mock response，不调用真实 Agent 或 DeepSeek。

## N3 Reliability

### N3.1 Agent Execution Trace

Agent Core 现已提供内部执行 Trace：每次运行生成独立 `run_id`，记录 Planner、LegalReasoner、Verifier 的开始时间、结束时间、耗时、成功或失败状态及安全错误分类。Trace 采用有界进程内存和结构化 `AGENT_TRACE` 日志，不进入 AgentState、LegalRiskReport 或浏览器 API 响应，也不记录问题、Prompt、合同正文、Evidence quote、模型响应或凭据。

### N3.2 LLM Metrics & Cost Tracking

Agent Core 在不改变 `chat_json() -> str`、Prompt 或 API schema 的前提下，记录 Planner、LegalReasoner、Verifier 每次 LLM 调用的模型名、耗时、provider token usage、成功状态和安全错误分类，并在 `AgentRunTrace` 中聚合调用数、token 与总耗时。Token 缺失时保持 `null`，不自行估算。成本计算使用显式注入的模型费率配置；未配置价格时 estimated cost 为 `null`。


### N3.3 Unified Agent Benchmark Report

Evaluation 可通过 `--report-mode benchmark` 将确定性质量得分、可选 `AgentRunTrace`、LLM usage 和成本估算聚合到独立的 `evaluation/reports/latest_benchmark.json`。旧 `score` 模式仍是默认值并继续写入 `latest.json`。Benchmark 仅保存 Case/Contract ID、得分、状态、耗时、调用数、token 数和成本；观测数据不可用时保持 `null`，不伪造数据，也不保存问题、Prompt、合同正文、Evidence quote 或模型响应。
## Legal Knowledge Layer

### N4.1 Legal Knowledge Base Foundation

项目已建立与生产 Agent 隔离的离线中国法律知识数据基础：`LegalArticle` 模型、JSON Schema、Dataset Registry、严格 Loader、字段与重复 ID 校验，以及少量 `sample_only` 民法典合同编示例。N4.1 不接入生产 Agent，也不会自动下载或联网更新法律文本。示例数据仅用于结构和校验测试，投入检索或法律分析前必须对照权威现行来源人工复核。

详细设计参见 [Phase N4.1 文档](./docs/legal_knowledge/PHASE_N4_1.md)。



### N4.2 Legal Vector Index + Retriever Foundation

已新增独立 `LegalVectorStore`、幂等 Article Indexer 和 `LegalRetriever`。法律数据固定写入 `legal_laws` collection，默认持久化到独立的 `./data/legal_chroma`，并通过注入方式复用现有 Embeddings 接口。Retriever 支持 `category` 与 `status` 基础过滤。

详细设计参见 [Phase N4.2 文档](./docs/legal_knowledge/PHASE_N4_2.md)。

### N4.3 Dual Retrieval Integration

Agent Core v2 已接入合同与法律双路检索：合同证据继续由原有 `legal_documents` collection 按 `user_id + document_id` 隔离检索，法律证据仅由 `LegalRetriever` 查询独立 `legal_laws` collection。内部证据以 `E#` 和 `L#` 分开编号，Reasoner 只能基于对应证据形成合同事实或法律依据，Verifier 对法律引用做 ID 与支持性校验。

法律检索失败时安全降级为原有合同证据流程，不跨 collection fallback。公开 Agent API、`LegalRiskReport`、`ContractEvidence` 和 Feature Flag 默认值保持不变；法律 Citation 以报告级 `type=legal` 来源 metadata 表达，不向公开风险项注入新字段或法律全文。

详细设计参见 [Phase N4.3 文档](./docs/legal_knowledge/PHASE_N4_3.md)。

### N4.4 Legal Citation Generation and Evidence Binding

Agent Core v2 已建立内部 LegalCitation 与每项风险的 Evidence Binding。法律 Citation 只能由程序从 LegalRetriever 返回的 L 编号 Evidence 生成，并再次验证 article ID、法律名称、条号、效力状态、生效日期和来源完全一致；模型不能生成或覆盖这些字段。

每项经验证风险显式绑定合同 E 编号和法律 L 编号。普通合同事实风险仍可仅使用合同 Evidence；包含法律规定、法条、责任依据或合法性判断的风险必须具有受支持的 Legal Citation，否则按证据不足排除。公开 LegalRiskReport schema 保持不变，合同 Citation 保留全部旧字段并增加 type=contract 判别字段，法律 Citation 仅作为安全的报告级 source metadata 输出。

详细设计参见 [Phase N4.4 文档](./docs/legal_knowledge/PHASE_N4_4.md)。

## Legal Skill Layer

### N5.1 Legal Skill Layer Foundation

项目已建立与生产 Agent Runtime 解耦的声明式 Legal Skill Framework，包括纯数据模型、JSON Schema、严格 Validator、本地 Loader 和独立进程内 Registry。当前提供付款、续约和违约三个 sample-only 模板，仅描述审查目标、风险维度、证据类型和输出结构，不包含法条、合同文本或可执行风险规则。

N5.1 尚未接入 Planner、Reasoner、Verifier、Graph、现有生产 Skill Executor 或 Evaluation Runner，不改变 Agent 行为。未来 Skill 将在独立阶段完成专业审核、版本固定、执行工作流绑定与 Skill Evaluation 后再显式启用。

详细设计参见 [Phase N5.1 文档](./docs/legal_skills/PHASE_N5_1.md)。

### N5.2 Contract Review Skill Execution Framework

已新增独立的确定性 Skill Execution Layer：BaseSkillExecutor、SkillExecutionContext、SkillResult、LegalSkillExecutionService，以及 payment、renewal、breach 三个基础 Executor。执行层只消费带既有 E/L 编号的 Evidence Fragment，并在返回前校验所有风险引用均来自输入 Context，禁止 Executor 创建新 Evidence ID。

Skill metadata 与 Python Executor mapping 分开保存，JSON 不包含类路径。当前实现仅识别基础文本信号，用于审查维度路由，不进行复杂法律判断。N5.2 仍未接入 Agent Core、生产 app/skill、Retriever、LLM 或 API；Agent integration 计划在后续阶段显式完成。

详细设计参见 [Phase N5.2 文档](./docs/legal_skills/PHASE_N5_2.md)。

## Phase Next

- 完善 Evaluation 体系与可重复基准。
- Phase N3：增强 Agent Reliability，包括传输重试、超时预算、失败恢复和运行诊断。
- 建设权威、可核验、可追踪时效的中国法律知识 RAG。
- 扩展和评估 Legal Skill Layer。
- 支持结构化报告导出。
- 优化 Docker、监控、审计、配置管理和生产部署工程。

## 法律专业能力参考

项目参考 [claude-for-legal-ZH](https://github.com/CSlawyer1985/claude-for-legal-ZH) 的中国法律工作流和专业方法。参考内容作为 Legal Skill 方法层来源之一，不替代本项目自主实现的工程层、Agent Runtime、安全架构和数据体系；具体能力需经过许可证检查、来源记录、测试和法律专业复核。


### N5.3 Skill Agent Integration + Risk Evaluation

Agent Core v2 已接入确定性 Skill Selection 与 Skill Execution：Planner 后根据明确问题意图和 review scope 选择 payment、renewal 或 breach Skill，证据检索后运行本地 Executor，再进入原有 LegalReasoner 与 Verifier。Skill 风险信号仅使用 State 中已有 E/L Evidence，未知或无绑定 Evidence fail closed；它不会绕过 Verifier，也不改变公开 API 或 LegalRiskReport。

详细设计参见 [Phase N5.3 文档](./docs/legal_skills/PHASE_N5_3.md)。


### N5.4 Skill Evaluation Benchmark

项目新增独立、离线的 Legal Skill Benchmark。它使用 sample-only fixture 验证 payment、renewal、breach 三个 Skill 的确定性选择、风险识别和 Evidence ID 绑定。运行 python evaluation/scripts/run_evaluation.py --report-mode skill 会写入 evaluation/reports/latest_skill.json，不调用 Agent API、DeepSeek 或真实合同。

详细设计参见 [Phase N5.4 文档](./docs/legal_skills/PHASE_N5_4.md)。
