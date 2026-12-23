"""Every built page fits a phone screen (run after `npm run build`).

Opens each page of site/dist/ in headless Chrome at iPhone width and fails if:

  - anything sticks out past the right edge, so the page scrolls sideways (the
    2026 week 15 odds table did this: one wide table stretched the whole column);
  - a table in a newsletter story needs sideways scrolling to be read. Fix it by
    tightening the CSS, or decide with Matt: drop a column, shorten the headers, or
    accept the scroll and list the issue in ALLOWED_SCROLLING_TABLES.

Needs Playwright (`pip install playwright` then `python -m playwright install
chromium`); skipped if it or the built site is missing.
"""

import functools
import http.server
import threading

import pytest

from conftest import DIST

sync_api = pytest.importorskip("playwright.sync_api")

pytestmark = pytest.mark.skipif(not (DIST / "index.html").is_file(), reason="site/dist isn't built")

PHONE = {"width": 375, "height": 812}  # the narrowest common iPhone (mini / SE size)

# Newsletter slugs whose story tables may scroll sideways on a phone (agreed with Matt).
ALLOWED_SCROLLING_TABLES: set[str] = set()

# What sticks out past the screen, deepest elements first, ignoring anything inside a
# box that scrolls on its own (those are allowed to be wider than the screen).
OVERFLOW_JS = """() => {
  const w = document.documentElement.clientWidth;
  const out = [];
  if (document.documentElement.scrollWidth <= w + 1) return out;
  const scrolls = (el) => { for (let p = el.parentElement; p; p = p.parentElement) {
      const ox = getComputedStyle(p).overflowX;
      if (ox === 'auto' || ox === 'scroll' || ox === 'hidden') return true; } return false; };
  const name = (el) => el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') +
      (el.classList.length ? '.' + [...el.classList].filter(c => !c.startsWith('astro-')).join('.') : '');
  for (const el of document.body.querySelectorAll('*')) {
    const r = el.getBoundingClientRect();
    if (r.width && r.right > w + 1 && !scrolls(el) && ![...el.children].some(c => c.getBoundingClientRect().right > w + 1))
      out.push(`${name(el)} (right edge ${Math.round(r.right)}px)`);
  }
  return out.slice(0, 5);
}"""

TABLES_JS = """() => [...document.querySelectorAll('.body .table-wrap')]
  .filter(t => t.scrollWidth > t.clientWidth + 1)
  .map(t => `table "${(t.querySelector('th')?.closest('tr')?.innerText || '').replace(/\\s+/g, ' ').trim()}"
     needs ${t.scrollWidth}px, has ${t.clientWidth}px`)"""


def page_urls() -> list[str]:
    urls = []
    for p in sorted(DIST.rglob("*.html")):
        rel = p.relative_to(DIST).as_posix()
        if rel == "404.html" or rel.endswith("/email/index.html"):  # emails are fixed-width HTML for mail apps
            continue
        urls.append("/" + rel.removesuffix("index.html"))
    return urls


@pytest.fixture(scope="module")
def site():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    handler = functools.partial(Quiet, directory=str(DIST))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.fixture(scope="module")
def phone():
    with sync_api.sync_playwright() as pw:
        try:
            browser = pw.chromium.launch()
        except Exception as e:  # browser not downloaded
            pytest.skip(f"Playwright's Chromium isn't installed: {e}")
        page = browser.new_page(viewport=PHONE, device_scale_factor=1, is_mobile=True, has_touch=True)
        page.route("**/*", lambda r: r.abort() if r.request.resource_type == "media" else r.continue_())
        yield page
        browser.close()


def test_every_page_fits_a_phone(site, phone):
    problems = {}
    for url in page_urls():
        phone.goto(site + url, wait_until="load")
        phone.evaluate("document.fonts.ready")
        if bad := phone.evaluate(OVERFLOW_JS):
            problems[url] = bad
    assert not problems, "pages wider than a phone screen:\n" + "\n".join(
        f"  {u}: {', '.join(b)}" for u, b in problems.items())


def test_newsletter_tables_fit_a_phone(site, phone):
    problems = {}
    for url in page_urls():
        slug = url.strip("/").removeprefix("times/")
        if not url.startswith("/times/") or "/" in slug or not slug or slug in ALLOWED_SCROLLING_TABLES:
            continue
        phone.goto(site + url, wait_until="load")
        phone.evaluate("document.fonts.ready")
        if bad := phone.evaluate(TABLES_JS):
            problems[slug] = bad
    assert not problems, "newsletter tables that scroll sideways on a phone:\n" + "\n".join(
        f"  {s}: {'; '.join(b)}" for s, b in problems.items())
