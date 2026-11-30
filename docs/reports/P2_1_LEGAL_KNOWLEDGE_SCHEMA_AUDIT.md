# P2.1 Legal Knowledge Schema & Pipeline Audit

## Executive Summary

本次审计基于分支 `feat/agent-mvp-v1`、提交
`b5c3d9178a48a4ebfe3419f9fa033169bf8eb1bb`，只读检查现有 Legal Knowledge、
Dual Retrieval、Legal Citation、Evidence Binding、Verifier 与 Evaluation 实现。
除本报告外未修改生产代码、Schema、数据、Vector Store、Retriever、Citation、
Verifier、Evaluation、API 或 Frontend。

当前项目已有可测试的最小法律知识链路：

```text
registered sample JSON
  -> strict loader / validator
  -> LegalArticle
  -> local embedding
  -> isolated Chroma collection: legal_laws
  -> LegalRetriever
  -> LegalEvidenceEntry (L#)
  -> LegalCitation (LC#)
  -> internal risk evidence binding
  -> report-level legal source metadata
```

它已与合同向量库 `legal_documents` 隔离，也能阻止模型伪造法律引用 metadata。
但它仍是 foundation，不是生产级中国法律知识库：

- 数据集只有 3 条简化的 `sample_only` 民法典示例；
- 本地 `legal_laws` collection 已存在，但只读检查确认当前记录数为 0；
- 条文模型没有条文级 `source_url`、`version`、`content_hash` 和权威层级；
- 没有权威来源采集、规范化、版本变更、撤销/替换和索引发布流程；
- Retriever 只支持 `category`、`status` 过滤；
- Evaluation 没有 Article、Authority、Version 的独立指标。

P2 的最小正确方向不是重写 Dual Retrieval，而是先补齐可信数据治理，再以向后
兼容方式扩展索引 metadata、检索过滤、Citation 验证和 Evaluation。

## Current Architecture

### Current Legal Retrieval Architecture

**Retriever**

- 实现：`legal_knowledge.retriever.LegalRetriever`。
- Agent 接入：`app.agent_core.nodes.legal_retrieval.LegalRetrievalNode`。
- 生产装配：启用 Agent Core v2 时，`ContractReviewExecutor` 通过
  `AgentCoreRunner.from_services()` 注入 Legal Retriever。
- 降级：异常时记录内容无关 warning，返回空 `legal_evidence`，合同流程继续。

**Input**

- `query: str`
- `top_k: int = 5`
- 可选 `category`、`status` filter
- Agent node 固定 `category="contract"`、`status="active"`，query 由用户问题与
  Planner `review_scope` 拼接。

**Output**

- `LegalArticleResult`：`article_id`、`law_name`、`article_number`、`content`、
  `score`、`metadata`。
- Agent 将结果编号为 `L1`、`L2` 等 `LegalEvidenceEntry`。
- 合同证据继续使用 `E1`、`E2`，两类 ID 不混用。

**Vector Collection**

- 法律：`legal_laws`，默认路径 `./data/legal_chroma`。
- 合同：`legal_documents`，默认路径 `./data/chroma`。
- 两套 collection 与默认持久化路径均分离。

**Metadata**

当前法律向量 metadata 精确包含：

- `article_id`
- `law_name`
- `article_number`
- `category`
- `status`
- `effective_date`
- `source`

明确不包含 `document_id`、`user_id` 或合同数据。

**Current Limitations**

- 没有检索阈值、确定性 rerank 或关键词补召回。
- score 是截断后的 `1 - distance`，没有质量阈值。
- 没有适用时点、法域、效力层级、发布机关、版本过滤。
- Embedding 复用合同 RAG 的本地 Chroma Default Embedding Function；应用配置默认
  模型标签为 `all-MiniLM-L6-v2`，索引不保存 embedding fingerprint。
- Agent Core v2 默认 Feature Flag 仍为 `false`；Legacy 不消费 Legal Retriever。
- 本地 `legal_laws` 当前为空，真实运行只会得到空法律证据并降级为 contract-only。

### Current Agent Data Flow

```text
Planner
  -> Skill Selection
  -> Contract Evidence Collector (legal_documents, user + document scope)
  -> Legal Retrieval (legal_laws, category=contract, status=active)
  -> Evidence Merge (contract/legal typed contexts)
  -> Skill Execution
  -> LegalReasoner
  -> SemanticVerifier
  -> VerifiedAgentResult
  -> AgentReportAdapter
  -> LegalRiskReport
```

Verifier retry 只回到合同 Evidence Collector；`legal_retrieval_attempted` 防止同一 run
重复法律检索。P2.1 不改变该行为。

## Existing Components

### Current Legal Knowledge Model

**Existing Models**

- `LegalArticle`
- `LegalArticleResult`
- `LegalEvidence` / `LegalEvidenceEntry`
- `LegalCitation`

不存在独立 `LegalDocument`、`LegalSource`、`LegalAuthority`、
`KnowledgeVersion` 模型。

**LegalArticle Fields**

`id`、`law_name`、`article_number`、`title`、`content`、`category`、
`status`、`effective_date`、`source`。

| Capability | Status | Notes |
|---|---|---|
| law_name | Supported | 全链路保留 |
| article_number | Supported | Citation 与 Evidence 精确比对 |
| effective_date | Supported | 校验 ISO date，但不按查询时点判断 |
| status | Supported | active/repealed/unknown |
| source | Supported | 非空自由文本，不是结构化来源 |
| source_url | Missing | 无官方原文定位 URL |
| version | Partial | registry/dataset 有，Article/Citation 无 |
| content_hash | Missing | 无法证明索引内容与发布数据一致 |
| authority/issuer | Missing | 无发布机关、效力层级或法域 |

严格字段校验意味着未来新增字段必须通过显式 schema version/migration，不能直接向旧
JSON 增加字段。

### Legal Vector Storage

- **Collection**: `legal_laws`
- **Exists**: YES
- **Current record count**: `0`
- **Embedding**: 复用 `app.rag.embeddings.get_embedding_model()`
- **Isolation**: Legal Retriever 只持有 `legal_laws`；Document Retriever 只持有
  `legal_documents`。现有测试明确验证不会返回合同 collection 内容。

只读依据：查询 `ai-service/data/legal_chroma/chroma.sqlite3` 的 collections/embeddings，
得到 `legal_laws` 与 0 条记录。

**Missing**

- index build/version manifest 与 embedding fingerprint；
- `content_hash`、dataset version、source URL、authority metadata；
- stale article 删除；当前 upsert 幂等但不会清理已移除 ID；
- staging、原子发布、回滚与一致性校验；
- production corpus。

### Citation Status

**Contract Citation**

- ID：`E#`
- 字段：`document_id`、`filename`、`page`、`chunk_index`、`quote`
- Verifier/Report Adapter 校验 document scope 和 metadata。

**Legal Citation**

- Evidence ID：`L#`；Citation ID：`LC#`
- 字段：`type`、`citation_id`、`evidence_id`、`article_id`、`law_name`、
  `article_number`、`status`、`effective_date`、`source`
- Builder 只从受信 Legal Evidence 复制 metadata。
- Validator 与对应 Evidence 逐字段精确比较。
- Report 只输出 citation metadata，不输出法律全文。

**Binding Flow**

```text
LegalRetriever -> L# -> model references existing L# only
  -> Verifier checks scope -> Builder creates LC#
  -> Validator exact-matches trusted evidence
  -> RiskEvidenceBinding stores L#
  -> report.sources emits legal metadata
```

**Missing**

- Citation 没有 `version`、`source_url`、`content_hash`、authority/issuer。
- 只验证“与本次 Evidence 一致”，不验证 registry 当前版本或原文 hash。
- public `LegalRiskIssue` 不携带 per-issue legal citation；法律引用聚合在
  report-level `sources`，内部 binding 到公开层的直接关系会丢失。
- 没有同一法条多版本、失效时点、修订沿革或 URL 定位。

### Evidence Binding

- `EvidenceEntry(E#)` 与 `LegalEvidenceEntry(L#)` 分开存储。
- `RiskEvidenceBinding.contract_citations` 只接受 E#。
- `RiskEvidenceBinding.legal_citations` 只接受 L#。
- `VerifiedRiskIssue` 校验 Evidence、Citation 与 binding 数量及顺序一致。
- 不存在的 E/L ID、候选范围外 ID、错误 document scope 都会被拒绝。
- 法律断言缺少 L# 会成为 `legal_evidence_insufficient`，不得进入最终报告。
- 合同事实风险允许 contract-only。

**Missing**

- 法律 Evidence 本身没有 authority/version/hash trust policy。
- 法律支持需求识别依赖模型布尔字段和有限中文关键词。
- public report 不能直接表达 issue 对应哪些法律 source。
- 最终 issue 仍必须有合同 Evidence，不支持 legal-only verified issue；对合同审查是
  保守边界，但需明确记录。

### Legal Verification

**Implemented**

- E/L ID 格式、存在性、候选范围校验；
- 合同 document scope 与 metadata 完整性；
- 法律结论缺 Legal Evidence 时 fail-closed；
- Citation 与 retriever-owned Evidence 精确一致；
- 模型不能控制 law/article/status/date/source；
- unsupported/insufficient issue 不进入报告。

**Missing**

- Verifier 不独立执行 status policy；
- 不验证合同签订/履行/提问时点的法律效力；
- 不验证发布机关、效力层级、法域、版本；
- 不验证 source 是否位于权威 allowlist；
- 不校验 content hash/manifest；
- 不处理上位/下位、特别/一般、新旧法冲突。

**Risk**

当前机制能阻止模型伪造 Citation metadata，但不能把 sample data 变成权威法律依据。
未经版本与来源治理的数据仍可能产生结构正确但时效或来源不可靠的 Citation。

### Evaluation Integration

**Existing Metrics**

- risk precision/recall/F1
- severity accuracy
- contract evidence coverage
- citation accuracy
- unsupported claim rate
- 三次运行 risk/severity/citation stability
- 合同 page/chunk 确定性匹配
- 法律引用存在性和 law name 子串匹配
- 单元测试覆盖伪造 article number、未知 L#、E/L 隔离

**Missing Metrics**

- Legal Article Match：Gold article ID/number 精确匹配
- Legal Authority Match
- Legal Version Match
- Legal Provenance Integrity
- per-issue legal citation coverage
- stale/repealed citation rate
- legal retrieval recall@k/precision@k/filter correctness

P1 `citation_accuracy` 的法律部分只检查 `expected_legal_reference` 是否出现在
`law_name`，不能证明 Article、Authority 或 Version 正确。

**Recommended Extension**

Gold 增加稳定 article ID/number、authority、version/effective window 和 content hash；
分别输出确定性的 Article、Authority、Version、Provenance 指标，并保留旧字段兼容。

### Legal Data Pipeline

**Existing**

- registry、local JSON loader、strict validator
- 路径穿越保护与 JSON 限制
- duplicate source/article ID 检查
- `sample_only` dataset
- `index_articles()` 验证、embedding、Chroma upsert
- `create_legal_index.py` 从 registry 建立 `legal_laws`
- 重复索引同 ID 不产生重复记录

**Missing**

- 权威来源 acquisition/import boundary
- source allowlist、许可与人工核验状态
- raw source 与 normalized Article 分层
- 条文解析、编号规范化、修订沿革、效力窗口
- content hash 与 dataset/index manifest
- 增量 diff、撤销/替换、stale cleanup
- staging validation、原子发布、失败回滚
- corpus coverage/quality report
- 生产法律数据

## Missing Capabilities

P2 阻塞缺口依次是：

1. 可信来源与版本治理。
2. 可重复的生产数据管道。
3. 索引一致性与可回滚发布。
4. 时效、法域、效力层级检索。
5. Citation provenance。
6. issue-to-law 公开绑定。
7. 法律专项 Evaluation。

## Minimal Change Surface

### P2.2 Schema

修改：

- `ai-service/legal_knowledge/models.py`
- `ai-service/legal_knowledge/schema.py`
- `ai-service/legal_knowledge/validator.py`
- `ai-service/legal_knowledge/loader.py`
- `ai-service/legal_knowledge/datasets/registry.json`
- `ai-service/legal_knowledge/datasets/laws/*.json`
- 对应 schema/loader tests

建议新增：

- `ai-service/legal_knowledge/provenance.py`
- 一个显式 schema/version manifest

保持 `LegalArticle.id` 为稳定主键，提供显式向后迁移。

### P2.3 Ingestion

新增：

- `ai-service/legal_knowledge/ingestion.py`
- `ai-service/legal_knowledge/normalizer.py`
- `ai-service/legal_knowledge/manifests.py`
- `ai-service/legal_knowledge/scripts/import_legal_dataset.py`
- `ai-service/legal_knowledge/scripts/validate_legal_dataset.py`
- `ai-service/tests/legal_knowledge/test_legal_ingestion.py`

修改 registry/loader/validator。导入脚本只消费已授权本地输入，不自动联网下载。

### P2.4 Retriever

修改：

- `ai-service/legal_knowledge/indexer.py`
- `ai-service/legal_knowledge/vector_store.py`
- `ai-service/legal_knowledge/retriever.py`
- `ai-service/legal_knowledge/scripts/create_legal_index.py`
- `ai-service/app/agent_core/nodes/legal_retrieval.py`
- 对应 legal knowledge/dual retrieval tests

保持 `legal_laws` 名称及与 `legal_documents` 的隔离。

### P2.5 Citation / Verifier

修改：

- `ai-service/app/agent_core/schemas.py`
- `ai-service/app/agent_core/citation_builder.py`
- `ai-service/app/agent_core/citation_validator.py`
- `ai-service/app/agent_core/nodes/verifier.py`
- `ai-service/app/agent_core/report_adapter.py`
- 对应 citation/verifier tests

新增 provenance 字段只能从受信 Evidence 复制。公开 API 是否增加 per-issue legal citation
必须单独版本化评审。

### P2.6 Evaluation

修改：

- `evaluation/legal_eval_models.py`
- `evaluation/legal_eval_runner.py`
- `evaluation/datasets/legal_agent/*`
- `ai-service/evaluation/tests/test_legal_evaluation.py`
- 新增 P2.6 报告

保留旧 metric/report 字段，增量增加法律专项指标。

## P2 Implementation Plan

### P2.1 Audit

- **目标**：确认边界、真实 collection 状态和最小修改面。
- **修改范围**：仅本报告。
- **验收**：结论均有源码、测试、数据或 Chroma 只读证据；运行行为不变。

### P2.2 Legal Knowledge Schema

- **目标**：稳定 ID、结构化来源、版本、有效期、content hash 和迁移规则。
- **范围**：legal knowledge model/schema/validator/loader/dataset/tests。
- **验收**：合法 v2 可加载；非法 provenance/version/date fail-closed；旧数据显式兼容；
  Agent 行为不变。

### P2.3 Data Ingestion Pipeline

- **目标**：授权本地数据的 raw -> normalized -> validated manifest 流程。
- **范围**：ingestion/normalizer/manifest/CLI/tests；不触碰 Agent。
- **验收**：输入产生稳定 hash；重复运行幂等；重复 ID、来源/版本冲突、内容漂移失败；
  不直接写 production collection。

### P2.4 Legal Retriever Upgrade

- **目标**：将验证 manifest 发布到 `legal_laws`，支持版本/时点/authority filter 与回滚。
- **范围**：legal indexer/vector store/retriever/scripts 和 node 最小适配。
- **验收**：staging 后原子发布；stale IDs 可控删除；manifest/hash 一致；
  `legal_documents` 零读写；旧 filter 兼容。

### P2.5 Citation Integration

- **目标**：可信 version/source URL/hash/authority 贯穿 Citation 与 Verifier。
- **范围**：内部 schema、builder/validator/verifier/adapter/tests。
- **验收**：模型不能控制 provenance；失效/版本不符引用 fail-closed；合同 Citation 不变；
  API 兼容策略明确。

### P2.6 Evaluation Extension

- **目标**：Article、Authority、Version、Provenance 与 retrieval 指标。
- **范围**：仅 Evaluation dataset/model/runner/report/tests。
- **验收**：全部 deterministic；无 LLM Judge/embedding fuzzy match；零分母安全；
  旧 benchmark/report 兼容。

## Risks

1. 结构校验不能替代官方来源核验。
2. 单一 `effective_date` 不能表达完整修订/废止历史。
3. 无 embedding/build fingerprint 时难以复现实验。
4. upsert 不清 stale record。
5. 纯向量召回可能返回语义相近但不适用条文。
6. report-level sources 削弱 issue-to-law 映射。
7. fail-soft 需要区分“无适用法”与“知识库空/失败”。
8. 严格 schema 扩展必须版本化。

## Final Recommendation

按 P2.2 -> P2.3 -> P2.4 -> P2.5 -> P2.6 推进。优先补条文级 provenance、
version 和 content hash，不扩大 Prompt 或 top-k。只有授权数据通过确定性 manifest 并发布到
隔离的 `legal_laws` 后，才让 Citation/Verifier 消费新增字段。

继续保持：

- 合同只查 `legal_documents`，保持 user/document scope；
- 法律只查 `legal_laws`，不携带 user/document metadata；
- LLM 只引用 E/L ID，不控制 Citation metadata；
- 法律证据不足时不得生成确定法律结论；
- P2 Evaluation 保持 deterministic。

**P2.1 STATUS: COMPLETE**
