"""冒烟测试：验证 Agent factory 和 chat API 编译通过"""
import sys
sys.path.insert(0, '.')


def test_factory_no_checkpointer():
    from backend.agent.factory import create_tutor_agent
    from langchain_openai import ChatOpenAI
    agent = create_tutor_agent(ChatOpenAI(model='test', api_key='test'))
    assert 'CompiledStateGraph' in type(agent).__name__


def test_chat_imports():
    from backend.api.chat import ask, AskRequest, _sse_text, _sse_done
    assert ask is not None
