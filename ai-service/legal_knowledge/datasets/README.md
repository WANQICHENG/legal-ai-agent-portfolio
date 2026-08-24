# Legal Knowledge datasets

本目录仅保存版本化、可校验的公共法律知识样本和 Registry，不保存用户合同、生产 Document ID、模型输入输出或凭据。

- `registry.json` 记录 Dataset 来源及本地文件引用，不嵌入全量法律文本。
- `laws/` 保存按来源拆分的法律条文 JSON。
- N4.1 数据均为离线 `sample_only` fixture，不会自动下载、联网更新或进入生产 Agent。

示例条文只用于验证 Schema、Loader 和 Validator。任何真实法律检索或产品使用前，必须从权威来源重新核验原文、公布日期、生效日期及效力状态。
