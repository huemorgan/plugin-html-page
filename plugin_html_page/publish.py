"""Core logic for publishing a page to html.page.

`run_publish` is a thin httpx wrapper around html.page's public publish endpoint
(`POST https://html.page/api/publish`). It never raises — it returns a result
dict or an `{"error": ...}` dict so the tool layer stays simple.

Bare HTML fragments are wrapped in a clean, self-contained document so shared
reports look good without the caller having to author full HTML. Callers that
already pass a complete document (`<html>...`) are left untouched.
"""

from __future__ import annotations

import html as _html
from typing import Any

import httpx

ENDPOINT = "https://html.page/api/publish"
USER_AGENT = "Luna/1.0 (AI Agent; +https://github.com/huemorgan/plugin-html-page)"
DEFAULT_TIMEOUT = 30.0
MAX_HTML = 2_000_000  # ~2 MB of HTML is plenty for a shared doc

_DOC_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
  :root {{ color-scheme: light dark; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica,
      Arial, sans-serif, "Apple Color Emoji", "Segoe UI Emoji";
    line-height: 1.65; max-width: 760px; margin: 0 auto; padding: 3rem 1.25rem 5rem;
    color: #1a1a1a; background: #fff;
  }}
  @media (prefers-color-scheme: dark) {{
    body {{ color: #e6e6e6; background: #0f0f0f; }}
    a {{ color: #8ab4f8; }}
    pre, code {{ background: #1c1c1c; }}
    hr {{ border-color: #333; }}
  }}
  h1, h2, h3 {{ line-height: 1.25; margin-top: 2rem; }}
  h1 {{ font-size: 2rem; }}
  a {{ color: #0b66c3; }}
  pre {{ background: #f4f4f4; padding: 1rem; border-radius: 8px; overflow-x: auto; }}
  code {{ background: #f4f4f4; padding: 0.15em 0.35em; border-radius: 4px; font-size: 0.9em; }}
  pre code {{ background: none; padding: 0; }}
  img {{ max-width: 100%; height: auto; }}
  table {{ border-collapse: collapse; width: 100%; }}
  th, td {{ border: 1px solid #ddd; padding: 0.5rem 0.75rem; text-align: left; }}
  blockquote {{ border-left: 4px solid #ddd; margin: 1rem 0; padding: 0.25rem 1rem; color: #555; }}
  hr {{ border: none; border-top: 1px solid #eee; margin: 2.5rem 0; }}
</style>
</head>
<body>
{body}
</body>
</html>
"""


def ensure_document(html_in: str, title: str | None = None) -> str:
    """Wrap a bare HTML fragment in a styled, self-contained document.

    If the input already looks like a full HTML document, return it unchanged.
    """
    lowered = html_in.lower()
    if "<html" in lowered or "<!doctype" in lowered:
        return html_in
    safe_title = _html.escape(title) if title else "Shared by Luna"
    return _DOC_TEMPLATE.format(title=safe_title, body=html_in)


async def run_publish(
    html_in: str,
    title: str | None = None,
    markdown: str | None = None,
    *,
    client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    """Publish HTML to html.page. Never raises — returns a result or error dict."""
    html_in = (html_in or "").strip()
    if not html_in:
        return {"error": "empty html", "detail": "Provide the HTML content to publish."}
    if len(html_in) > MAX_HTML:
        return {
            "error": "html too large",
            "detail": f"HTML is {len(html_in)} chars; limit is {MAX_HTML}.",
        }

    document = ensure_document(html_in, title)
    payload: dict[str, Any] = {"html": document}
    if markdown and markdown.strip():
        payload["markdown"] = markdown

    owns = client is None
    client = client or httpx.AsyncClient(
        timeout=DEFAULT_TIMEOUT, follow_redirects=True, max_redirects=5
    )
    try:
        resp = await client.post(
            ENDPOINT,
            json=payload,
            headers={"User-Agent": USER_AGENT, "Content-Type": "application/json"},
        )
        if resp.status_code >= 400:
            return {
                "error": "publish failed",
                "detail": f"html.page returned HTTP {resp.status_code}",
                "status": resp.status_code,
                "body": resp.text[:500],
            }
        try:
            data = resp.json()
        except ValueError:
            return {
                "error": "bad response",
                "detail": "html.page did not return JSON.",
                "body": resp.text[:500],
            }

        url = data.get("url")
        if not url:
            return {"error": "no url", "detail": "Response had no 'url' field.", "raw": data}

        out: dict[str, Any] = {
            "url": url,
            "markdown_url": f"{url.rstrip('/')}.md",
        }
        if data.get("expires_at"):
            out["expires_at"] = data["expires_at"]
        return out
    except httpx.HTTPError as exc:
        return {"error": "request failed", "detail": str(exc), "endpoint": ENDPOINT}
    finally:
        if owns:
            await client.aclose()
