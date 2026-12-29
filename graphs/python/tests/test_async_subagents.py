from unittest.mock import patch

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage

from src.agent import graph


def test_supervisor_offers_both_async_subagents():
    with patch.object(
        ChatAnthropic, "invoke", return_value=AIMessage(content="ok")
    ) as invoke:
        graph.invoke({"messages": [("user", "Hello")]})

    assert any(
        "subagent_type" in tool["input_schema"]["properties"]
        and "researcher" in tool["description"]
        and "coder" in tool["description"]
        for tool in invoke.call_args.kwargs["tools"]
    )
