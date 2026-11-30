# legal-ai-agent 项目上下文

## 项目介绍

`legal-ai-agent` 是一个面向中国商事合同场景的 Legal AI Agent MVP，兼顾学习、作品展示和真实产品验证，并为未来商业扩展保留清晰边界。

当前主链路为：用户登录并上传合同，系统解析文档并建立合同级向量索引；用户发起合同分析或围绕指定合同提问；LangGraph Agent 规划任务、检索证据、执行法律推理和验证；系统最终返回结构化风险报告、Evidence Citation，并支持定位和高亮 PDF 原文。

> 本系统输出仅用于学习、研究和辅助分析，不构成正式法律意见，不能替代执业律师。真实交易、诉讼、重大权益和时效事项必须由法律专业人员复核。

## Release Status

**Release:** v0.3-mvp-release

Completed:

- N1 Evaluation
- N2 Gold Dataset
- N3 Observability
- N4 Legal Knowledge RAG
- N5 Legal Skill Layer
- N6 Demo Polish

This release packages the completed MVP capabilities without changing the public API contract, Agent feature-flag defaults, or production reasoning behavior.

## v0.4 Development Checkpoint State

Development after the v0.3 release has established the following foundations:

- Offline deterministic legal-agent, legal-retrieval, legal-reasoning,
  Citation, consistency, and Skill evaluation.
- Versioned Chinese legal knowledge with 3 official-source documents, 16
  selected verified articles, source snapshots, SHA-256 hashes, authority,
  dates, version, and effect status.
- Explicit staged legal indexing from `legal_laws_staging` to `legal_laws`,
  plus fail-closed provenance checks across document, article, vector,
  retriever, Evidence, and Citation layers.
- Legal-aware retrieval and legal Citation validation while contract retrieval
  remains scoped by `user_id + document_id` in `legal_documents`.
- Versioned scene Skill definitions, Registry, Resolver,
  `SkillWorkflowContext`, `AgentExecutionContext`, and runtime metadata adapter
  for `saas_contract_review:v1.0`, `nda_review:v1.0`, and
  `service_agreement_review:v1.0`.

Phase P3.7 activates immutable professional behavior policies for the three
existing scene Skills. The policies deterministically influence contract
retrieval topics, legal retrieval scope, allowed risk taxonomy, and
recommendation focus while preserving the existing Graph, Evidence binding,
Legal Citation provenance, Verifier, and runtime budgets.

Phase P3.8 adds an independent internal Review Mode layer with Comprehensive,
Party A, Party B, Clause Focused, and bounded Custom modes. Scene Skill and
Review Mode remain separately versioned explicit trusted inputs. Their
immutable composition can preserve or narrow Skill dimensions but cannot
expand legal scope, risk taxonomy, Evidence, Citation, or provenance controls.
At the P3.8 checkpoint, the frontend, Spring backend, public API, database,
Agent Graph, Citation Builder, and Verifier remained unchanged. Multi-turn,
minimum HITL, Evaluation Dashboard, API/UI mode selection, and real
task-progress enhancement remained future work. Deterministic fixture scores validate configuration behavior and
must not be described as production DeepSeek or legal accuracy.

Phase P3 finalizes the Professional Legal Skill Workflow across the product API
and UI: scene-specific review, Party perspective review, Clause-focused review,
structured primary risk categories, Evidence-grounded reasoning, and verified
legal citations. Focused output remains constrained by trusted Skill and Review
Mode policy, while legal claims fail closed without retrieved and verified Legal
Evidence. Validated on finite acceptance scenarios; not production-scale
reliability evidence.

## 多轮审查与作品演示

- P4 引入会话与消息持久化、风险发现账本、带预算的风险记忆，以及人工审批请求、决策和执行门禁。每次发起新的 Agent 执行，输入由当前合同、有限的历史和可用风险上下文组成。
- P5 将合同类型与审查视角暴露给用户，并在任务页展示风险、证据和信任状态。任务页可在保留 PDF 的同时围绕风险项发起内嵌追问，引用来自当前合同或可校验的法律依据。
- 审批决策记录人工意见。后续执行由用户显式发起，并由服务端检查权限和审批状态。
- 本地真实验收覆盖合成 SaaS 合同审查、两轮回复和历史恢复。内嵌追问的新版路径已有确定性测试和本地 PDF 只读验证。完整真实模型三轮验收和生产数据库验证仍待完成。
- 内嵌追问的防重复提交使用单服务实例内的保护。多实例并发、跨步骤持久化的一致性和失败恢复仍需验证。

## Known Limitations

- The verified legal dataset is intentionally small (3 documents / 16 selected articles) and is not a production legal database or an automatically updated source of current law.
- OCR is not implemented.
- The system is not prepared for commercial deployment or large-scale multi-tenant operation.
- Outputs are not formal legal advice and require professional legal review.

## 产品目标与边界

当前 MVP 目标：

- 建立合同上传、解析、索引、分析、报告和引用展示的完整闭环。
- 以真实合同 Evidence 约束模型结论，降低引用伪造和跨合同污染风险。
- 向律师和企业用户提供可直接阅读的结构化风险报告。
- 展示 Vue、Spring Boot、FastAPI、LangGraph、RAG 和 LLM 的端到端工程能力。
- 保持工程层、Agent Runtime 和 Legal Skill Layer 解耦。

当前聚焦中国商事合同问答与合同风险审查，不承诺覆盖全部法律领域。Citation 以合同原文 Evidence 为核心；完整中国法律知识 RAG、OCR、复杂多 Agent、大规模多租户和第三方商业法律数据库属于后续能力。系统不会自动形成可直接依赖的正式法律意见。

## 架构设计原则

### 工程层

- Vue 3 前端负责登录、合同工作台、上传、任务与 Agent 工作区、风险报告和 PDF Citation。
- Spring Boot 是浏览器唯一业务入口，负责 JWT、用户隔离、合同与任务生命周期、文件访问和 AI 安全代理。
- FastAPI 是内部 AI 服务，接收 Spring Boot 已校验的用户及合同上下文。
- MySQL 保存用户、合同、分析任务、会话、风险发现与审批记录。
- ChromaDB 保存合同向量及 Evidence metadata。

### AI Agent Runtime

Runtime 负责 LangGraph 状态、节点、路由、工具调用、执行轨迹、错误诊断和结果组装。Agent Core v2 将合同分析拆分为 Planner、Evidence Collector、Legal Reasoner 和 Verifier，节点通过结构化状态交换数据，并以用户和合同作用域约束检索工具。

### Legal Skill Layer

Legal Skill Layer 负责合同审查方法、领域分类、风险分析流程、检索策略、引用规范和质量门禁。Skill Definition 与 Executor 可独立注册、版本化和测试。

项目参考 [claude-for-legal-ZH](https://github.com/CSlawyer1985/claude-for-legal-ZH) 的中国法律工作流方法，但不复制其外部运行代码，也不以其架构替代本项目工程层。引入内容需要记录许可证和来源，并经过测试与法律专业复核。

## Current Implementation Status

### Frontend

已完成：

- Vue 3 + TypeScript 应用与登录。
- Dashboard 和合同 Upload。
- Task Workspace 与 Agent Workspace。
- Structured Risk Report UI。
- Evidence Citation、PDF 页码跳转和原文高亮。
- 合同搜索、分页及删除交互。

### Backend

已完成：

- Spring Boot API Gateway 和 JWT。
- User isolation。
- Document 与 AnalysisTask lifecycle。
- 原始文件访问控制。
- Secure AI proxy 与内部服务 Token。
- 用户和 document scope 安全传递。
- Document 删除生命周期编排。

### AI

已完成：

- FastAPI 和 Agent Core v2。
- LangGraph workflow。
- Contract Review Skill。
- Planner、Legal Reasoner 和 Verifier。
- DeepSeek 普通调用与 JSON 输出隔离。
- Evidence verification、安全绑定和 Structured Legal Risk Report。
- Failure observability。

### RAG

已完成：

- 合同解析、切分、Embedding 和 ChromaDB vector indexing。
- `user_id + document_id` scoped retrieval。
- PDF page、chunk index、filename 和 quote 等 Citation metadata。
- 单合同 Evidence 隔离。
- 删除后的向量 scope 复查。

## Current MVP Architecture

```mermaid
flowchart TD
    U[Browser] --> F[Vue 3 Frontend]
    F -->|JWT / HTTP| B[Spring Boot Backend]
    B --> M[(MySQL)]
    B --> FS[(Document Storage)]
    B -->|X-Service-Token + X-User-Id| A[FastAPI AI Service]
    A --> G[LangGraph Agent Core v2]
    G --> S[Contract Review Skill]
    G --> C[(ChromaDB)]
    G --> D[DeepSeek API]
    A -->|LegalRiskReport + Evidence| B
    B --> F
    F --> P[PDF Citation / Highlight]
```

| 组件 | 当前职责 |
| --- | --- |
| Frontend | 登录、合同管理、上传、任务轮询、Agent 交互、风险报告、Citation 与 PDF 定位 |
| Backend | JWT、ownership、业务数据、任务状态、文件生命周期和 AI 安全代理 |
| AI Service | 文档处理、向量索引、合同检索、LangGraph、Skill 和 Evidence 验证 |
| MySQL | 用户、Document、AnalysisTask 等业务事实 |
| ChromaDB | 带用户和合同作用域的 chunks 与 Evidence metadata |
| DeepSeek | 受 Prompt、JSON Schema 和 Evidence 上下文约束的规划、推理与验证 |

浏览器不直接访问 AI Service、DeepSeek 或 ChromaDB。Spring Boot 验证用户身份和 Document ownership 后，通过内部认证传递可信 `X-User-Id`；合同审查必须同时传递当前向量 `document_id`，禁止退化为检索同一用户的全部合同。

## Agent、RAG 与 Citation 原则

- **证据先于结论：** 未进入 Evidence 集合的合同内容不能作为确定事实引用。
- **合同级隔离：** 审查检索必须同时满足当前 `user_id` 和 `document_id`。
- **程序绑定引用：** Retriever 产生真实 Evidence，模型只返回 Evidence ID，由程序绑定 filename、page、chunk 和 quote。
- **模型不可控制来源：** 模型不得覆盖 `document_id`、filename、page、chunk、quote 或 sources。
- **安全降级：** 当前合同没有 Evidence 时返回空证据报告，不得跨合同 fallback。
- **真实定位：** 页码来自解析 metadata；缺失时明确不可用，禁止推测。
- **引用分层：** 风险项的 `ContractEvidence[]` 与报告级 sources 分开表达。
- **删除一致性：** 向量删除后使用同一 scope 复查；仍有 chunks 时 Backend 不继续删除业务记录。
- **可观测且不泄密：** 记录失败节点和安全诊断字段，不记录完整合同、完整模型响应或密钥。
- **法律依据：** 后续法律知识库必须权威、可核验并保留版本及效力状态；模型固有知识不视为法律依据。
- **人工复核：** 高风险、重大金额、争议解决和时效结论必须提示专业复核。

## MVP Validation Result

已完成：

1. **M1 Demo Stability**：稳定启动、环境预检、DIRECT 网络模式和真实 Agent 演示验证。
2. **M2 Product UI**：合同工作台、任务与 Agent 工作区、风险报告和 Citation/PDF 产品化展示。
3. **M2.1 Document Delete Lifecycle**：ownership、AI 向量删除、任务与 Document 删除、文件清理及孤儿 chunk 防护验证。
4. **M3 Agent Demo**：Browser → Backend → AI Service → LangGraph → DeepSeek → Risk Report → Citation → PDF Highlight 完整链路验证。

验证结果包括 Agent Core v2 和 DeepSeek 真实调用成功、Evidence Binding 保留真实来源、Citation 跳转和高亮成功、同用户多合同保持 document scope 隔离，以及删除流程未影响其他合同且没有残留 scoped chunks。

## Current Evaluation Status

已完成 Phase N1 基础能力：

- Evaluation Framework：独立调用现有 Agent HTTP API，不改变生产执行路径。
- Case Schema：使用简单 JSON 描述问题、风险分类、期望页码和必需关键词。
- Metric Definition：确定性的 Risk Detection、Citation 和 Structure 三项 `0/1` 指标。
- Report Generation：聚合 Case 结果并生成 JSON 报告。
- Mock Testing：测试不调用真实 DeepSeek，也不依赖生产合同数据。

N1 是面向基础回归和作品展示的黑盒评测层。更完整的 Gold Evidence、法律质量评审、运行方差和可靠性指标仍按后续路线演进。

Phase N2.1 Dataset 状态：

- 已定义统一 Gold Case JSON Schema。
- 已建立付款、自动续期、违约责任、验收和解除终止五类 sample-only Case。
- 已建立 Contract Registry 和人工绑定生命周期；未绑定模板的合同 ID 保持 `null`。
- Dataset 校验测试为自动 Runner 提供稳定数据基础。

Phase N2.2 Real Agent Evaluation 状态：

- Runner 通过现有 Backend JWT Agent 代理观察生产输出，不复制 Agent 调用逻辑。
- 仅允许 `citation_v1_gold_contract.pdf`、Database Document 18、指定 Vector Document 和 User 1。
- JWT 仅从 `EVALUATION_JWT_TOKEN` 读取，缺失或越界时在请求前安全失败。
- 报告包含 run ID、时间、固定合同、Case 得分和通过/失败汇总。

Phase N2.3 Real Gold Dataset 状态：

- Registry 已登记首个经过真实 Demo 验证的 Gold Contract：`citation_v1_gold_contract.pdf`。
- 已建立付款、自动续期、违约责任三个 Real Gold Case，期望页分别为 2、3、4。
- Schema 以可选字段兼容旧 Case，并支持 `expected_keywords` 与 `expected_risk_categories`。
- 已增加严格确定性的 Evidence Page Match 与 Evidence Keyword Match，不使用 LLM Judge、Embedding 或模糊匹配。
- 生产 Agent、Prompt、Retriever、模型配置和 Feature Flag 均未改变。

## Current Reliability Status

Phase N3.1 Agent Execution Trace 已完成：

- 每次 Agent Core 运行生成内部 `AgentRunTrace` 和唯一 `run_id`。
- Planner、LegalReasoner、Verifier 记录节点状态、UTC 时间和耗时。
- 失败节点只记录 `LLM_ERROR`、`TIMEOUT`、`RETRIEVAL_ERROR`、`VALIDATION_ERROR` 或 `UNKNOWN`。
- Trace 保存在有界进程内存并输出安全结构化日志。
- Trace 不进入 AgentState、LegalRiskReport、AgentSkillChatResponse 或浏览器返回结构。
- Trace 不保存用户问题、Prompt、合同正文、Evidence quote、模型响应、JWT、Token 或 API Key。
- 原有节点执行顺序、异常传播和 Agent 输出保持不变。

Phase N3.2 LLM Metrics & Cost Tracking 已完成：

- LLM 指标覆盖 Planner、LegalReasoner 和 Verifier，且不修改节点执行逻辑。
- `LLMCallMetric` 仅保存 run、node、model、duration、provider usage、success 和安全错误分类。
- `AgentRunMetrics` 聚合调用数、provider token、LLM 调用耗时和可选成本估算。
- Token 只读取 DeepSeek/OpenAI 风格 `response.usage`；缺失时为 `null`，禁止自行估算。
- 成本费率通过 `ModelCostCalculator` 显式配置；没有模型价格配置时为 `null`。
- Evaluation 报告支持可选 `runtime_metrics`，旧评分字段和评分规则保持不变。
- Prompt、Retriever、Vector Store、Feature Flag 和 Agent API schema 均未改变。


Phase N3.3 Unified Agent Benchmark Report 已完成：

- Evaluation 将 Risk、Citation、Structure、Evidence Page 和 Evidence Keyword 得分与 Trace、LLM usage、成本估算聚合为统一 Case Benchmark。
- CLI 新增 `--report-mode benchmark`；默认 `score` 模式和 `latest.json` 保持兼容，Benchmark 单独写入 `latest_benchmark.json`。
- Runtime 失败时保留质量指标并明确标记失败；缺失 Trace、token 或成本时字段保持 `null`。
- Benchmark 只保存 ID、score、status、duration、token count 和 cost，不保存问题、Prompt、合同正文、Evidence quote、模型响应或凭据。
- 该能力仅扩展 Evaluation/Observability 聚合，不改变 Agent 行为或 API schema。
## Current Legal Knowledge Status

Phase N4.1 Legal Knowledge Base Foundation 已完成：

- 已建立独立的 `LegalArticle` 数据模型、JSON Schema、Dataset Registry、Loader 和严格 Validator。
- 已提供 3 条 `sample_only` 民法典合同编示例，用于验证合同履行、合同解除和违约责任的数据结构。
- 校验覆盖必填字段、严格类型、状态枚举、非空条文、ISO 日期、重复 Article ID 和 Registry 路径边界。
- 法律知识数据不包含用户合同、生产 Document ID、Prompt、模型输出或凭据，也不自动连接或下载外部法律数据。
- 示例文本不是完整法律语料；进入真实检索和产品使用前必须对照权威现行来源进行人工法律核验。



Phase N4.2 Legal Knowledge Vector Index + Retriever Foundation 已完成：

- 已建立固定 collection `legal_laws` 的独立 `LegalVectorStore`，默认使用 `./data/legal_chroma`，与合同 `legal_documents` 隔离。
- Indexer 使用稳定 Article ID 和 Chroma upsert，重复初始化不会增加重复向量。
- 初始化脚本读取本地 Registry，并通过依赖注入复用现有 `get_embedding_model()`；未创建新的 Embedding provider 或修改生产 Embedding 配置。
- `LegalRetriever` 返回结构化 Article result 和余弦相似度分数，支持 `category`、`status` 基础 metadata filter。
- 法律向量 metadata 仅包含 Article ID、法律名称、条文编号、类别、状态、生效日期和来源，不包含用户或合同作用域字段。
- N4.3 已将 Legal Retriever 接入 Agent Core v2：合同 Evidence 与 Legal Evidence 独立检索、分开编号并在内部合并。
- Reasoner 仅可通过 L 编号引用检索到的法律依据；Verifier 对法律 Evidence ID 和支持性进行 fail-closed 校验。
- 法律检索异常时降级到既有合同证据流程，不查询或回退到合同 collection；公开 Agent API 和 LegalRiskReport schema 保持不变。
- 报告级 sources 支持独立的 legal Citation metadata；合同 Citation 结构和 ContractEvidence 程序绑定保持兼容。
- N4.2 当时使用 sample-only 语料。后续版本引入经来源校验的有限条文和法律引用展示，语料范围见上方 v0.4 检查点。

Phase N4.4 Legal Citation Generation and Evidence Binding 已完成：

- 已增加内部 LegalCitation 模型和确定性 Citation Builder；Citation metadata 只能复制自 LegalEvidenceEntry。
- Citation Validator 对 evidence ID、article ID、法律名称、条号、状态、生效日期和来源做严格一致性校验，不自动修复。
- 每个 VerifiedRiskIssue 通过 RiskEvidenceBinding 分开保存合同 E 编号与法律 L 编号。
- 普通合同事实风险允许仅绑定合同 Evidence；明确法律判断缺少 Legal Citation 时继续 fail closed。
- Report Adapter 在输出前重新校验内部 Citation，合同 sources 保留旧字段并增加 type=contract 判别字段，法律 sources 仅输出身份与来源 metadata，不输出法律全文。
- LegalRiskReport、ContractEvidence、Agent API、Contract Retriever、collection 和 Feature Flag 默认值均未改变。

## Current Legal Skill Layer Status

Phase N5.1 Legal Skill Layer Foundation 已完成：

- 已创建独立的 legal_skills 声明式配置包，与现有生产 app/skill 和 Agent Core Runtime 解耦。
- LegalSkill 纯数据模型包含 ID、分类、版本、状态、风险维度、分析步骤、证据需求和输出 Schema。
- Loader 与 Validator 严格拒绝缺失字段、非法版本/状态、错误证据类型、无效输出 Schema 和敏感运行时字段，不自动修复。
- 独立 Registry 支持加载、查询和确定性列举 Skill metadata，并拒绝重复 skill_id。
- 已提供付款、续约和违约三个 sample_only 模板；模板不包含法条、合同文本、客户数据或可执行法律规则。
- 当前 Framework 未接入 Planner、Reasoner、Verifier、Graph、Runner、生产 Skill Executor 或 Evaluation。
- 未来 Skill 将提供经专业审核和 Evaluation 验证的审查工作流，但必须经过独立显式集成阶段才能影响 Agent Runtime。

Phase N5.2 Contract Review Skill Execution Framework 已完成：

- 已建立独立 BaseSkillExecutor 与 LegalSkillExecutionService，不依赖 LLM、数据库、Retriever 或生产 app/skill。
- SkillExecutionContext 只接收 LegalSkill、合同 Evidence Fragment 和法律 Evidence Fragment，不包含用户、认证或 Prompt 数据。
- SkillResult 提供 skill_id、风险信号、required evidence、确定性覆盖率和执行状态。
- 已实现 payment、renewal、breach 三个基础 Executor，仅进行简单审查信号识别，不形成复杂法律结论。
- Base Executor 强制所有风险 Evidence ID 必须来自输入 Context，禁止生成新的 E/L ID；空合同 Evidence 明确失败。
- LegalSkillRegistry 将 metadata 与 Executor class mapping 分开管理，JSON Skill 不保存 Python 类路径。
- 当前执行层仍未接入 Planner、Reasoner、Verifier、Graph、Runner、Agent API 或生产任务流程；Agent integration 延后至 N5.3。

## Future Development Roadmap

### 1. Evaluation

- 扩展 Gold Case、风险匹配和 Citation Integrity 指标。
- 建立 Legacy 与 Agent Core v2 同口径基准。
- 增加重复运行方差和回归门禁。

### 2. Reliability（Phase N3）

- 增强 bounded transport retry、超时和请求预算。
- 完善失败恢复、任务重试、幂等和运行监控。
- 建立 Prompt/Evidence size、成本和延迟观测。

### 3. Legal Knowledge RAG

- 建设权威、可核验、可追踪效力状态的中国法律知识库。
- 分离合同事实 Evidence 与法律依据 Evidence。
- 增加法律检索、版本核验和引用评估。

### 4. Legal Skill Layer

- 扩展经过评估的合同审查和法律问答技能。
- 建立 Skill 版本、专业审核、来源归属和质量门禁。

### 5. Productization

- 支持结构化报告导出和审计记录。
- 完善 Docker、配置管理、可观测性和生产部署。
- 逐步增加 OCR、异步任务、流式体验、租户化和第三方权威数据源。


Phase N5.3 Skill Agent Integration + Risk Evaluation 已完成：

- Agent Core 内部图新增确定性 Skill Selection 与 Skill Execution 节点，支持 payment、renewal、breach 三个基础 Skill。
- AgentState 内部保存 selected_skill、skill_result 和经 Evidence 校验的 Skill 风险信号；这些字段不进入公开 API。
- Risk Evaluation Adapter 只绑定 State 中已有 E/L Evidence，验证当前合同 scope，并拒绝未知或无 Evidence 的风险。
- Skill 输出不替代 LegalReasoner 或 Verifier 的最终裁决，既有 retry、异常传播、Trace、Prompt、Retriever、Citation Builder 和 Feature Flag 保持不变。
- N5.3 测试使用本地确定性数据，不调用 DeepSeek。


Phase N5.4 Skill Evaluation Benchmark 已完成：

- 已建立 payment、renewal、breach 三个 sample-only Skill Gold Case 与最小 synthetic Evidence fixture。
- 离线 Evaluator 复用 N5.3 确定性 Skill Selection 与 N5.2 Execution Service，计算选择准确率、风险识别、Evidence Binding 和综合得分。
- --report-mode skill 独立生成 latest_skill.json，不需要 JWT、Backend、Agent API 或 DeepSeek。
- 报告仅保存 Case/Skill ID 和得分，不保存 fixture quote、用户问题、合同正文或凭据。
