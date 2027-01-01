"""End-to-end tests driving the extension in a throwaway headless Firefox."""

import os
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from selenium import webdriver

ROOT = Path(__file__).resolve().parent.parent

# Well below the 30s limits, so that a stalled command always fails.
PROMPT = 10.0

Result = subprocess.CompletedProcess[str]
Cli = Callable[..., Result]


class Handler(BaseHTTPRequestHandler):
    """Serve pages that link to /slow, which shows at once but never finishes."""

    def do_GET(self) -> None:
        """Serve one page."""
        if self.path == "/image":
            time.sleep(60)
        image = '<img src="/image">' if self.path == "/slow" else ""
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(f'<h1>{self.path}</h1><a href="/slow">link</a>{image}'.encode())


@pytest.fixture(scope="module")
def web() -> Iterator[str]:
    """Run a local web server."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.fixture(scope="module")
def cli(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Cli]:
    """Run browser-cli against a Firefox with its own HOME and runtime dir."""
    home = tmp_path_factory.mktemp("home")
    server = home / "browser-cli-server"
    server.write_text(f'#!/bin/sh\nexec "{sys.executable}" -m browser_cli.server\n')
    server.chmod(0o755)
    env = {
        "PATH": f"{home}:{os.environ['PATH']}",
        "HOME": str(home),
        "XDG_RUNTIME_DIR": str(home),
        "PYTHONPATH": str(ROOT),
    }

    def run(*args: str, code: str = "", timeout: float = PROMPT) -> Result:
        return subprocess.run(  # noqa: S603
            [sys.executable, "-m", "browser_cli", *args],
            input=code,
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=True,
        )

    run("--install-host")
    options = webdriver.FirefoxOptions()
    options.add_argument("-headless")
    options.binary_location = shutil.which("firefox") or ""
    service = webdriver.FirefoxService(shutil.which("geckodriver"), env=env)
    driver = webdriver.Firefox(options, service)
    with driver:
        driver.install_addon(str(ROOT / "extension"), temporary=True)
        deadline = time.monotonic() + PROMPT
        while not (home / "browser-cli.sock").exists():
            assert time.monotonic() < deadline, "bridge did not start"
            time.sleep(0.1)
        yield run


def open_tab(cli: Cli, url: str) -> str:
    """Open a page and return its tab ID."""
    return cli("--go", url).stdout.strip()


def heading(cli: Cli, tab: str) -> str:
    """Return the path of the page that a tab shows."""
    return cli(tab, code='get("h1")').stdout.strip()


def test_go_reuses_only_the_given_tab(cli: Cli, web: str) -> None:
    """Input meant for one site must not end up on another."""
    first = open_tab(cli, f"{web}/first")
    second = open_tab(cli, f"{web}/second")
    assert cli(second, "--go", f"{web}/third").stdout.strip() == second
    assert heading(cli, first) == "/first"
    assert heading(cli, second) == "/third"


def test_go_to_fragment(cli: Cli, web: str) -> None:
    """Navigating within a page loads nothing that could be waited for."""
    tab = open_tab(cli, f"{web}/first")
    cli(tab, "--go", f"{web}/first#section")


def test_go_to_slow_page(cli: Cli, web: str) -> None:
    """The caller needs the tab ID even if the page does not finish loading."""
    result = cli("--go", f"{web}/slow", timeout=40)
    assert "still loading" in result.stderr
    assert heading(cli, result.stdout.strip()) == "/slow"


def test_script_ends_with_its_page(cli: Cli, web: str) -> None:
    """Report the navigation, and accept commands before the new page has loaded."""
    tab = open_tab(cli, f"{web}/first")
    result = cli(tab, code='await click("a")\nawait wait(20000)')
    assert f"navigated to {web}/slow" in result.stdout
    assert heading(cli, tab) == "/slow"


def test_parallel_commands_keep_their_answers(cli: Cli, web: str) -> None:
    """All CLI processes share one bridge."""
    tab = open_tab(cli, f"{web}/first")
    with ThreadPoolExecutor() as pool:
        slow = pool.submit(cli, tab, code='await wait(2000)\n"slow"')
        time.sleep(1)
        assert cli(tab, code='"fast"').stdout.strip() == "fast"
        assert slow.result().stdout.strip() == "slow"
