"""Mirror the public notes site into notes/site, for the Notes page.

    python data/fetch_notes.py

Follows the site's own links from its home page. Safe to re-run: files are overwritten in
place, so run it again when the notes change.
"""

import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urldefrag, urljoin, urlsplit

BASE = "https://2494-gen-ai-cn.github.io/training/"
OUT = Path(__file__).resolve().parent.parent / "notes" / "site"
# Attributes in the pages, the schedule's JSON on the home page, and url() in the CSS.
LINK_RE = re.compile(r"""(?:href|src)\s*=\s*["']([^"'$]+)["']|"href":\s*"([^"]+)"|url\(["']?([^"')]+)""")


def fetch(url: str) -> tuple[str, bytes]:
    with urllib.request.urlopen(url, timeout=30) as response:
        return url, response.read()


def links(url: str, body: bytes) -> set[str]:
    if not url.endswith((".html", ".css")):
        return set()
    found = set()
    for groups in LINK_RE.findall(body.decode("utf-8")):
        target = urldefrag(urljoin(url, next(g for g in groups if g)))[0].split("?")[0]
        if target.startswith(BASE) and Path(urlsplit(target).path).suffix:
            found.add(target)
    return found


def main():
    todo, seen, size = {BASE + "index.html"}, set(), 0
    with ThreadPoolExecutor(8) as pool:
        while todo:
            seen |= todo
            pages = list(pool.map(fetch, sorted(todo)))
            todo = set()
            for url, body in pages:
                path = OUT / url.removeprefix(BASE)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(body)
                size += len(body)
                todo |= links(url, body) - seen
    print(f"Saved {len(seen)} files ({size / 1e6:.1f} MB) to {OUT}")


if __name__ == "__main__":
    main()
