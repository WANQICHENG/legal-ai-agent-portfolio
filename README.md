# Legal AI Agent · 商事合同审查助手

面向中国商事合同的审查原型。上传合同后，系统会生成结构化风险报告，将有证据支持的风险关联到合同原文。用户可以从风险项跳转到 PDF 对应页并高亮原文，也可以在报告页继续追问。

[快速开始](#快速开始) · [演示流程](#演示流程) · [工程设计](./PROJECT_CONTEXT.md) · [评估说明](./evaluation/README.md)

> 项目用于学习、工程验证和辅助分析。合同审查结果需由法律专业人员复核。

## 功能概览

| 功能 | 实现 |
| --- | --- |
| 合同管理 | 支持 PDF、TXT 上传、解析、向量索引、任务查询和合同删除。 |
| 专业审查 | 支持 SaaS、保密协议和服务协议，可选择综合审查、甲方或乙方视角及条款聚焦。 |
| 风险报告 | 按风险类别展示发现、建议与证据。合同原文和法规依据分路检索，程序校验引用并绑定来源。 |
| 原文追溯 | 支持从证据定位 PDF 页码和文本片段。界面会标明无法定位或缺少验证的引用。 |
| 多轮追问 | 支持在报告页围绕已选风险追问，后端保存会话历史，并为后续请求提供有限的风险上下文。 |
| 人工复核 | 保存审批请求和人工决策，并在后续执行前校验权限与审批状态。 |
| 评估与诊断 | 提供风险、引用、检索、审查技能与多轮会话的评估，以及节点耗时、模型用量和错误分类。 |

当前版本标签为 `v0.3-mvp-release`。后续开发加入了专业审查工作流、法律知识索引、多轮追问和人工审批。各阶段的设计与验收见[项目上下文](./PROJECT_CONTEXT.md)。

## 演示流程

1. 登录后上传仓库中的[合成 SaaS 合同 PDF](./evaluation/datasets/scene_skills/runtime_fixtures/synthetic_saas_agreement.pdf)，选择 SaaS 合同与综合审查。
2. 等待分析完成，打开风险报告。展开一项风险并点击可用的合同证据，查看 PDF 原文位置和高亮片段。
3. 在报告页选中一项风险并发起追问，随后刷新页面查看会话历史。

[演示指南](./docs/demo/DEMO_GUIDE.md)记录了页面操作。[演示验收记录](./docs/demo/DEMO_ACCEPTANCE.md)提供了验收模板。

## 系统架构

```mermaid
flowchart LR
    U["浏览器"] --> F["Vue 3 前端"]
    F -->|JWT 业务请求| B["Spring Boot 后端"]
    B --> M[("MySQL")]
    B --> FS[("合同文件存储")]
    B -->|内部服务认证| A["FastAPI 智能体服务"]
    A --> G["LangGraph 审查流程"]
    G --> C[("ChromaDB 合同与法规索引")]
    G --> D["DeepSeek 模型接口"]
```

| 模块 | 技术与职责 |
| --- | --- |
| 前端 | Vue 3、TypeScript、Vite、Vue Router、Pinia、Axios、Element Plus、PDF.js。负责上传、任务、报告、审批和 PDF 查看。 |
| 后端 | Java 21、Spring Boot 3、Spring Security、JWT、MyBatis-Plus、MySQL。负责身份认证、合同归属检查、业务数据和内部服务代理。 |
| 智能体服务 | Python、FastAPI、LangChain、LangGraph、ChromaDB。负责解析、索引、双路检索、审查推理、证据校验和模型调用。 |

### 项目结构

```text
legal-ai-agent/
├── frontend/           # Web 前端
├── backend/            # 业务接口、认证、存储与数据库脚本
├── ai-service/         # 智能体、合同检索、法规知识和审查技能
├── evaluation/         # 评估程序、样例与报告
├── tests/              # 仓库级评估回归
├── docs/               # 架构、演示、验收与阶段文档
├── deploy/             # 部署编排占位
└── PROJECT_CONTEXT.md  # 工程设计与开发记录
```

## 快速开始

准备 Java 21、Maven、MySQL 8、Python 3.11+ 和 Node.js 20.19+。下面的命令适用于 Bash，数据库示例使用新建的本机 `legal_ai` 库。

### 1. 初始化数据库

在仓库根目录用有建库和建表权限的本地账号执行。应用账号需要对该库有读写权限。

```bash
mysql -u root -p -e 'CREATE DATABASE IF NOT EXISTS legal_ai CHARACTER SET utf8mb4'
cat docs/sql/users.sql backend/src/main/resources/db/{document_schema,analysis_task_schema,conversation_schema,finding_ledger_schema,approval_schema}.sql |
  mysql -u root -p legal_ai
```

旧库缺少 `documents.storage_key` 时，先核对表结构，再使用[旧库迁移脚本](./backend/src/main/resources/db/document_storage_migration.sql)。

### 2. 启动智能体服务

```bash
cd ai-service
python3 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
cp -n .env.example .env
```

在 `.env` 中配置 `SERVICE_TOKEN`，并将 `AGENT_CORE_V2_ENABLED` 设为 `true`。实际审查需要可用的 `DEEPSEEK_API_KEY` 和模型配置。演示请选择可发送给模型服务的合成合同。首次生成向量时，ChromaDB 可能需要下载默认嵌入模型。

如需演示法规检索，在同一目录初始化本地法规索引：

```bash
python -m legal_knowledge.ingestion --validate-only
python -m legal_knowledge.ingestion --build-index --manifest ./data/legal-index-manifest.json
python -m legal_knowledge.ingestion --publish-index --manifest ./data/legal-index-manifest.json
```

启动服务：

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 3. 启动业务后端

在新终端从仓库根目录执行：

```bash
cd backend
cp -n .env.example .env.local
```

在 `.env.local` 中填写本机数据库账号和密码。通过 `openssl rand -hex 32` 生成随机 `JWT_SECRET`，并将 `AI_SERVICE_TOKEN` 配置为与智能体服务的 `SERVICE_TOKEN` 相同。示例配置将后端绑定到 `127.0.0.1`。

```bash
./run-local.sh
```

新库可向本机 `POST http://localhost:8080/api/users` 发送包含 `username`、`password` 和 `email` 的 JSON，创建本地演示账号。

### 4. 启动前端

在第三个终端从仓库根目录执行：

```bash
cd frontend
npm ci
npm run dev
```

浏览器打开 `http://localhost:5173`。Vite 会将 `/api` 请求转发到本机后端。启动步骤面向本地开发，`deploy/` 中的 Compose 文件目前为占位配置。

## 测试与评估

| 范围 | 本地命令 |
| --- | --- |
| 前端类型检查与构建 | 在 `frontend/` 运行 `npm run build` |
| 业务后端 | 在 `backend/` 运行 `mvn test` |
| 智能体服务 | 在 `ai-service/` 的虚拟环境安装 `pytest` 后运行 `python -m pytest` |
| 仓库级评估回归 | 在仓库根目录用已安装 `pytest` 的 Python 运行 `python -m pytest tests/evaluation` |

在仓库根目录可运行以下离线评估，结果写入 `evaluation/reports/`：

```bash
python evaluation/scripts/run_evaluation.py --report-mode skill
python evaluation/scripts/run_evaluation.py --report-mode multi-turn
```

评估框架还支持风险检测、引用页码和关键字、报告结构、法规检索及基准报告。基准可附带节点耗时、模型用量和按配置估算的成本。样例和运行方式见[评估说明](./evaluation/README.md)。

## 验收范围

- 本地记录覆盖合成 SaaS 合同的真实模型审查、两轮会话和刷新后恢复历史。 [真实多轮验收](./docs/reports/P5_9A_DEMO_UI_RESTYLE_REAL_MULTITURN_FIX.md)
- 新版内嵌追问已有确定性浏览器回归，以及对本地既有任务的 PDF 定位验证。真实模型三轮追问、人工审批后继续执行和生产数据库验证仍待完成。 [内嵌追问记录](./docs/reports/P5_10_INLINE_MULTI_TURN_LEGAL_CHAT_ORIGINAL_CONTRACT_RESTORE.md) · [生产验证记录](./docs/reports/P4_8_PRODUCTION_MULTI_TURN_VALIDATION.md)

## 文档与来源

- [项目上下文](./PROJECT_CONTEXT.md)记录数据边界、工作流、可观测性和后续路线。
- [阶段报告](./docs/reports/)保留产品与工程验收过程。
- [第三方审查技能来源](./ai-service/app/skill_definitions/claude_for_legal_zh/SOURCE.md)记录引入范围、署名、修改和许可证。
