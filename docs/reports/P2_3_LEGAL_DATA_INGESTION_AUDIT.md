# P2.3 Legal Data Ingestion Pipeline Audit

## Executive Summary

当前项目已经具备一条可用于离线样本的最小法律知识管线：

```text
registry.json
  -> registered dataset JSON
  -> loader
  -> strict validator
  -> LegalDocument + versioned LegalArticle
  -> indexer
  -> shared local ONNX embedding adapter
  -> isolated legal_laws Chroma collection
  -> LegalRetriever
  -> LegalEvidence (L#)
  -> LegalCitation (LC#)
```

该管线可以验证并索引结构化 sample-only 条文，但还不能安全接收真实中国法律数据。核心缺口是权威来源快照与许可记录、规范化解析、内容 hash 的重新计算校验、跨文件版本约束、可审计批量索引、陈旧记录清理、索引 manifest 和端到端 provenance 验证。

本次审计没有导入数据、运行索引、修改 Chroma、Retriever、Citation、Verifier、Evaluation 或 Agent Runtime。对 Chroma 的检查通过 SQLite `mode=ro` 完成。

## Current Pipeline

### Structure

现有目录：

- `models.py`：`LegalDocument`、`LegalDocumentStatus`、版本化 `LegalArticle`。
- `schema.py`：Document、Article、Dataset 的 JSON Schema 声明和格式常量。
- `validator.py`：严格字段、日期、版本、URL、hash、重复 ID 和 document binding 校验。
- `registry.py`：固定 Dataset 根目录和防路径穿越解析。
- `loader.py`：JSON 解码、Registry/Document/Article 加载。
- `indexer.py`：验证 Article、生成 embedding 文本和 metadata、执行 Chroma upsert。
- `vector_store.py`：独立 `legal_laws` collection 的存储边界。
- `retriever.py`：法律条文查询及 category/status filter。
- `scripts/create_legal_index.py`：从 Registry 加载全部 Article 并建立本地索引。
- `datasets/`：版本 2.0 的 sample-only Registry 和民法典合同编示例。

### Responsibilities

当前创建脚本按 Registry 路径依次加载数据文件，将所有 Article 合并后交给 Indexer。Indexer 对输入再次逐条校验，以 Article ID 作为 Chroma ID，使用 upsert 实现同 ID 重复运行不增加记录。

### Missing

- 没有独立 source acquisition/parser/normalization 层。
- 没有一个同时返回 Document 和 Article 的 Dataset Bundle。
- 没有 ingestion manifest、run ID、输入文件 hash 或可复现构建报告。
- 没有 dry-run/validate-only/staging/atomic publish。
- 没有删除已从来源移除的陈旧 Article。
- 没有批量大小、超长 Article、部分失败和恢复策略。
- 没有法律来源许可、抓取时间、快照文件路径/签名的正式模型。
- 没有实际生产法律数据。

## Dataset Capability

### Current Format

```json
{
  "dataset_id": "...",
  "version": "2.0",
  "sample_only": true,
  "documents": [],
  "articles": []
}
```

Registry 格式为 `version + sources[]`，每个 source 包含 `id`、`name`、`status` 和一个或多个 Dataset JSON 相对路径。

### Required Fields

LegalDocument 严格要求：

- `id`
- `title`
- `document_type`
- `document_number`
- `issuing_authority`
- `jurisdiction`
- `promulgation_date`
- `effective_date`
- `expiry_date`
- `status`
- `source_url`
- `source_snapshot`
- `content_hash`
- `version`

LegalArticle 严格要求：

- `id`
- `document_id`
- `law_name`
- `article_number`
- `article_title`
- `content`
- `category`
- `status`
- `effective_date`
- `version`
- `content_hash`
- `source_url`
- `source`

Dataset 还要求非空 `documents[]` 和 `articles[]`。

### Optional Fields

Schema 不允许额外字段。唯一可空值是 LegalDocument 的 `expiry_date`；其他声明字段均必填且非空。

### Validation Rules

- Document status：`EFFECTIVE | AMENDED | REPEALED | UNKNOWN`。
- Article/Registry status：`active | repealed | unknown`。
- 日期：ISO `YYYY-MM-DD`，且生效日不得早于公布日、失效日不得早于生效日。
- Version：带点的数字版本格式。
- URL：绝对 HTTP(S) URL。
- Hash：64 位小写 SHA-256 十六进制格式。
- Dataset 内拒绝重复 Document/Article ID。
- Article 的 `document_id` 必须指向同文件中的 Document。
- Registry path 必须位于 datasets 根目录并以 `.json` 结尾。

### Limitations

- Validator 只验证 hash 格式，没有从 Document/Article 内容重新计算并比对 hash。
- `source_snapshot` 只是字符串，没有对应本地快照文件存在性、hash、抓取时间或签名验证。
- Article version/effective date 没有与绑定 Document 的版本和日期做一致性约束。
- Registry 没有来源 URL、许可证、司法辖区、发布日期、snapshot manifest 或 schema version。
- 每个 Dataset 单独验证；跨文件重复 Article ID 最终由 Indexer 拒绝，但没有跨文件 Document/version 冲突报告。
- 当前数据是 `sample_only`，URL 使用 `example.invalid`，不能作为真实法律来源。

## Loader

### Input

- Registry JSON。
- Registry 引用的本地 UTF-8 JSON Dataset。
- 默认样本路径 `datasets/laws/civil_code_contract.json`。

### Output

- `load_registry()` 返回规范化 Registry dict。
- `load_documents()` 返回 `tuple[LegalDocument, ...]`。
- `load_articles()` 返回 `tuple[LegalArticle, ...]`。
- `load_registered_articles()` 位于创建索引脚本中，聚合 Registry 内全部 Article。

### Validation

JSON 解码后立即调用严格 Validator；不自动修复非法数据。Registry 相对路径经过目录边界与扩展名检查。

### Error Handling

- 文件系统错误转换为 `LegalKnowledgeLoadError`，只暴露文件名。
- JSON 解码错误转换为明确的 `LegalKnowledgeLoadError`。
- Schema/业务约束错误以 `LegalKnowledgeValidationError` 失败。
- 不存在静默忽略或自动纠正。

### Missing

- 没有一次读取并返回 Document/Article/manifest 的统一 bundle。
- Document 和 Article 分开加载会重复读取并重复校验同一文件。
- 没有 BOM、编码声明、文件大小上限和深度/条目数量上限。
- 没有权威来源 snapshot parser 或格式适配器。
- 没有跨 Registry source 的聚合验证报告。
- 没有 provenance manifest 输出。

## Validator

### Implemented

Document：

- title、document number、authority、jurisdiction 等必填字符串。
- status 枚举。
- 日期格式和基本时间顺序。
- version 格式。
- HTTP(S) source URL。
- SHA-256 hash 格式。

Article：

- article number、content、document ID 等必填字符串。
- status、日期、version、URL、hash。
- Dataset 内 document binding。
- Dataset 内重复 Document/Article ID。
- Registry path traversal 防护。

### Missing

- 实际内容 hash 计算与给定 `content_hash` 比对。
- Document hash 的 canonical serialization 规则。
- snapshot 文件 hash/存在性/签名验证。
- Article 与 Document version、effective date、status 的一致性规则。
- 同法不同版本之间的版本序列、时间区间重叠和 current-version 唯一性。
- 跨 Dataset 的 ID/version 冲突检测。
- 来源许可和权威域名 allowlist。
- 最大文本长度、控制字符及 Unicode 规范化策略。

### Recommended

Validator 保持 deterministic 和 fail-closed；真实导入阶段应在结构校验前后分别执行 source parser 校验、canonicalization、hash 重算、跨文件关系校验，并生成不含全文的 validation report。

## Indexer

### Collection

固定 collection：`legal_laws`。

法律 VectorStore 默认路径：`./data/legal_chroma`。它不查询或写入合同 collection `legal_documents`。

### Embedding

输入为以下字段拼接：

```text
law_name
article_number
article_title
content
```

Embedding 通过现有 `app.rag.embeddings.get_embedding_model()` 注入，不复制 provider。

### Metadata

当前写入：

- `article_id`
- `document_id`
- `law_name`
- `article_number`
- `category`
- `status`
- `effective_date`
- `version`
- `content_hash`
- `source_url`
- `source`

Document 的 `document_number`、`issuing_authority`、`jurisdiction`、`promulgation_date` 和 `source_snapshot` 当前不进入 Vector metadata。

### Chunk Strategy

当前没有二次切分：一个 LegalArticle 对应一个 vector record，Chroma document 保存完整 Article content。

### Missing

- 没有超长法条预算或确定性分段策略。
- 没有 batch size/backpressure。
- 没有 staging collection 或原子切换。
- upsert 保证同 ID 幂等，但不会清理来源中已删除的 ID。
- 没有 index/schema/embedding model version manifest。
- 没有索引前后 record count、ID set、hash 的完整性核对。
- 没有部分失败回滚。
- 没有 Document metadata 的最小 provenance 投影。

## Embedding Pipeline

### Model

配置名默认为 `all-MiniLM-L6-v2`。实现使用 Chroma `DefaultEmbeddingFunction` 的本地 ONNX adapter，并与合同 RAG 复用同一个 embedding factory。

注意：传入的 `model_name` 当前仅保存在 adapter 属性中，`DefaultEmbeddingFunction()` 没有显式使用该字符串选择模型。

### Dimension

现有持久化 `legal_laws` collection 为空，Chroma 的 `dimension` 字段为 `NULL`。因此本次审计不能从持久化索引确认实际维度；在首次真实 embedding 写入前不应把某个维度写入审计结论。

### Chunking

没有法律专用 chunker；按完整 Article embedding。

### Isolation

Embedding provider 可复用，但 VectorStore 和持久化目录独立：

- 合同：`legal_documents` / 合同 Chroma 路径。
- 法律：`legal_laws` / `data/legal_chroma`。

### Risk

- 模型配置名与底层默认函数缺少显式一致性断言。
- 空 collection 尚未锁定维度。
- metadata 未记录 embedding model/version/dimension。
- 后续更换模型可能与已有 vectors 不兼容。
- 超长 Article 可能超过模型预算，但当前没有预检。

## Vector Storage

只读查询目标：`ai-service/data/legal_chroma/chroma.sqlite3`。

结果：

- Collection：`legal_laws`
- Collection exists：YES
- Records：0
- Dimension：`NULL`
- Metadata keys：无
- Sample records：无
- 状态：**Collection Exists But Empty**

Chroma 已建立 metadata segment 和 persisted HNSW vector segment。由于没有 record，无法验证真实持久化 metadata 值、vector dimension 或实际检索质量。

## Provenance

### Supported

当前链路可携带：

```text
LegalArticle.id
  -> Chroma article_id/document_id/version/source_url/content_hash
  -> LegalArticleResult.metadata
  -> LegalEvidence L# (article_id/document_id/document_version/source_url/content_hash)
  -> LegalCitation LC# (article_id/version/source_url/content_hash)
```

Citation Builder 只复制 Retriever-owned LegalEvidence metadata。Citation Validator 对 article ID、law name、article number、status、effective date、source、version、source URL 和 content hash 做完全一致校验。Citation source 不输出法律全文。

### Missing

- Citation 本身没有直接携带 `document_id`；目前通过 article ID 和 Evidence 间接回溯。
- LegalDocument 的 source snapshot、document number、authority 和 jurisdiction 没有进入 Vector/Citation 链路。
- 没有验证 Dataset 声明的 hash 是否真由当前 content 计算得到。
- 没有 snapshot artifact 与 Document/Article hash 的可验证关联。
- 没有 index build manifest 将 dataset version、embedding version 和 collection state 绑定。
- 现有 versioned Citation 测试使用内存构造 Evidence；没有覆盖真实持久化 Chroma record 到 Citation 的完整 round trip。

### Risk

格式正确但内容不匹配的伪造 hash 当前可通过 Dataset Validator；如果数据源准备不可信，错误 provenance 会被后续组件完整传播。因此真实导入前必须先建立 canonical hash 和 snapshot 验证，而不是依赖 Citation 层补救。

## Existing Tests

### Coverage

现有测试覆盖：

- LegalDocument/LegalArticle Schema 和有效模型加载。
- 缺失字段、非法 status/version/date/URL/hash 格式。
- Dataset 重复 Article ID 和未知 document binding。
- Registry 加载和路径穿越拒绝。
- 非法 JSON 明确失败且不修复。
- Article 写入与完整 metadata。
- `legal_laws` collection 创建。
- 重复 upsert 幂等、空输入失败。
- Retriever 返回、category/status filters 和合同 collection 隔离。
- L#/LC# 向后兼容。
- Citation version/source URL/hash 精确绑定与伪造拒绝。
- Citation source 不包含法律全文。

### Missing Tests

- Hash 重算与篡改内容检测。
- Document 重复 ID、跨 Dataset ID/version 冲突。
- Article/Document version 和生效日期一致性。
- Registry 多 source 聚合和跨文件失败报告。
- snapshot artifact 验证。
- 超长 Article 和批量边界。
- 部分 embedding/upsert 失败与回滚。
- stale record 删除或拒绝。
- persistent Chroma rebuild 和 manifest 校验。
- embedding model/dimension 不一致。
- persisted Chroma -> Retriever -> L# -> LC# 端到端 provenance。
- 非空真实 `legal_laws` collection 的 count/metadata 审计。

## Missing Capability

进入真实中国法律数据导入前至少缺少：

1. 明确授权的离线来源与许可证记录。
2. 原始 source snapshot 和不可变 manifest。
3. 来源格式到 canonical Dataset v2 的 parser/normalizer。
4. canonical content hash 计算及声明值比对。
5. 跨文件 Document/Article/version 关系验证。
6. validate-only 与可审计 ingestion report。
7. 分批、可恢复、可回滚的索引构建。
8. stale record 处理策略。
9. dataset/schema/embedding/index 版本绑定。
10. 持久化 Chroma 到 Citation 的端到端 provenance 验证。

## Minimal Implementation Plan

### Proposed New Files

- `legal_knowledge/ingestion_models.py`
  - 定义 DatasetBundle、SourceManifest、ValidationReport、IndexBuildReport。
  - 只保存 ID、hash、版本、计数和状态，不复制全文到报告。
- `legal_knowledge/source_parser.py`
  - 将已授权的本地离线 snapshot 转换为 canonical Document/Article payload。
  - 不负责联网下载。
- `legal_knowledge/hashing.py`
  - 定义 Document/Article canonicalization 和 SHA-256 计算规则。
- `legal_knowledge/ingestion.py`
  - 编排 parse -> validate -> cross-file checks -> dry-run -> index。
  - 默认 fail-closed，并支持 validate-only。
- `legal_knowledge/tests/fixtures/` 或现有 tests fixture 目录
  - 保存非生产、最小化的 ingestion fixtures，不保存真实客户数据。

### Proposed Modified Files

- `loader.py`
  - 增加一次读取的 DatasetBundle API，保留现有方法兼容。
- `validator.py`
  - 增加 hash 重算、snapshot、跨文件版本和关系校验。
- `indexer.py`
  - 增加批量构建、输入 ID set、stale policy、前后核对和 build report。
- `vector_store.py`
  - 增加受控的只读 introspection，以及仅供 ingestion 使用的 staged publish/cleanup 原语；collection 名保持 `legal_laws`。
- `scripts/create_legal_index.py`
  - 增加 `--validate-only`、`--dry-run`、明确 source 选择和安全摘要。
- `datasets/registry.json` 与 Schema
  - 仅在来源授权与格式确定后增加 license、snapshot manifest、schema version 等字段。
- `tests/legal_knowledge/`
  - 补齐 tamper、cross-file、batch failure、stale record 和 provenance round-trip 测试。

不建议修改 Contract Retriever、Legal Retriever 查询规则、Citation Builder、Verifier、Agent Runtime 或公共 API 来完成 ingestion。

## P2 Implementation Plan

### P2.3.1 Source Dataset Preparation

目标：

- 明确可授权使用的中国法律来源。
- 保存离线 immutable snapshot、许可说明和 source manifest。
- 不直接进入 vector collection。

修改范围：

- Dataset staging 目录、manifest schema、文档。
- 不修改 Agent 和 Retriever。

验收标准：

- 来源、抓取时间、版本、许可、snapshot hash 可追溯。
- 不包含用户合同、凭据或生产 ID。
- snapshot 未通过 hash 校验时 fail-closed。

### P2.3.2 Legal Data Parser

目标：

- 将一种已授权来源格式确定性转换为 Dataset v2。
- 保留 document/article/version/source mapping。

修改范围：

- `source_parser.py`、`ingestion_models.py` 和 parser tests。

验收标准：

- 相同输入生成字节级稳定的 canonical payload/hash。
- 非法或未知结构明确失败。
- 不联网、不自动修复法律内容。

### P2.3.3 Validation Pipeline

目标：

- 完成 canonical hash、snapshot、跨文件 ID/version/date/status 校验。
- 输出不含法律全文的 validation report。

修改范围：

- `hashing.py`、`ingestion.py`、`validator.py`、测试。

验收标准：

- 任意内容篡改可被检测。
- 版本冲突、孤立 Article、重复 ID 明确失败。
- `--validate-only` 不创建或修改 Chroma。

### P2.3.4 Vector Indexing

目标：

- 在验证成功后分批、可恢复且可审计地建立 `legal_laws`。
- 绑定 dataset/schema/embedding/index 版本。

修改范围：

- `indexer.py`、`vector_store.py`、创建索引脚本、测试。

验收标准：

- 不访问 `legal_documents`。
- 重复运行结果一致。
- record count、ID set、metadata/hash 与 manifest 一致。
- 失败不发布半完成索引。
- stale record 行为明确且有测试。

### P2.3.5 Citation Provenance Verification

目标：

- 验证 Dataset -> Chroma -> Retriever -> L# -> LC# 的完整回溯链路。
- 不让模型控制来源 metadata。

修改范围：

- 以端到端测试和 ingestion audit 工具为主。
- 只有确认缺少必要 metadata 时，才提出独立兼容变更。

验收标准：

- article ID、document ID、version、source URL、content hash 全链一致。
- Citation 不输出法律全文。
- 篡改任一 provenance 字段都会失败。
- Contract Citation 与 Contract RAG 不受影响。

## Risks

- 法律文本来源、授权和时效性是首要风险，不能由技术 Schema 替代。
- 当前 hash 仅验证格式，容易产生“可追溯到错误内容”的假完整性。
- 空 collection 尚未验证实际 embedding dimension 与 metadata。
- 一条 Article 一个 vector 对超长或复合条文可能不适用。
- upsert 不清理 stale IDs，会使已废止或删除的旧数据继续可检索。
- 缺少 index manifest 会导致重建结果不可复现。
- source snapshot 若直接进入日志、Trace 或 Citation，可能造成过量内容暴露；应只传播安全 ID/hash。
- 法律版本与效力状态必须由权威来源确认，不能自动推断。

## Final Recommendation

下一阶段应先实现 **离线、授权来源优先、validate-only 默认、hash 可验证** 的 ingestion foundation，再允许任何真实数据进入 `legal_laws`。

推荐顺序：

1. Source manifest 与 canonical hashing。
2. 单一授权格式 parser。
3. DatasetBundle 与跨文件 validator。
4. validate-only audit report。
5. staged/indexed build 与 manifest。
6. persisted provenance round-trip tests。

在这些条件满足前，不应导入真实法律数据、不应将 sample-only 数据描述为生产法律知识库，也不应修改 Retriever、Citation 或 Agent 推理来掩盖 ingestion 缺口。
