# legal-ai-agent AI Service

独立的 Python FastAPI 服务，用于承载 `legal-ai-agent` 的法律 AI 能力。

当前阶段包含健康检查和 DeepSeek OpenAI 兼容聊天调用层，不包含 RAG、Embedding、ChromaDB、LangGraph、Agent 或文件上传。

## 环境要求

- Python 3.12+
- 不要将依赖安装到全局 Python 环境

## 创建虚拟环境

在 `ai-service` 目录执行：

```bash
python -m venv venv
source venv/bin/activate
```

Windows PowerShell 可使用：

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

## 安装依赖

```bash
python -m pip install -r requirements.txt
```

## 环境配置

复制示例配置并填写 DeepSeek API Key：

```bash
cp .env.example .env
```

```dotenv
DEEPSEEK_API_KEY=your-api-key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-v4-flash
```

`.env` 已被 Git 忽略，不要提交真实密钥。`DATABASE_URL` 和 `VECTOR_DB_PATH` 仅作为后续配置占位，当前不会连接这些服务。

## 启动服务

确保虚拟环境已激活，然后执行：

```bash
uvicorn app.main:app --reload
```

默认地址为 `http://127.0.0.1:8000`。

## 健康检查

```bash
curl http://localhost:8000/health
```

预期响应：

```json
{"status":"AI Service Running"}
```

## DeepSeek 聊天接口

```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"解释合同中的违约责任"}'
```

响应结构：

```json
{"answer":"模型生成的回答"}
```

该接口当前只是基础模型调用，不检索合同或法律资料，回答不构成法律意见。

## 运行测试

```bash
python -m unittest discover -s tests -v
```
