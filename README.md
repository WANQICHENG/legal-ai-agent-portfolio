# legal-ai-agent

一个面向中国法律场景的合同 AI Agent 项目，用于学习、作品展示，并为未来商业扩展建立工程基础。

项目计划实现一条真实可运行的主链路：用户上传合同，系统解析并建立索引；用户围绕合同提问；Agent 判断任务，检索合同内容和中国法律知识；最后基于证据生成包含引用、风险分析和建议的回答。

> **当前状态：架构初始化。** 仓库目前只有项目文档，尚未创建应用代码、服务目录、数据库结构或 Docker 配置，因此暂不提供启动、构建和 API 调用命令。

> **免责声明：** 本项目输出仅供学习、研究和辅助分析，不构成正式法律意见，不能替代执业律师。真实业务中的法律依据、材料完整性、适用范围和时效均需专业人员复核。

## 核心价值

- 不把通用聊天包装成法律产品，而是建立合同解析、Agent 编排、双路 RAG 和引用校验的完整链路。
- 将业务系统、AI 运行时和法律专业方法分层，便于独立开发、测试和演进。
- 以合同原文和经核验的中国法律知识为证据，明确表达答案边界。
- 同时展示 Vue、Spring Boot、FastAPI、LangGraph、RAG 和 Docker 的端到端工程实践。

详细的产品边界、设计原则和阶段规划参见 [PROJECT_CONTEXT.md](./PROJECT_CONTEXT.md)。

## 用户主流程

```text
注册与登录
    ↓
上传文本型 PDF / DOCX 合同
    ↓
合同解析、切分与向量索引
    ↓
围绕指定合同提问
    ↓
Agent 识别任务并改写检索问题
    ↓
检索合同证据 + 检索中国法律知识
    ↓
Rerank、证据检查与答案生成
    ↓
返回回答、风险、建议和可定位引用
```

## 架构概览

系统划分为三个边界清晰的层次：

1. **工程层（自主实现）**：Vue、Spring Boot、FastAPI、MySQL、Redis、JWT、文件处理和 Docker 部署。
2. **AI Agent Runtime（自主实现）**：LangGraph Agent State、节点、路由、工具调用、检索编排、重试和结构化结果。
3. **Legal Skill Layer（参考并自主沉淀）**：合同审查方法、法律领域分类、风险分析、法律检索策略、引用规则和质量门禁。

```mermaid
flowchart LR
    F[Vue 3 前端] -->|JWT / HTTP| B[Spring Boot 业务后端]
    B --> DB[(MySQL)]
    B --> RC[(Redis)]
    B -->|内部调用| AI[FastAPI / LangGraph]
    AI --> VD[(ChromaDB)]
    AI --> DS[DeepSeek API]
    AI --> LS[Legal Skill Layer]
```

Spring Boot 是前端的唯一业务 API 入口，负责认证、权限和核心业务数据。FastAPI 是内部 AI 服务，负责文档处理、RAG 和 Agent 执行；前端不会直接访问模型或向量数据库。

## 技术栈与职责

| 范围 | 技术 | 计划职责 |
| --- | --- | --- |
| Frontend | Vue 3 | 登录、合同管理、问答、风险和引用展示 |
| Backend | Spring Boot 3、Java 21、MyBatis-Plus | JWT 鉴权、用户隔离、业务 API、合同和会话数据、AI 服务编排 |
| AI Service | Python、FastAPI、LangChain、LangGraph | 文档处理、Embedding、Retriever、Reranker、Agent Runtime、结构化生成 |
| LLM | DeepSeek API | 意图识别、问题改写和基于证据的答案生成 |
| Business Data | MySQL | 用户、合同元数据、任务、会话、问答和风险记录 |
| Cache / State | Redis | 缓存、限流辅助、幂等控制和短期任务状态 |
| Vector Database | ChromaDB | 合同文本和中国法律知识的向量索引 |
| Deployment | Docker | 本地开发与后续部署编排 |

## MVP 范围

### 计划支持

- 用户注册、登录、JWT 认证和用户级数据隔离。
- 文本型 PDF、DOCX 商事合同上传与解析。
- 合同切分、Embedding 和 ChromaDB 索引。
- 围绕指定合同的多轮问答记录。
- 合同内容与中国法律知识的双路检索。
- Retriever、Reranker 和证据充分性检查。
- 普通 HTTP 问答响应。
- 包含合同条款、法律依据、风险项和建议的结构化回答。
- 证据不足、来源冲突或法律效力不明时的明确降级。

未来 AI 服务的问答结果至少包含以下概念字段，真实接口将在实现阶段另行设计：

- `answer`：基于现有证据的回答。
- `riskItems`：与证据关联的结构化风险及建议。
- `citations`：区分合同条款和法律依据的可追溯引用。
- `evidenceStatus`：证据充分、部分充分、冲突或不足等状态。

### MVP 暂不支持

- 扫描件和图片合同 OCR。
- SSE 或 WebSocket 流式回答。
- 自动生成可直接依赖的正式法律意见。
- 元典、北大法宝等第三方商业法律数据库集成。
- 覆盖所有中国法律业务领域。
- 复杂多 Agent 协作和大规模商业多租户运维。

## RAG 与引用原则

- 合同知识库与法律知识库物理或逻辑分离，合同检索强制使用用户和合同标识过滤。
- MVP 法律库由经核验的现行法条和司法解释构成，保留来源、发布与施行日期、效力状态和原文位置。
- Embedding 用于召回，Reranker 用于重排，生成模型只能基于进入证据集的材料形成确定性结论。
- 合同引用定位到文件版本、页码、条款或段落；法律引用包含法规名称、条文和效力信息。
- 模型固有知识不视为已核验法律依据；没有可靠证据时必须声明限制，禁止虚构法条或条款编号。

## 规划中的项目结构

以下结构是后续工程初始化目标，**当前尚未创建这些目录**：

```text
legal-ai-agent/
├── frontend/          # Vue 3 Web 应用
├── backend/           # Spring Boot 业务与安全主服务
├── ai-service/        # FastAPI、LangChain、LangGraph 和 RAG
├── deploy/            # Docker 与环境编排配置
├── docs/              # 架构、接口、数据和评估文档
├── PROJECT_CONTEXT.md # 项目上下文与架构基线
└── README.md           # 项目入口说明
```

## 开发路线图

1. **文档与工程骨架**：确定架构约定，创建三端工程和本地 Docker 基础环境。
2. **业务基础能力**：实现认证、数据隔离、合同上传、任务状态和会话模型。
3. **合同解析与向量化**：完成 PDF/DOCX 解析、切分、Embedding 和 ChromaDB。
4. **合同问答 Agent**：完成 LangGraph 基础流程、合同证据检索和合同引用。
5. **中国法律知识 RAG**：建设小型权威语料，完成双路检索、效力信息和法律引用。
6. **合同审查与评估**：加入 Legal Skill、结构化风险报告和质量评测。
7. **扩展能力**：逐步加入 OCR、SSE、第三方数据源、监控、审计和商业化能力。

## 法律专业能力参考

项目参考 [claude-for-legal-ZH](https://github.com/CSlawyer1985/claude-for-legal-ZH) 的中国法律工作流和专业方法，主要关注合同审查流程、风险评价、递进检索、来源分层、引用规范和法律时效核验。

该参考项目不是 `legal-ai-agent` 的完整应用，也不会替代本项目自主实现的 Vue、Spring Boot、FastAPI、LangGraph Runtime、数据库、认证和部署体系。引入具体参考内容前将检查许可证与归属要求，并将适用方法转化为可验证、可版本化的本项目 Legal Skill。

## 当前仓库内容

```text
legal-ai-agent/
├── PROJECT_CONTEXT.md
└── README.md
```

下一步将从工程骨架和开发环境约定开始；在相关实现存在之前，本 README 不提供不可执行的安装或启动说明。
