import asyncio
from unittest.mock import AsyncMock, patch

import pytest

from src.middleware import completion_notifier as notifier

pytestmark = pytest.mark.asyncio


@pytest.fixture
def create_run():
    with patch.object(notifier, "get_client") as get_client:
        create = AsyncMock()
        get_client.return_value.runs.create = create
        yield create


async def test_next_callback_can_notify_after_failed_create(create_run):
    middleware = notifier.CompletionNotifierMiddleware("parent", "assistant")
    create_run.side_effect = [OSError("offline"), {}]
    state = {"messages": [{"content": "done"}]}

    await middleware.aafter_agent(state, None)
    assert create_run.await_count == 1
    await middleware.aafter_agent(state, None)
    assert create_run.await_count == 2
    await middleware.aafter_agent(state, None)
    assert create_run.await_count == 2


async def test_overlapping_callback_skips_send_until_cancellation(create_run):
    middleware = notifier.CompletionNotifierMiddleware("parent", "assistant")
    started = asyncio.Event()

    async def block_first_request(**kwargs):
        if not started.is_set():
            started.set()
            await asyncio.Future()
        return {}

    create_run.side_effect = block_first_request
    async with asyncio.timeout(5), asyncio.TaskGroup() as tasks:
        first = tasks.create_task(middleware.aafter_agent({}, None))
        await started.wait()
        await middleware.aafter_agent({}, None)
        create_run.assert_awaited_once()
        first.cancel()

    assert first.cancelled()
    await middleware.aafter_agent({}, None)
    assert create_run.await_count == 2


async def test_failed_notification_preserves_model_error(create_run, caplog):
    middleware = notifier.CompletionNotifierMiddleware("parent", "assistant")
    model_error = ValueError("model failed")
    send_error = OSError("offline")
    create_run.side_effect = [send_error, {}]

    with pytest.raises(ValueError) as exc:
        await middleware.awrap_model_call(None, AsyncMock(side_effect=model_error))

    assert exc.value is model_error
    assert any(r.exc_info and r.exc_info[1] is send_error for r in caplog.records)
    await middleware.aafter_agent({}, None)
    assert create_run.await_count == 2


@pytest.mark.parametrize("thread, assistant", [(None, "assistant"), ("parent", None)])
async def test_missing_parent_id_skips_notification(create_run, thread, assistant):
    middleware = notifier.CompletionNotifierMiddleware(thread, assistant)

    await middleware.aafter_agent({}, None)

    create_run.assert_not_awaited()
