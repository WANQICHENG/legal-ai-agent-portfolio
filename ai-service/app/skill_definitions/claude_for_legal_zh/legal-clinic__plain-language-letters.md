---
name: legal-clinic.plain-language-letters
description: 参考：已弃用——常规信函请使用 `/client-letter`，实质性更新请使用 `/status client`。在 v2 重构中拆分为两个更聚焦的技能。保留为重定向以支持迁移。
version: '1.0'
---

> 来源：CSlawyer1985/claude-for-legal-ZH，Apache License 2.0。  
> 上游位置：`legal-clinic/skills/plain-language-letters/SKILL.md`。  
> 修改说明：仅转换 front matter、增加命名空间和来源标注；正文保持上游工作流内容。  
> 本定义仅用于后续集成准备，当前不会被 Agent 自动加载或执行。

# [已弃用] 通俗语言信函 → 参见 `/client-letter` 和 `/status client`

本技能在 v2 重构中已拆分：

- **常规信函**（预约确认、文件索取、简要"已提交"更新） → `skills/client-letter/` — 使用 `/client-letter [类型]`

- **实质性当事人状态更新** → `skills/status/` 当事人面向模式 — 使用 `/status client`

两者均适用 CLAUDE.md 中的通俗语言标准（阅读水平、无法律术语）。

完整工作流见各 SKILL.md 文件。
