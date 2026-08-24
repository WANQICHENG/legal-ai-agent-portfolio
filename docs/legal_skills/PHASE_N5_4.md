# Phase N5.4 — Skill Evaluation Benchmark

## Architecture

N5.4 是离线 Evaluation 能力：读取 sample-only Skill Gold Case 和 fixture reference，调用既有 N5.3 的确定性 Skill Selection，再调用既有 N5.2 LegalSkillExecutionService，最后比较 Skill、风险类型与 Evidence ID。

不调用 Agent Graph、API、Retriever、Citation Builder、LLM 或 DeepSeek。

## Metrics

- Skill Selection Accuracy：selected skill 等于 Case skill ID。
- Risk Detection Score：所有 expected risk types 均被执行结果包含。
- Evidence Binding Score：执行结果的 Evidence ID 集合与期望集合完全一致。
- Overall Skill Score：以上三个二元指标的算术平均值。

## Current coverage

- payment_review
- renewal_review
- breach_review

所有 fixture 均为本地 synthetic sample，不含客户合同、生产 document ID、用户数据、Prompt、JWT 或 Token。

## Run

运行 python evaluation/scripts/run_evaluation.py --report-mode skill 。

默认报告为 evaluation/reports/latest_skill.json。Skill 模式不需要 JWT、Backend 或 Agent API。
