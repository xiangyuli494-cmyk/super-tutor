# 对话聊天功能说明

## 职责
用户与 AI 助手的自然语言对话入口。接收用户问题 → Agent 调用工具 → SSE 流式返回。

## 交互流程
1. 用户输入文本，POST /api/ask
2. Agent 解析意图，决定是否调用工具
3. 工具调用时前端显示状态指示器（脉冲动画）
4. LLM 流式输出逐字符推送到前端
5. done 事件后对话持久化到 chat_messages

## SSE 事件协议
| t 值 | 含义 | 字段 |
|------|------|------|
| text | LLM 文本片段 | c: 内容 |
| tool_start | 开始调用工具 | name: 工具名 |
| tool_end | 工具完成 | name, output |
| done | 回合结束 | session_id |
| error | 出错 | c: 错误信息 |

## 涉及文件
- `backend/api/chat.py` — SSE 端点
- `backend/agent/factory.py` — Agent 创建
- `backend/agent/prompts.py` — 系统提示词
- `frontend/js/app.js` — SSE 解析
