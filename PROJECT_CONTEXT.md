# legal-ai-agent 项目上下文

## 项目介绍

`legal-ai-agent` 是一个面向中国商事合同场景的 Legal AI Agent MVP，兼顾学习、作品展示和真实产品验证，并为未来商业扩展保留清晰边界。

当前主链路为：用户登录并上传合同，系统解析文档并建立合同级向量索引；用户发起合同分析或围绕指定合同提问；LangGraph Agent 规划任务、检索证据、执行法律推理和验证；系统最终返回结构化风险报告、Evidence Citation，并支持定位和高亮 PDF 原文。

> 本系统输出仅用于学习、研究和辅助分析，不构成正式法律意见，不能替代执业律师。真实交易、诉讼、重大权益和时效事项必须由法律专业人员复核。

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
- MySQL 保存用户、合同和分析任务等业务事实。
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
