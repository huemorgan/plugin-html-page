# plugin-html-page

Share what Luna writes as a real web page. This plugin gives the agent one tool,
`publish_page`, that posts content to [html.page](https://html.page) and returns
a link you can open and send to anyone.

html.page serves two URLs for every page:

- `https://html.page/:id` — the rich, styled page (for humans/browsers)
- `https://html.page/:id.md` — an auto-derived markdown twin (for agents/scripts)

## When the agent uses it

- You want to **share** something with other people — a report, a doc, a summary,
  notes, a proposal.
- The output is **long or richly formatted** and reads better on its own page
  than inside the chat.
- You say things like *"send me a link"*, *"make this shareable"*, *"give me a
  page for this"*, or *"let me read this properly."*

## Tool

### `publish_page(html, title=None, markdown=None)`

- **`html`** (required) — the page content. A fragment like
  `<h1>Q3 Report</h1><p>…</p>` is fine; it gets wrapped in a clean, responsive,
  light/dark document. Pass a full `<html>` document to control styling yourself.
- **`title`** (optional) — page title used when wrapping a fragment.
- **`markdown`** (optional) — a hand-curated markdown twin. If omitted, html.page
  derives one automatically.

Returns:

```json
{
  "url": "https://html.page/aBcDeF",
  "markdown_url": "https://html.page/aBcDeF.md",
  "expires_at": "..."
}
```

On failure it returns an `{"error": "...", "detail": "..."}` dict instead of
raising.

## Configuration

None. html.page's publish endpoint is public, so this plugin needs **no API key**
and no vault dependency.

## Policy

`publish_page` is `ask` / `medium`: it creates a **public** URL from your content,
so Luna asks before publishing. The content is whatever the agent sends — review
it the same way you would before sharing a link.

## Develop

```bash
pip install -e ".[dev]"
pytest
```

Built against `luna_sdk` v0 — no `import luna.*`.

Source: https://github.com/huemorgan/plugin-html-page
