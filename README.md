# legal-ai-agent

`legal-ai-agent` 是一个面向中国商事合同场景的 Legal AI Agent MVP，用于学习、作品展示和真实产品链路验证，并为后续可靠性建设、法律知识增强和商业化扩展保留清晰边界。

当前系统已经实现合同上传、解析与索引、Agent 合同分析、结构化风险报告、Evidence Citation，以及从引用跳转至 PDF 原文并高亮定位的完整闭环。

> **免责声明：** 本项目输出仅供学习、研究和辅助分析，不构成正式法律意见，不能替代执业律师。真实业务中的材料完整性、法律适用、规则时效和最终结论仍需法律专业人员复核。

详细架构、设计原则和开发上下文参见 [PROJECT_CONTEXT.md](./PROJECT_CONTEXT.md)。


## Current Status

**v0.3-mvp-release** — A complete China contract AI Agent MVP.

Implemented:

- Contract RAG
- Agent Reasoning
- Evidence Binding
- Evaluation Framework
- Legal Knowledge RAG
- Legal Citation
- Legal Skill Layer
- Demo UI

## v0.4 Development Checkpoint

The post-v0.3 development checkpoint adds an offline deterministic Evaluation
Foundation; versioned Chinese legal knowledge sourced from official snapshots;
staged `legal_laws_staging` to `legal_laws` indexing; provenance validation;
legal-aware retrieval and legal Citation validation; and a versioned scene Skill
Registry, Resolver, and safe runtime-metadata adapter.

The verified legal dataset currently contains 3 documents and 16 selected
articles from the Civil Code, Personal Information Protection Law, and Data
Security Law. Contract vectors remain isolated in `legal_documents`; legal
vectors remain isolated in `legal_laws` and `legal_laws_staging`.

Scene Skills `saas_contract_review:v1.0`, `nda_review:v1.0`, and
`service_agreement_review:v1.0` now resolve immutable professional policies.
Within the existing bounded Agent Runtime, those policies deterministically
scope contract retrieval topics, allowed legal collections, risk taxonomy, and
recommendation focus.

An independent internal Review Mode layer now composes Comprehensive, Party A,
Party B, Clause Focused, or bounded Custom behavior with the selected Scene
Skill. Mode composition may preserve or narrow Skill scope but cannot expand
legal scope, risk taxonomy, Evidence, Citation, or provenance controls. Skill
and mode identity remain explicit trusted inputs; the LLM cannot choose or
expand them. Multi-turn interaction, HITL, Evaluation Dashboard, and real
task-progress enhancement are not implemented.

The Professional Legal Skill Workflow now supports scene-specific review,
Party perspective review, and Clause-focused review through the product API and
UI. Structured primary risk categories keep focused output machine-verifiable;
Evidence-grounded reasoning and verified legal citations remain bound to
retrieved contract and legal Evidence. Validated on finite acceptance
scenarios; not production-scale reliability evidence.

Evaluation results generated from bundled predictions or synthetic fixtures
validate the deterministic evaluation pipeline, not production DeepSeek
accuracy.

## Demo Flow

```text
Upload Contract
  ↓
Document Analysis
  ↓
Risk Report
  ↓
Evidence Citation
  ↓
Contract Assistant
```

The end-to-end presentation path is Frontend → Backend → AI Service → Agent Runtime → RAG → Legal Knowledge. The browser receives only product-facing reports and citations; internal prompts, traces, metrics, and credentials are never displayed.


## Project Highlights

- **Evidence-grounded legal AI**：风险结论由可追溯的合同 Evidence 约束，而非仅依赖模型记忆。
- **Dual Retrieval**：合同事实证据与独立法律知识依据分路检索、分层表达。
- **Evaluation Framework**：以 Gold Cases 和确定性指标支持风险、引用与结构化输出回归评测。
- **Legal Skill Layer**：付款、续约、违约等审查维度以可加载、可验证、可评测的 Skill 分层组织。
- **Agent Observability**：内部运行 Trace、LLM 指标与 Benchmark 数据为可靠性演进提供基础。

## Demo

演示流程、启动方式与用户操作步骤参见 [Demo Guide](./docs/demo/DEMO_GUIDE.md)。验收模板见 [Demo Acceptance](./docs/demo/DEMO_ACCEPTANCE.md)。

## Screenshots

截图计划见 [Screenshots](./docs/demo/SCREENSHOTS.md)，图片目录为 [`docs/images/`](./docs/images/)。截图将由用户后续手动添加。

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

### Backend

- Spring Boot 业务 API Gateway。
- JWT 用户认证与用户数据隔离。
- 合同元数据、分析任务及文件生命周期管理。
- 面向 AI Service 的安全代理与内部服务认证。
- Agent 请求的用户和合同上下文传递。
- Document 删除生命周期编排。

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
├── deploy/            # 部署编排资源
├── docs/              # 架构、运行、评估与交接文档
├── PROJECT_CONTEXT.md # 项目长期上下文与架构基线
└── README.md           # 项目入口
```

## 当前启动方式

启动前请准备各模块所需的本地环境变量和依赖。不要提交 API Key、数据库密码、JWT 密钥或内部服务 Token。

### Backend

```bash
cd backend
./run-local.sh
```

### AI Service

```bash
cd ai-service
source venv/bin/activate
uvicorn app.main:app --reload
```

### Frontend

```bash
cd frontend
npm run dev
```

浏览器只访问 Frontend，并通过 Spring Boot 调用业务接口；不要让浏览器直接访问 DeepSeek、ChromaDB 或内部 AI Service。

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
