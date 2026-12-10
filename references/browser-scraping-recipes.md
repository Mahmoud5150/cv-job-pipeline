# Browser-scraping recipes for job boards/aggregators

Depth for the cases where a plain `web_extract` can't read a page and an ATS
JSON API (see `ats-api-sourcing.md`) isn't available either.

## When web_extract refuses outright

If `web_extract` errors with "backend is search-only and cannot extract URL
content" (happens when the configured extract backend is `ddgs`), stop
retrying it on that URL. Two fixes, in order of preference:

1. **Switch the extract backend to Firecrawl** if the environment supports
   it (`web.extract_backend: firecrawl` in config, or the agent's
   equivalent setting) — Firecrawl's search+scrape combo (see
   `ats-api-sourcing.md`'s aggregator section and `cv_pipeline/
   firecrawl_search.py`) handles JS-rendered pages and anti-bot gates
   that a search-only backend never could, fixing this failure mode at
   the root instead of working around it per-URL. Needs a free API key
   from most cloud/sandboxed IPs — Firecrawl explicitly blocks keyless
   access from anything that "looks like a VPN or proxy."
2. **Open the page with `browser_exec` instead**, when no Firecrawl key
   is available:

```python
new_tab(url)
wait_for_load()
text = js("document.body.innerText")
```
This renders and reads any live page regardless of extract-backend config.

## Clicking into a JS single-page app with no `<a href>` cards

Glide-built directories and similar component grids use `role="button"` divs
with click handlers instead of real links — `document.querySelectorAll('a')`
finds nothing to click. Instead: find the element by its visible text, walk
up to the nearest ancestor with `getAttribute('role') === 'button'`, and call
`.click()` on that via `js()`, rather than `click_at_xy`. `DOM.getBoxModel`
coordinates are relative to the full rendered page, not the current
viewport/scroll position, so a coordinate click on an element below the fold
silently clicks the wrong spot — the `js()`-click approach sidesteps that
entirely.

**When the `.click()`/`dispatchEvent` trick reports success but nothing
navigates** (confirm by checking `document.location.href` is unchanged right
after), the site's framework is almost certainly rejecting the synthetic
event as untrusted (common with React's synthetic event system) — don't keep
retrying `js()`-side variations (native `.click()`, then a hand-built
`MouseEvent` with `bubbles:true`, both failed identically on one real Glide
site). The reliable fallback is real OS-level input: open the same URL with
`computer_use` against an actual browser window and click the card by
element index — genuine input events pass the trusted-event check that
synthetic DOM events fail. It's slower (one capture+click round trip per
card instead of a batch `js()` loop) but it is the one method proven to work
when the pure-JS approach silently no-ops.

## When the browser daemon itself is unreachable

If `browser_exec` times out on every call (not just one URL — `page_info()`
alone fails), stop retrying it. Fall back to `terminal`'s `curl` plus the
Wayback Machine `available` API (`archive.org/wayback/available?url=...`) for
a blocked or WAF-gated company career page — see the `blocked-page-recovery`
skill for the full recovery procedure.

## Static SPA with no live API at all (data baked into the JS bundle)

Before fighting scroll/pagination on a site that never shows a network
request for its data (check `page_info()`/dev-tools Network — zero XHR or
`fetch` calls on load or scroll), consider that the whole dataset may be
compiled directly into the JS bundle at build time — common on small
Vite/CRA/Next static sites with no backend, where the "list" component is
just rendering a plain in-memory array. Confirm by fetching the bundle
file(s) directly (`view-source`'s `<script src=...>` tags, or
`js("[...document.scripts].map(s=>s.src)")` to list them) and grep for the
data shape you expect:

```python
import re, requests
bundle = requests.get(bundle_url).text
# find every object literal that looks like a data record
matches = re.findall(r'\{"?name"?:\s*"[^"]+?".*?\}', bundle)
```

A plain regex match on JS object-literal syntax usually needs a small
amount of cleanup (unquoted keys, trailing commas) before `json.loads`
works — a light string-level fix-up (quote bare keys, strip trailing
commas) is more forgiving than strict JSON parsing for this. This is
almost always faster and more complete than scroll-scraping a virtualized
list rendered from that same array, because it is the full source array,
not a viewport-limited render of it — reach for it first when zero
data-fetching network calls fire for an otherwise JS-heavy listing site.

## Virtualized/windowed list panes that cap well below the stated count

A board shows "102 results" (or "45", "70") but a single capture of the
list pane only ever returns ~20-25 entries, and dragging the scrollbar or
dispatching wheel-scroll events doesn't load more — classic DOM
virtualization (react-window/react-virtuoso-style), where only the rows near
the current viewport actually exist in the DOM even though the container's
`scrollHeight` reports the full list's height.

**If the site paginates via a URL parameter (LinkedIn and most job boards
do), use that instead of fighting the scrollbar** — e.g. LinkedIn's
`&start=25`, `&start=50`. This is far more reliable than any scroll
simulation because it's a normal page load, not a virtualizer race.
**Gotcha: a facet filter passed directly in the initial URL can get
silently dropped on load** (confirmed on LinkedIn's `f_E=2` "Entry level"
filter — the first render ignores it and shows the unfiltered count). Apply
the filter once through the actual UI (open the Filters control, check the
level, click "Show results") — on LinkedIn this also rewrites the keyword
box itself (e.g. prepends "entry-level" to the search term), and that
rewritten `keywords=` value is what reliably carries the filter through
subsequent paginated URL fetches: build every following page as
`?keywords=entry-level+<role>&location=<loc>&start=<N>` rather than trying
to reconstruct the facet parameter directly.

**If the site has no URL pagination param (a plain scroll-triggered SPA),
drive the scroll programmatically via `browser_exec` instead of
`computer_use`** — a window-level `scroll` event is a normal DOM event that
react-virtualized libraries listen for, so (unlike a click) it does not need
a trusted/OS-level input to register:

```python
import time
results = {}
for y in range(0, total_scroll_height, 1200):   # ~1 viewport height per step
    js(f"window.scrollTo(0, {y}); window.dispatchEvent(new Event('scroll'));")
    time.sleep(0.4)
    results[y] = js("document.body.innerText")
```

Save each step's text keyed by offset, then parse all of them together
afterward (split on a marker that repeats once per entry — e.g. a button
label like "Mark applied" or "Apply now" — and dedupe by the parsed
identity field) rather than trying to extract clean data inline during the
scroll loop; the chunks overlap by design (each step's rendered window
includes some of the previous step's rows), so dedupe is required regardless
of step size.
