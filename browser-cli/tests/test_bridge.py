"""Tests for the native messaging bridge."""

import asyncio
from typing import Any

from browser_cli.bridge import NativeMessagingBridge


def test_response_after_timeout_does_not_kill_bridge() -> None:
    """A late response must not raise: that would end the bridge process."""

    async def scenario() -> None:
        bridge = NativeMessagingBridge()
        future: asyncio.Future[Any] = asyncio.Future()
        bridge.pending_responses["1"] = future
        future.cancel()
        await bridge.handle_extension_message({"id": "1", "success": True})

    asyncio.run(scenario())
