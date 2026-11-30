# Phase N1 Evaluation System

Phase N1 在生产 Agent 之外增加确定性黑盒评测层。Runner 读取简单 JSON Gold Case，通过现有内部 Agent API 获取结构化风险报告，并计算 Risk Detection、Citation 和 Structure 三项 `0/1` 指标。

## 安全与范围

- 不导入或复制 Agent Core 业务逻辑。
- 不修改 Planner、Reasoner、Verifier、Retriever、Prompt、模型配置或 Feature Flag。
- 单元测试使用 Mock Agent Client，不调用 DeepSeek。
- 示例 Case 明确标注 sample only，不包含真实合同或生产数据。
- 真实运行必须显式提供已授权测试合同的 `document_id`、`user_id` 和本地内部服务 Token。

## 数据流

```text
Gold Case JSON
  → EvaluationRunner
  → Existing /agent/skill/chat
  → LegalRiskReport
  → Deterministic Scoring
  → evaluation/reports/latest.json
```

## 报告用途

N1 报告用于展示基础回归能力和发现明显退化，不等同于完整法律质量评估。后续阶段可增加更丰富的 Gold Evidence、分类体系、跨运行方差和人工审核流程，但不应通过修改生产 Prompt 来迎合单个 Case。
