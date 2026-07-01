"""plugin-html-page — share what the agent writes as a real web page.

A leaf plugin (one tool, no deps, no vault) authored against `luna_sdk` ONLY —
never `import luna.*`. It publishes HTML to html.page and returns a link the
user can open and share; html.page derives a markdown twin at `<url>.md` for
other agents to read.

The publish endpoint is public, so no credentials are required.
"""

from __future__ import annotations

import logging
from typing import Any

from luna_sdk import LunaPlugin, PluginContext, PluginManifest, ToolDef

from .publish import run_publish

log = logging.getLogger("plugin-html-page")


_PUBLISH_PAGE_DEF = ToolDef(
    name="publish_page",
    description=(
        "Publish content as a standalone web page on html.page and return a "
        "shareable link. Use this whenever the user wants to SHARE something "
        "with other people (a report, a doc, a summary, meeting notes, a "
        "proposal), or when the output is long / richly formatted and is better "
        "read on its own page than inside the chat. Also use it when the user "
        "says things like 'send me a link', 'make this shareable', 'give me a "
        "page for this', or 'let me read this properly'. Pass the content as "
        "`html` (a fragment is fine — it gets wrapped in a clean styled "
        "document). Returns `url` (the rich page for humans) and `markdown_url` "
        "(a readable twin for agents)."
    ),
    parameters={
        "type": "object",
        "properties": {
            "html": {
                "type": "string",
                "description": (
                    "The page content as HTML. A fragment (e.g. <h1>..</h1><p>..</p>) "
                    "is fine and will be wrapped in a clean, styled document. Pass a "
                    "full <html> document to control the styling yourself."
                ),
            },
            "title": {
                "type": "string",
                "description": "Optional page title (used when wrapping a fragment).",
            },
            "markdown": {
                "type": "string",
                "description": (
                    "Optional hand-curated markdown twin. If omitted, html.page "
                    "auto-derives the markdown version. Provide this to control "
                    "exactly what agents/scripts read at <url>.md."
                ),
            },
        },
        "required": ["html"],
    },
    policy="ask",
    risk_level="medium",
    timeout_seconds=45,
)


class HtmlPagePlugin(LunaPlugin):
    manifest = PluginManifest(
        name="plugin-html-page",
        shown_name="HTML Page",
        icon="file-code",
        image="assets/icon.png",
        version="0.1.2",
        description=(
            "Publish HTML/markdown to html.page and get a shareable link — for "
            "sharing reports, docs, and long output outside the chat."
        ),
        tools=[_PUBLISH_PAGE_DEF],
    )

    async def on_load(self, ctx: PluginContext) -> None:
        events = getattr(ctx, "events", None)

        async def _publish(
            html: str,
            title: str | None = None,
            markdown: str | None = None,
        ) -> dict[str, Any]:
            out = await run_publish(html, title=title, markdown=markdown)
            if events is not None:
                await events.emit(
                    "html_page.publish",
                    {"url": out.get("url"), "error": out.get("error")},
                )
            return out

        ctx.tool_registry.register(self.manifest.name, _PUBLISH_PAGE_DEF, _publish)
        log.info("html_page.tools_registered", extra={"tools": ["publish_page"]})
