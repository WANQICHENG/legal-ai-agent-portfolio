# Demo Guide

## Demo Overview

这是一个面向中国商事合同场景的 Legal AI Agent MVP。它展示从合同上传到风险报告、证据引用和合同助手问答的完整产品闭环。输出仅供学习、研究和辅助分析，不构成正式法律意见。

## Demo Flow

```text
Upload Contract
  ↓
Document Parsing
  ↓
Risk Analysis
  ↓
Evidence Binding
  ↓
Legal Analysis
  ↓
Contract Assistant
```

## Demo Environment

在各模块已配置本地环境变量和依赖的前提下启动：

### Frontend

```bash
cd frontend
npm run dev
```

### Backend

```bash
cd backend
./run-local.sh
```

### AI Service

```bash
cd ai-service
source venv/bin/activate
uvicorn app.main:app --reload
```

浏览器仅访问 Frontend。认证、合同访问控制与 AI Service 调用通过 Backend 完成；不要让浏览器直接访问内部 AI Service、向量库或模型服务。

## Demo Scenario

固定展示场景为 **contract review**，重点观察：

- Payment Risk：付款期限、付款条件和逾期付款风险。
- Renewal Risk：自动续期、通知期限和终止机制风险。
- Breach Risk：违约责任、违约金和责任限制风险。

## Demo Steps

1. **Login**：使用已配置的演示账号登录。
2. **Upload contract**：上传可解析的合同文件并发起审查。
3. **Wait analysis**：等待任务完成；页面会展示用户可理解的分析状态。
4. **View risk report**：查看结构化风险摘要、风险事项和修改建议。
5. **Open evidence**：从风险项打开合同依据，确认文件名、页码、Chunk 和原文引用。
6. **Ask contract assistant**：围绕当前合同提出付款、续期或违约责任问题。

不要将 Demo 输出视为正式法律意见；重大交易或争议事项必须由专业律师复核。
