# Evaluation System

本目录保存 Phase N1 黑盒评分、Phase N2.1 标准化 Gold Dataset 和 Phase N2.2 Real Agent Runner。真实运行通过现有 Spring Boot JWT 代理，并由 Backend 复用内部 `POST /agent/skill/chat`；评测层不复制 Planner、Reasoner、Verifier、Retriever 或 Prompt，也不改变线上 Agent 行为。

## 目录

```text
evaluation/
├── datasets/
│   ├── contracts/       # 未绑定模板与已验证 Real Gold Contract Registry
│   └── cases/           # Phase N2.1 sample + Phase N2.3 Real Gold Case
├── schemas/             # Gold Case JSON Schema
├── examples/            # Phase N1 sample only 案例
├── reports/             # Runner 输出
├── scripts/             # N1 命令行入口
├── models.py            # N1 Case 解析与校验
├── scoring.py           # N1 确定性 0/1 指标
├── reporting.py         # 聚合与 JSON 报告
└── runner.py            # 现有 Agent HTTP 调用编排
```

## Phase N1 Runner

N1 Runner 使用简单 Case 格式，通过 Mock 测试验证 Risk Detection、Citation 和 Structure 评分。它不使用 LLM Judge、Embedding 或模糊匹配。

```json
{
  "case_id": "payment-risk-001",
  "contract_file": "contract_xxx.pdf",
  "question": "请分析合同付款期限风险",
  "expected": {
    "risk_categories": ["payment"],
    "expected_pages": [2],
    "required_keywords": ["付款期限"]
  }
}
```

真实运行还需要在 N1 Runtime Case 中填写授权测试环境对应的 `document_id` 和 `user_id`。Runner 不会上传合同或推断用户身份。

### N1 Metrics

- **Risk Detection Score**：所有期望风险分类都能在 Agent issues 中确定性匹配时为 `1`。
- **Citation Score**：Evidence 包含有效 `page`、`quote` 和 `document_id`，并覆盖全部期望页码时为 `1`。
- **Structure Score**：存在 `risk_level`、非空 `issues`，且每个 issue 都具有数组类型的 `evidence` 时为 `1`。

### N1 运行

服务 Token 只通过环境变量传递，不写入 Case 或命令行参数：

```bash
export AI_SERVICE_TOKEN='<local service token>'
python evaluation/scripts/run_evaluation.py /path/to/n1-runtime-cases
```

默认报告写入 `evaluation/reports/latest.json`。

## Phase N2.1 Dataset

N2.1 建立五类合同风险 Gold Case：

- 付款风险。
- 自动续期风险。
- 违约责任风险。
- 验收风险。
- 解除终止风险。

统一 Schema 位于 `evaluation/schemas/gold_case_schema.json`。Case 生命周期为：

```text
Unbound template
  → 授权并脱敏的测试合同
  → 正常文档摄取
  → 记录测试环境 ID
  → 人工核验页码、Evidence 和风险标签
  → Reviewed Gold Case
  → Phase N2.2 自动评测
```

### 合同绑定规则

- `document_id` 只能来自授权测试环境的业务 Document 记录。
- `vector_document_id` 只能来自同一合同的正常向量摄取。
- 未完成授权和人工核验时，两类 ID 必须为 `null`。
- 未核验 PDF 原文前，`expected_pages` 必须为空。
- 不得编造 ID、猜测页码或复制生产合同数据。

五个 N2.1 Case 是 sample-only Gold annotations，不包含真实合同文本、生产 ID 或凭据。Registry 同时保留未绑定模板，并从 N2.3 起登记经过授权和真实 Demo 验证的 Gold Contract。

N2.1 只建设数据层；这些 Case 将由 Phase N2.2 Runner 适配，不应直接传给 N1 Runner。

## Phase N2.2 Real Agent Evaluation

N2.2 使用现有 Spring Boot 安全代理：

```text
Evaluation Case
  → POST /api/documents/18/agent
  → Spring Boot JWT ownership check
  → Existing internal /agent/skill/chat
  → LegalRiskReport
  → Existing deterministic scoring
  → evaluation/reports/latest.json
```

固定授权范围：

- filename：`citation_v1_gold_contract.pdf`
- Database Document ID：`18`
- Vector Document ID：`a48e95df-8db3-458c-a2eb-87b6458f0801`
- User：`1`
- Cases：`payment-risk-gold-001`、`renewal-risk-gold-001`、`breach-risk-gold-001`

Runner 不自动发现合同，不执行 acceptance/termination Case，也不接受其他 Document binding。JWT 只从 `EVALUATION_JWT_TOKEN` 读取；缺失时返回 `Missing evaluation authentication token`，不会生成假 Token。

```bash
export EVALUATION_JWT_TOKEN='<manually supplied test JWT>'
python evaluation/scripts/run_evaluation.py
```

默认 Backend 地址为 `http://127.0.0.1:8080`，报告写入 `evaluation/reports/latest.json`。只有三个 Agent 调用和评分全部成功后才写报告；失败响应不会生成部分或伪造结果。测试使用 Mock response 和拦截 transport，不调用真实 DeepSeek。

## Phase N2.3 Real Gold Contract Dataset

N2.3 将首个已验证 Demo 合同 `citation_v1_gold_contract.pdf` 登记为 Real Gold Contract，并新增三个绑定 Case：

- 付款期限风险：期望 Evidence page 2。
- 自动续期风险：期望 Evidence page 3。
- 违约责任风险：期望 Evidence page 4。

Case 使用固定授权的 Database Document ID 18、Vector Document ID `a48e95df-8db3-458c-a2eb-87b6458f0801` 和 User 1，仅存在于 Evaluation 数据与 allowlist 中，不写入生产 Agent。Schema 新增可选的 `expected_keywords` 和 `expected_risk_categories`，不会破坏 N1/N2.1 Case。

新增的 **Evidence Page Match Score** 要求全部期望页均出现在结构有效的 Evidence 中；**Evidence Keyword Match Score** 要求全部期望关键词逐字出现在 issue risk 文本或 Evidence quote 中。两者都是严格的 `0/1` 确定性指标，不使用 LLM Judge、Embedding、模糊匹配或网络调用。

## N3.2 Optional Runtime Metrics

Real Evaluation report 的每个 Case 现在可附加可选 `runtime_metrics`，包含 LLM call count、provider token usage、LLM duration 和可选 estimated cost。原有 Risk、Citation、Structure、Page Match、Keyword Match 和总分字段不变，评分逻辑不读取 runtime metrics。

由于当前 Real Evaluation 通过 Backend HTTP 运行，且 Agent API schema 不暴露内部 Trace，默认 `runtime_metrics` 为 `null`。同进程或后续受控 provider 可以注入 `AgentRunMetrics.to_evaluation_payload()`；Evaluation 不会猜测或伪造 token、耗时和成本。\n
## N3.3 Unified Benchmark Report

N3.3 在原有确定性评分之后提供独立聚合层：

```text
Gold Case + Agent Report
  → deterministic quality scores
  → optional AgentRunTrace
  → optional AgentRunMetrics / cost
  → evaluation/reports/latest_benchmark.json
```

运行方式：

```bash
export EVALUATION_JWT_TOKEN='<manually supplied test JWT>'
python evaluation/scripts/run_evaluation.py --report-mode benchmark
```

默认 `--report-mode score` 不变，仍生成兼容的 `latest.json`。Benchmark mode 为每个固定 Gold Case 输出 `case_id`、稳定的 Evaluation `contract_id`、质量得分、运行状态、节点和 LLM 计数、provider token usage 与可选成本估算。若当前执行通道无法提供进程内 Trace/Metrics，相关值保持 `null`；不会用请求时间或文本长度推测。

Benchmark Report 不保存 question、Prompt、合同正文、Evidence quote、模型 response、JWT、服务 Token 或 API Key。当前 Backend HTTP Runner 不改变 API schema，因此默认无法关联 AI Service 进程内 Trace；需要同进程或受控 observation provider 才能填充 runtime/cost 字段。
