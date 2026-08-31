# Legal Knowledge datasets

本目录保存版本化、可校验、可追溯的公共法律知识 Dataset，不保存用户合同、生产 Document ID、模型输入输出或凭据。本阶段只准备离线数据；不会执行索引、写入 Chroma 或改变 Agent Runtime。

## Dataset Policy

- 仅接受国家机关或官方法律发布平台的公开来源；不采用博客、不明转载或无法核验的二次文本。
- `registry.json` 保持现有 Loader 可读取的来源指针格式；`catalog.json` 保存版本、条文数量、来源级别和快照等治理信息。
- `laws/verified/` 保存经来源核验的选定条文；`laws/civil_code_contract.json` 保留为 `sample_only` 兼容测试 fixture，不进入当前 Registry。
- Dataset 使用 `LegalDocument -> LegalArticle` 绑定。Article 必须引用同一文件中的 `document_id`。
- 每次内容或来源元数据变化都创建新版本和新 ID，不静默覆盖已发布版本。

## Source snapshots

`snapshots/` 保存本批选定条文的稳定 UTF-8 文本快照，统一以一个 LF 结束。快照包含来源 URL、核验日期和选定范围，可离线复查；运行时不会联网下载或自动更新法律文本。

## Hash rules

- Article `content_hash`：对 JSON `content` 字段的精确 UTF-8 字节计算 SHA-256。
- Document `content_hash`：对 `source_snapshot` 指向文件的完整字节计算 SHA-256。
- 哈希使用 64 位小写十六进制。同一字节内容得到相同哈希；任何内容变化都会产生不同哈希。

## Current Coverage

| Dataset | Articles | Coverage |
| --- | ---: | --- |
| 中华人民共和国民法典（合同编选定条文） | 10 | 合同成立、生效、格式条款、履行、抵销、违约责任、赔偿、违约金、解除 |
| 中华人民共和国个人信息保护法（选定条文） | 3 | 委托处理、安全义务、受托人责任 |
| 中华人民共和国数据安全法（选定条文） | 3 | 安全制度、风险处置、重要数据处理 |
| **Total** | **16** | 第一批 verified foundation |

本数据集不是法律全集，也不是正式法律意见。正式使用前仍需核验最新效力状态和官方原文。


## Validation CLI

P2.4.2 提供只读解析与验证入口：

```bash
python -m legal_knowledge.ingestion --validate-only
python -m legal_knowledge.ingestion --dry-run
```

两种模式都从 Registry 读取 Dataset，生成 `LegalDatasetBundle` 并执行 Schema、SHA-256、引用关系和重复项校验。`--dry-run` 仅报告预计 Article Vector 数量和目标 collection 名称，不导入 Indexer，也不会创建或写入 Chroma。


## Staged vector indexing

P2.4.3 adds explicit-only index modes:

```bash
python -m legal_knowledge.ingestion --build-index
python -m legal_knowledge.ingestion --publish-index
```

`--build-index` embeds the validated bundle into `legal_laws_staging`, verifies the complete vector count and metadata, and writes a STAGED manifest. It never writes `legal_laws`.

`--publish-index` validates staging before touching `legal_laws`, copies complete records, validates production, and writes a SUCCESS manifest. If production validation fails, the previous production records are restored. Neither mode runs unless explicitly selected.
