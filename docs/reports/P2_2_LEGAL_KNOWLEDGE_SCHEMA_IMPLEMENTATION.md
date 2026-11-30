# P2.2 Legal Knowledge Schema Implementation

## Summary

P2.2 在现有 `ai-service/legal_knowledge` 边界内建立版本化法律知识模型。实现保持合同 RAG、Agent Graph、Prompt、Verifier 规则、API Schema 和数据库结构不变，也未执行法律数据导入或向量索引。

版本化链路为：

```text
LegalDocument
  -> LegalArticle (versioned)
  -> LegalEvidence (L#)
  -> LegalCitation (LC#)
```

## Added Models

- `LegalDocument`：记录法律文件身份、发布机关、适用法域、日期、效力状态、来源快照、版本和内容哈希。
- `LegalDocumentStatus`：仅允许 `EFFECTIVE`、`AMENDED`、`REPEALED`、`UNKNOWN`。
- `LegalArticle`：在原有兼容字段基础上增加 `document_id`、`article_title`、`version`、`content_hash` 和 `source_url`。

## Schema Changes

- 新增 LegalDocument JSON Schema。
- LegalArticle Schema 要求条文绑定 `document_id`。
- Dataset Schema 从单一 articles 扩展为 documents + articles。
- 日期必须为 ISO `YYYY-MM-DD`。
- 版本必须符合数字语义版本格式。
- `source_url` 必须为 HTTP(S) URL。
- `content_hash` 必须为 64 位小写 SHA-256 十六进制字符串。
- Dataset 校验拒绝重复 document/article ID，以及指向不存在文档的 article。

## Citation Compatibility

- 保留现有 `L#` Legal Evidence ID 和 `LC#` Legal Citation ID。
- Legal Evidence 新增可选 `document_id`、`document_version`、`source_url`、`content_hash`。
- Legal Citation 新增可选 `version`、`source_url`、`content_hash`。
- Citation Builder 只从受信 Legal Retriever metadata 复制这些字段。
- Citation Validator 校验 Citation 与绑定 Legal Evidence 的 article、version、URL 和 hash 完全一致。
- 输出 source 使用 `exclude_none=True`，因此旧 Citation source 结构保持兼容。
- Contract Citation 格式未修改。

## Validation

测试覆盖：

- LegalDocument 缺少 title/source、非法 status/version/date/source URL/hash。
- LegalArticle 空 article number/content、缺少 document binding。
- Dataset 重复 ID 与未知 document binding。
- Citation article/version/source URL/hash 一致性。
- 旧 L1/LC1 构造与旧 source 结构。

## Tests

- Legal Knowledge、N4.3 Dual Retrieval 与 N4.4 Citation 聚焦回归：`59 passed, 2 subtests passed`。
- 完整 AI Service 回归：`378 passed, 23 subtests passed`。
- P1 deterministic legal evaluation：6 cases 成功，报告生成于 `evaluation/reports/latest_legal_eval.json`。

## Security Audit

新增 Schema 与 Citation metadata 不包含：

- `user_id`
- JWT、token、password 或 API key
- Prompt 或模型输出
- 用户合同正文

法律知识数据与合同 collection 继续隔离；P2.2 没有写入 `legal_documents`，也没有执行任何 Chroma 更新。

## Limitations

- 当前数据仍为 `sample_only` fixture，不是正式法律语料。
- 尚未实现权威来源采集、快照签名或自动版本迁移。
- 尚未执行 Legal Vector Store 重建。
- 尚未升级 Legal Retriever 排序或过滤策略。
- 尚未增加 Verifier 规则逻辑。
