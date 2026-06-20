"""Unit tests for plugin-html-page — the inner loop, no Luna runtime needed.

The manifest tests read the TOML data contract directly (no `luna_sdk` import,
which is provided by the Luna runtime). The logic tests exercise `publish.py`
via httpx.MockTransport (built-in) — no real network, no extra deps.

Run: `pip install -e ".[dev]" && pytest`
"""

from __future__ import annotations

import asyncio
import re
import tomllib
from pathlib import Path

import httpx
import pytest

from plugin_html_page import HtmlPagePlugin
from plugin_html_page.publish import ensure_document, run_publish

PKG = Path(__file__).resolve().parents[1] / "plugin_html_page"


def _client(handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def _manifest() -> dict:
    return tomllib.loads((PKG / "luna-plugin.toml").read_text())


# ---------------- manifest / data contract ----------------
def test_identity() -> None:
    m = _manifest()
    assert m["name"] == "plugin-html-page"
    assert m["entry"] == "plugin_html_page"
    assert m["sdk_version"] == "0"


def test_tool_count_matches_requires() -> None:
    m = _manifest()
    assert len(m["tools"]) == m["requires"]["tools"] == 1
    assert m["tools"][0]["name"] == "publish_page"


def test_manifest_and_code_versions_agree() -> None:
    toml_version = _manifest()["version"]
    init_src = (PKG / "__init__.py").read_text()
    code_version = re.search(r'version="([^"]+)"', init_src).group(1)
    assert toml_version == code_version


def test_manifest_matches_code_identity() -> None:
    assert HtmlPagePlugin.manifest.name == _manifest()["name"]
    assert HtmlPagePlugin.manifest.version == _manifest()["version"]


class _FakeToolRegistry:
    def __init__(self) -> None:
        self.tools: dict = {}

    def register(self, plugin_name, tool_def, handler, **kwargs) -> None:
        self.tools[tool_def.name] = handler


class _FakeContext:
    def __init__(self) -> None:
        self.tool_registry = _FakeToolRegistry()
        self.vault = None
        self.skill_registry = None
        self.events = None


def test_registers_publish_page_tool() -> None:
    ctx = _FakeContext()
    asyncio.run(HtmlPagePlugin().on_load(ctx))
    assert "publish_page" in ctx.tool_registry.tools


def test_no_core_imports_in_source() -> None:
    for py in PKG.rglob("*.py"):
        for line in py.read_text().splitlines():
            s = line.strip()
            if s.startswith(("import luna", "from luna")) and "luna_sdk" not in s:
                raise AssertionError(f"{py.name}: forbidden core import: {s}")


# ---------------- ensure_document ----------------
def test_fragment_is_wrapped_with_title() -> None:
    doc = ensure_document("<h1>Hi</h1>", title="My Report")
    assert "<!doctype html>" in doc.lower()
    assert "<title>My Report</title>" in doc
    assert "<h1>Hi</h1>" in doc


def test_full_document_passthrough() -> None:
    full = "<!DOCTYPE html><html><body><p>done</p></body></html>"
    assert ensure_document(full) == full


def test_title_is_escaped() -> None:
    doc = ensure_document("<p>x</p>", title="<script>")
    assert "<title>&lt;script&gt;</title>" in doc


# ---------------- run_publish ----------------
@pytest.mark.asyncio
class TestPublish:
    async def test_success_returns_url_and_markdown_twin(self) -> None:
        seen = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["url"] = str(req.url)
            seen["body"] = req.content.decode()
            return httpx.Response(
                200,
                json={"url": "https://html.page/aBcDeF", "expires_at": "2026-07-01"},
                headers={"content-type": "application/json"},
            )

        out = await run_publish("<h1>Report</h1>", client=_client(handler))
        assert out["url"] == "https://html.page/aBcDeF"
        assert out["markdown_url"] == "https://html.page/aBcDeF.md"
        assert out["expires_at"] == "2026-07-01"
        assert "html.page/api/publish" in seen["url"]
        assert "<h1>Report</h1>" in seen["body"]

    async def test_markdown_override_is_sent(self) -> None:
        seen = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["body"] = req.content.decode()
            return httpx.Response(200, json={"url": "https://html.page/x"})

        await run_publish("<p>x</p>", markdown="# Curated", client=_client(handler))
        assert "Curated" in seen["body"]

    async def test_empty_html_returns_error(self) -> None:
        out = await run_publish("   ")
        assert out["error"] == "empty html"

    async def test_http_error_is_caught(self) -> None:
        out = await run_publish(
            "<p>x</p>",
            client=_client(lambda r: httpx.Response(500, text="boom")),
        )
        assert out["error"] == "publish failed" and out["status"] == 500

    async def test_missing_url_in_response(self) -> None:
        out = await run_publish(
            "<p>x</p>",
            client=_client(lambda r: httpx.Response(200, json={"nope": True})),
        )
        assert out["error"] == "no url"

    async def test_network_error_is_caught(self) -> None:
        def handler(req: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("down")

        out = await run_publish("<p>x</p>", client=_client(handler))
        assert out["error"] == "request failed"
