---
name: legal-clinic.form-generation
description: 参考：已弃用——请使用 `/draft` 代替。本技能已在 v2 重构中并入 draft 技能，后者处理实践领域文件生成（含表格填充）。保留为重定向以支持迁移。
version: '1.0'
---

> 来源：CSlawyer1985/claude-for-legal-ZH，Apache License 2.0。  
> 上游位置：`legal-clinic/skills/form-generation/SKILL.md`。  
> 修改说明：仅转换 front matter、增加命名空间和来源标注；正文保持上游工作流内容。  
> 本定义仅用于后续集成准备，当前不会被 Agent 自动加载或执行。

# [已弃用] 表格生成 → 参见 `/draft`

本技能在 v2 重构中已并入 `skills/draft/`。`/draft` 命令处理所有诊所文件的初稿生成，包括表格填充（劳动仲裁申请书、离婚起诉状、人身保护令申请书等），附实践领域模板和管辖地感知的格式。

**请改用 `/draft [文件类型]`。**

完整工作流见 `skills/draft/SKILL.md`。
