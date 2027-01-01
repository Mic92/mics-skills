"""Browser CLI client - Unix socket client for browser automation."""

import asyncio
import json
import logging
import uuid
from typing import Any

from browser_cli.browsh import is_running as browsh_is_running
from browser_cli.browsh import start as browsh_start
from browser_cli.errors import BrowserConnectionError, CommandError
from browser_cli.paths import get_socket_path

logger = logging.getLogger(__name__)


class BrowserClient:
    """Unix socket client for browser automation."""

    def __init__(
        self,
        socket_path: str | None = None,
        firefox_path: str | None = None,
    ) -> None:
        """Initialize the browser CLI client."""
        if socket_path:
            self.socket_path = socket_path
        else:
            self.socket_path = str(get_socket_path())

        self.firefox_path = firefox_path

    async def send_command(
        self,
        command: str,
        params: dict[str, Any] | None = None,
        tab_id: str | None = None,
    ) -> dict[str, Any]:
        """Send command to browser and wait for response."""
        # The bridge tells concurrent CLI processes apart only by this ID.
        message_id = uuid.uuid4().hex

        message: dict[str, Any] = {
            "command": command,
            "params": params or {},
            "id": message_id,
        }

        if tab_id:
            message["tabId"] = tab_id

        try:
            reader, writer = await asyncio.open_unix_connection(
                self.socket_path,
                limit=10 * 1024 * 1024,  # 10MB for screenshots
            )

            writer.write((json.dumps(message) + "\n").encode("utf-8"))
            await writer.drain()

            response_line = await reader.readline()
            if not response_line:
                msg = "No response from server"
                raise CommandError(msg)

            response = json.loads(response_line.decode("utf-8").strip())

            writer.close()
            await writer.wait_closed()

            if response.get("id") == message_id:
                if response.get("success"):
                    result: dict[str, Any] = response.get("result", {})
                    return result
                error_msg = response.get("error", "Unknown error")
                raise CommandError(error_msg) from None

            msg = f"Invalid response ID. Expected: {message_id}, Got: {response.get('id')}"
            raise CommandError(msg)

        except (ConnectionRefusedError, FileNotFoundError) as e:
            # Try auto-starting browsh as a headless backend
            if await self._try_auto_start():
                return await self.send_command(command, params, tab_id)

            msg = (
                "Cannot connect to browser extension. Make sure:\n"
                "1. Firefox/LibreWolf is running with the browser-cli extension, or\n"
                "2. browsh is installed for headless mode\n"
                f"\nSocket path: {self.socket_path}"
            )
            raise BrowserConnectionError(msg) from e

    async def _try_auto_start(self) -> bool:
        """Try to auto-start browsh as a headless backend.

        Returns True if browsh was started successfully.
        """
        try:
            if browsh_is_running():
                return False  # Already running but socket failed — real error

            logger.info("No browser connected, starting browsh headless backend...")
            browsh_start(firefox_path=self.firefox_path)
        except (FileNotFoundError, TimeoutError, RuntimeError) as e:
            logger.debug("Auto-start failed: %s", e)
            return False
        else:
            return True

    async def exec_js(
        self,
        code: str,
        tab_id: str | None = None,
    ) -> dict[str, object] | list[object] | str | int | float | bool | None:
        """Execute JavaScript code in the browser and return result."""
        result = await self.send_command("exec", {"code": code}, tab_id)
        js_result: dict[str, object] | list[object] | str | int | float | bool | None = result.get(
            "result",
        )
        return js_result

    async def list_tabs(self) -> list[dict[str, Any]]:
        """List all managed tabs."""
        result = await self.send_command("list-tabs")
        tabs: list[dict[str, Any]] = result.get("tabs", [])
        return tabs
