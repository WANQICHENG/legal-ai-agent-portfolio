# Phase N2.1 Gold cases

本目录保存标准化合同风险 Gold Case，为 Phase N2.2 Real Agent Evaluation Runner 提供数据基础。

Dataset 分为两组：

- 五个 N2.1 sample-only Case：合同 ID 为 `null`，不对应生产合同。
- 三个 N2.3 Real Gold Case：只绑定经过验证的 `citation_v1_gold_contract.pdf`，覆盖付款、自动续期和违约责任，期望页分别为 2、3、4。

统一格式由 `../../schemas/gold_case_schema.json` 定义。真实绑定必须经过授权和人工核验；Case 不保存合同正文、JWT、Cookie、API Key 或数据库凭据。Evaluation 测试不执行 Agent 或 DeepSeek。
