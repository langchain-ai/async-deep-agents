from unittest.mock import ANY, AsyncMock, patch

import pytest
from langchain_core.runnables import RunnableConfig
from langgraph.runtime import Runtime

from src.middleware import completion_notifier as notifier

FLAT = {"parent_thread_id": "flat-t", "parent_assistant_id": "flat-a"}
NESTED = {"deepagents_parent": {"thread_id": "nested-t", "assistant_id": "nested-a"}}
METADATA = {"parent_thread_id": "meta-t", "parent_assistant_id": "meta-a"}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("configurable", "metadata", "expected"),
    [
        ({**FLAT, **NESTED}, METADATA, ("flat-t", "flat-a")),
        (NESTED, METADATA, ("nested-t", "nested-a")),
        ({"parent_thread_id": "", **NESTED}, {}, ("nested-t", "nested-a")),
        (
            {"thread_id": "child", "assistant_id": "coder"},
            METADATA,
            ("meta-t", "meta-a"),
        ),
        ({"parent_assistant_id": "flat-a", **NESTED}, METADATA, None),
        ({"deepagents_parent": {"thread_id": "nested-t"}}, METADATA, None),
        ({"deepagents_parent": {}}, METADATA, None),
        ({"assistant_id": "coder"}, {"parent_thread_id": "meta-t"}, None),
        ({}, {}, None),
    ],
)
async def test_completion_notifies_only_one_complete_parent(
    configurable, metadata, expected
):
    config = RunnableConfig(configurable=configurable, metadata=metadata)
    middleware = notifier.build_completion_notifier(
        *notifier.get_parent_ids(config), subagent_name="researcher"
    )
    with patch.object(notifier, "get_client") as get_client:
        create = get_client.return_value.runs.create = AsyncMock()
        await middleware.aafter_agent({"messages": []}, Runtime())

    if expected is None:
        create.assert_not_called()
    else:
        create.assert_awaited_once_with(
            thread_id=expected[0], assistant_id=expected[1], input=ANY
        )
