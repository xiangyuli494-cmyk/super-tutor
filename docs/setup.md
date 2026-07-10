# Super Tutor 部署指南

## 环境要求

- Python 3.11+
- 网络连通（首次需下载模型）

## 快速启动

### 1. 创建虚拟环境

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 配置 API Key

从 [DeepSeek 开放平台](https://platform.deepseek.com) 获取 API Key，然后设置环境变量：

```bash
# Windows
set DEEPSEEK_API_KEY=sk-你的key

# macOS / Linux
export DEEPSEEK_API_KEY=sk-你的key
```

也可在项目根目录创建 `.env` 文件（需 `pip install python-dotenv`）：

```
DEEPSEEK_API_KEY=sk-你的key
```

### 4. 初始化数据库

```bash
python start.py init-db
```

### 5. 启动服务

终端 1 — 后端 API：

```bash
python start.py api
```

终端 2 — 数据看板：

```bash
python start.py dashboard
```

## 访问地址

| 服务 | 地址 |
|------|------|
| 对话界面 | http://localhost:9200 |
| 数据看板 | http://localhost:8501 |

## 首次使用

上传教材 → AI 自动提取知识点 → 练习答题 → 错题自动入库。

**首次上传会自动下载 Embedding 模型**（约 90MB，存于 `~/.cache/huggingface/`），仅需一次。国内用户已配置 hf-mirror.com 镜像加速。

## 常见问题

**Q: 上传超时？**
A: 检查 DEEPSEEK_API_KEY 是否有效，网络是否能访问 api.deepseek.com。

**Q: HuggingFace 下载失败？**
A: 项目已配置国内镜像 hf-mirror.com。如仍失败，手动设代理：`set HF_ENDPOINT=https://hf-mirror.com`。

