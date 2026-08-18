# Agent Evaluation v1

本目录保存人工定义、版本控制且可审计的 Agent Evaluation Gold annotations。Gold JSON 不由模型生成，也不会在 Eval 运行时被修改。首个 Case 引用项目既有的测试合同 `citation_v1_gold_contract.pdf` 及其 Chroma `document_id`，不复制 PDF 二进制或私人合同。

## 指标定义

- **Risk Recall** = 匹配的 Gold Risk 数 / Gold Risk 总数。
- **Gold Citation Accuracy** = 与匹配 Gold Risk 的人工 Gold Evidence 对齐的 Actual Issue 数 / 带 Citation 的 Actual Issue 数。
- **Gold Citation Precision** = 与匹配 Gold Risk 的人工 Gold Evidence 对齐的 Citation 数 / 全部 Actual Citation 数。
- **Citation Integrity Precision** = 结构及当前合同范围合法的 Actual Evidence 数 / 全部 Actual Evidence 数。
- **Gold-based Unsupported Claim Rate** = 未匹配任何 Gold Risk 的 Actual Issue 数 / Actual Issue 总数。

Gold Citation Accuracy 和 Gold Citation Precision 衡量的是与人工 Gold Evidence 的对齐程度，会受到 Gold coverage 影响。未被 Gold 覆盖但引用真实 Evidence 的 unexpected risk 会降低 Gold Citation 指标，但不会仅因此被判为 Citation Integrity failure。

Citation Integrity v1 独立于 Gold Risk coverage，并对每条 Actual Evidence 确定性检查：

- `document_id` 必须等于当前 `EvalCase.document.document_id`；
- `filename` 和 `quote` 必须非空；
- `page` 必须为 `null` 或正整数；
- `chunk_index` 必须为非负整数。

当前 Eval Case 没有独立、完整的合同 Evidence Universe annotation，因此 Citation Integrity v1 不声称证明 quote 一定存在于源 PDF；它只报告可离线确定的结构和 document-scope integrity。不会用不完整的 Gold Risk Evidence 代替完整 Evidence Universe，也不使用模糊匹配、Embedding 或 LLM Judge。

分母为零时指标为 `null` / `N/A`，不会把无 Gold Case 记为 100%。Risk Matching 仍使用原有人工关键词规则加确定性 Evidence Anchor，并执行一对一消费；severity 不作为硬匹配条件。Gold Evidence Matching 仍要求相同 `document_id`、Gold 指定时相同 page/chunk，并对 quote 执行 exact 或仅移除 Unicode 空白后的 normalized match。

`unsupported` 是 Gold coverage 下的候选项，不自动等于真实 hallucination：人工 Gold 可能漏标。只有命中 Gold 中显式 `forbidden_claims` 的输出才计为 known hallucination。

## 运行真实评估

命令必须显式选择引擎，不会读取或改变生产 `AGENT_CORE_V2_ENABLED=false` 默认值：

```bash
cd ~/projects/legal-ai-agent/ai-service
source venv/bin/activate

python -m scripts.run_agent_eval \
  --engine agent \
  --case citation-v1-gold-contract

python -m scripts.run_agent_eval \
  --engine legacy \
  --case citation-v1-gold-contract
```

使用 `--all` 运行全部 Case；使用 `--output /tmp/agent-eval.json` 才会写入完整 JSON 报告。默认仅输出终端摘要，真实 DeepSeek/Chroma Eval 不属于 pytest。

## 添加 Case

在 `evals/gold/` 新增 UTF-8 JSON。每个 Case 必须具有唯一 `case_id`，每个 Risk 必须具有 Case 内唯一 `risk_id`、人工风险描述、至少一条真实完整 Evidence quote 以及可审计的关键词规则。Quote 应来自当前 `ContractEvidence.quote`，不得用人工摘要替代。修改 Gold 必须经过人工 Review，并作为显式 Git diff 保存。
