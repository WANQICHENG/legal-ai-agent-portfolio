# Phase N2.1 Real Contract Evaluation Dataset

Phase N2.1 建立标准化合同风险 Gold Dataset，为 Phase N2.2 Real Agent Evaluation Runner 提供稳定输入和评分基础。本阶段只建设数据层，不执行 Agent 或 DeepSeek。

## Dataset 内容

- 五类风险 Case：付款、自动续期、违约责任、验收、解除终止。
- 统一 JSON Schema：必填字段、嵌套类型、页码类型和风险等级枚举。
- Contract Registry：登记未来经过授权的测试合同及其绑定状态。
- 数据测试：验证所有 Case、Schema 约束和 Registry 格式。

## Case 生命周期

```text
Unbound template
  → 授权测试合同
  → 脱敏与人工审核
  → 正常文档摄取
  → 记录 document_id / vector_document_id
  → 核验页码、Evidence 和章节
  → Reviewed Gold Case
  → Phase N2.2 自动评测
```

## 合同与 ID 来源规则

- `document_id` 必须来自授权测试环境的业务 Document 记录。
- `vector_document_id` 必须来自同一授权合同的正常向量摄取结果。
- 不得编造 ID，不得复制生产数据库 ID，不得按 filename 猜测绑定关系。
- 未完成合同授权和人工核验时，两类 ID 必须为 `null`。
- 未核验 PDF 原文前，`expected_pages` 必须为空，禁止伪造页码。

## 数据安全

当前 Registry 只包含空 ID 的未绑定模板项，不代表已有授权合同；其中不包含真实合同二进制、生产合同文本、用户身份、API Key、JWT、Cookie 或数据库凭据。Case 中的 filename 是未绑定占位名称，不代表真实生产文件。

Phase N2.1 不改变 Agent Core、Prompt、Retriever、Vector Store、Backend、Frontend、模型配置或 Feature Flag。

## Phase N2.2 Real Agent Evaluation

N2.2 Runner 将前三个 Gold Case 显式绑定到唯一授权测试合同，并通过现有 Spring Boot JWT Agent 代理运行。它不读取数据库、不按 filename 搜索合同，也不直接持有 AI Service Token。

### 固定运行范围

- Contract：`citation_v1_gold_contract.pdf`
- Database Document ID：`18`
- Vector Document ID：`a48e95df-8db3-458c-a2eb-87b6458f0801`
- User：`1`
- 执行：payment、renewal、breach
- 暂不执行：acceptance、termination

### 权限与运行

调用者必须人工提供当前测试会话的 `EVALUATION_JWT_TOKEN`：

```bash
export EVALUATION_JWT_TOKEN='<manually supplied test JWT>'
python evaluation/scripts/run_evaluation.py \
  --output evaluation/reports/latest.json
```

缺少 Token 时安全失败，不生成假 Token。Runner 调用 `POST /api/documents/18/agent`，由 Backend 执行 JWT 和 ownership 校验，再复用现有内部 `/agent/skill/chat` 链路。

### 输出与失败语义

报告包含 run ID、UTC timestamp、固定合同标识、通过/失败汇总及每个 Case 的 Risk、Citation、Structure 和总分。所有选定 Case 完成前不会写入报告；任一 Agent/HTTP/结构错误都会终止运行，避免产生部分成功的错误报告。

## Phase N2.3 Real Gold Contract Dataset

Current Evaluation Dataset 现包含五个未绑定 sample Case，以及首个已验证 Real Gold Contract 的三个绑定 Case。

### Gold Contract binding

- filename：`citation_v1_gold_contract.pdf`
- Database Document ID：`18`
- Vector Document ID：`a48e95df-8db3-458c-a2eb-87b6458f0801`
- User ID：`1`
- validation status：`validated`

该绑定只用于 Evaluation Dataset 与 Runner allowlist，不进入生产代码。Registry 与 Case 不包含合同正文或访问凭据。

### Real Gold Cases

| Case | 风险类别 | 期望页 |
| --- | --- | ---: |
| `payment-risk-gold-001` | 付款 | 2 |
| `renewal-risk-gold-001` | 自动续期 | 3 |
| `breach-risk-gold-001` | 违约责任 | 4 |

### Deterministic metrics

- Evidence Page Match：全部 `expected_pages` 均有结构有效的 Evidence 时为 1，否则为 0。
- Evidence Keyword Match：全部 `expected_keywords` 均逐字出现在 risk 文本或 Evidence quote 时为 1，否则为 0。

指标不调用 LLM Judge，不使用 Embedding 或模糊匹配。N2.3 建设期间不执行真实 Agent、DeepSeek、上传或数据库操作。
