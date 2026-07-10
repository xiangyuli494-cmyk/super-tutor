# Super Tutor — AI 智能教学系统

## 快速启动

```bash
# 1. 创建虚拟环境
python -m venv .venv
.venv\Scripts\activate       # Windows
# source .venv/bin/activate  # macOS/Linux

# 2. 安装依赖
pip install -r requirements.txt

# 3. 设置 API Key（从 https://platform.deepseek.com 获取）
set DEEPSEEK_API_KEY=sk-你的key     # Windows
# export DEEPSEEK_API_KEY=sk-你的key  # macOS/Linux

# 4. 初始化数据库
python start.py init-db

# 5. 启动后端 API（终端1）
python start.py api

# 6. 启动数据看板（终端2）
python start.py dashboard
```

## 访问地址

- 对话界面：http://localhost:9200
- 数据看板：http://localhost:8501

## 首次使用

上传教材 → AI 自动提取知识点 → 出题练习 → 批改 → 错题自动入库。

首次上传会下载约 90MB 的 Embedding 模型（仅一次，存于 `~/.cache/huggingface/`）。
