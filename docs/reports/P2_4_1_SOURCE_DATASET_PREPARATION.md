# P2.4.1 Source Dataset Preparation

## Summary

P2.4.1 建立了第一批离线、版本化、可验证且可追溯的中国法律知识 Dataset。该变更仅涉及 Dataset、Dataset 验证测试与文档；未修改 Loader、Indexer、Retriever、Chroma、Agent Runtime 或 Contract RAG。

为了兼容 P2.2 已有模型和 Loader，每个文件使用顶层 `documents[]` 与 `articles[]`，而不是另建不兼容的 `document` 单对象格式。每个已核验文件包含一个 LegalDocument 和它绑定的 LegalArticle 列表。

## Dataset Coverage

| Dataset | Selected articles |
| --- | ---: |
| 中华人民共和国民法典（合同编选定条文） | 10 |
| 中华人民共和国个人信息保护法（选定条文） | 3 |
| 中华人民共和国数据安全法（选定条文） | 3 |
| **Total** | **16** |

范围覆盖合同成立与生效、格式条款、履行、抵销、合同解除、违约责任和赔偿，以及个人信息委托处理与数据安全义务。

## Source Policy

数据仅取自官方政府法律发布页面。本批来源页面均由中央网络安全和信息化委员会办公室发布，并标注来源为中国人大网。博客、不明转载和无权威来源文本不被接受。

`registry.json` 继续使用现有 Loader 支持的严格来源指针格式。`catalog.json` 作为不影响 Loader 的治理目录，记录 Dataset 版本、条文数量、READY 状态、官方来源、快照和创建日期。

## Schema

Verified Dataset 遵循 P2.2：

- LegalDocument 包含 ID、标题、文件类型和文号、发布机关、管辖区、公布/生效/失效日期、效力状态、来源 URL、来源快照、版本和内容哈希。
- LegalArticle 必须绑定 LegalDocument ID，并包含条文编号、标题、原文、版本、生效日期、来源 URL 和内容哈希。
- 原 N4.1 `sample_only` fixture 保留用于兼容测试，但不再进入当前 Registry。

## Provenance

每个 Dataset 保存官方 `source_url` 和本地 UTF-8 `source_snapshot`。快照记录来源、核验日期、选定范围和选定条文，统一以一个 LF 结束。

Hash 规则：

- Article：对 `content` 字段精确 UTF-8 字节计算 SHA-256。
- Document：对所引用快照文件完整字节计算 SHA-256。

验证测试会重新计算哈希、确认 Article 内容存在于对应快照，并确保 Registry 与 Catalog 的路径和条文数量一致。

## Validation Tests

新增测试覆盖：

- 3 份 verified Dataset 可经 P2.2 Loader/Validator 加载；
- Document 必填字段、效力状态、版本和官方来源；
- Article 编号、内容、Document 绑定及全局唯一 ID；
- 16 条范围总数与 Catalog 声明一致；
- Snapshot 路径限制、文件存在、稳定换行和可复现 SHA-256；
- Registry/Catalog 一致性；
- 禁止用户、凭据、合同或客户数据字段。

## Limitations

- 当前仅包含 16 条选定条文，不是法律全集。
- Dataset 状态和法律效力应在后续版本持续由权威来源复核。
- 本阶段未实现 Parser、自动下载、增量更新、Embedding、Vector Index 或 Chroma 写入。
- Verified Dataset 尚未接入生产 Retriever 或 Agent。
