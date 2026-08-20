# Evaluation contracts

此目录只登记经过授权的评测合同，不提交私人合同、生产数据或未经许可的材料。

## 绑定流程

1. 由人工确认合同可用于 Evaluation。
2. 将脱敏后的测试文件放入受控测试环境；默认不提交二进制合同。
3. 通过正常文档摄取流程获得数据库 `document_id` 和向量 `vector_document_id`。
4. 人工核对文件、页码和 Evidence 后，再更新 Registry 与关联 Case。
5. 所有绑定变更必须接受 Review，不得从生产数据库复制标识或内容。

`registry.json` 同时保留未绑定模板，并登记首个经过真实 Demo 验证的 Gold Contract `citation_v1_gold_contract.pdf`。该绑定仅供 Evaluation 使用，不写入生产代码，也不包含合同正文或凭据。
