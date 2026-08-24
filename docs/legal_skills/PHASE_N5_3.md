# Phase N5.3 — Skill Agent Integration + Risk Evaluation

## Scope

N5.3 将 N5.2 的确定性 Legal Skill Execution Service 接入 Agent Core v2 内部图。公开 Agent API、LegalRiskReport、Prompt、Retriever、Citation Builder、模型配置和 Feature Flag 均保持不变。

## Runtime flow

```text
Planner
  -> deterministic Skill Selection
  -> Contract Retrieval
  -> optional Legal Retrieval and Evidence Merge
  -> deterministic Skill Execution
  -> LegalReasoner
  -> Verifier
```

Verifier 的既有 retry 仍回到 Evidence Retrieval；重试取得的新证据会再次进入同一 Skill Execution 节点。

## Selection

Skill Selection 不调用 LLM。它先使用合同审查问题中的明确意图，再使用 Planner 已验证的 review scope，选择一个受支持 Skill：

- `payment_review`
- `renewal_review`
- `breach_review`

未匹配到受支持维度时跳过 Skill，不猜测 Skill。

## Execution and risk evaluation

Skill Execution 只接收 Agent State 已有的 E/L Evidence，并调用本地 `LegalSkillExecutionService`。Risk Evaluation Adapter 将 SkillResult 转成内部 `VerifiedRiskIssue` 信号，但不替代 LegalReasoner 或 Verifier 的最终结果，也不进入公开 API。

Adapter 仅解析已有 E/L ID，验证合同 document scope 和 Evidence metadata，并从受信 LegalEvidence 构造法律 Citation。未知、跨 scope 或无 Evidence 的风险 fail closed。

## Security

节点 Trace 只记录 Skill ID、状态和数量，不记录用户问题、合同正文、法律全文、Prompt、模型输出或凭据。执行层不调用 DeepSeek、数据库、Retriever 或 Vector Store。

## Evaluation

`test_skill_agent_integration.py` 覆盖三个 Skill 的确定性选择、图顺序、SkillResult 转换、Evidence binding failure 和未知 Skill 拒绝。测试使用本地 stub/mocks，不调用 DeepSeek。
