#!/usr/bin/env python3
"""
Builds the blog into ./_site from Markdown files in ./content.

    pip install markdown        # once
    python3 build.py            # build the site into _site/
    python3 build.py --drafts   # also include posts marked "draft: true"
    python3 -m http.server -d _site 8000   # preview at http://localhost:8000

Writing a post
--------------
Add a Markdown file to content/posts/. The file name becomes the URL, so
content/posts/my-first-post.md is published at /posts/my-first-post/.
Start the file with a front-matter block:

    ---
    title: My First Post
    date: 2026-12-07
    tags: [Machine Learning, Alignment]
    summary: One or two sentences shown on the homepage. (optional)
    draft: true            (optional: hides the post until removed)
    ---

    Write the post here in Markdown. Use ## and ### headings and the
    post gets a "Table of Contents" automatically.

Pushing to the main branch rebuilds and deploys the site through
.github/workflows/static.yml, so you never commit _site/.

The look is the hugo-PaperMod theme (MIT, see static/css/style.css).
"""

import html
import json
import math
import re
import shutil
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from email.utils import format_datetime
from pathlib import Path

import markdown

# --------------------------------------------------------------------------
# Site settings: edit these.
# --------------------------------------------------------------------------

SITE_TITLE = "Kindness."
BASE_URL = "https://kindness-e.github.io"
AUTHOR = "Kindness Ezekwe"
DESCRIPTION = "Notes on machine learning, AI alignment and reward hacking."

HOME_TITLE = "Hey! I&rsquo;m Kindness."
HOME_TEXT = (
    "I&rsquo;m an ML engineer at American Express. I write here to think out loud "
    "about AI alignment, reward hacking, and the unconventional path from finance into ML."
)

POSTS_PER_PAGE = 10

MENU = [
    ("Posts", "/"),
    ("Archive", "/archives/"),
    ("Search", "/search/"),
    ("Tags", "/tags/"),
    ("About", "/about/"),
]

SOCIAL = [
    ("Email", "mailto:kindnessezekwe@outlook.com", "email"),
    ("GitHub", "https://github.com/kindness-e", "github"),
    ("LinkedIn", "https://www.linkedin.com/in/kindness-ezekwe-7266771b3/", "linkedin"),
    ("X", "https://x.com/kindnessezek", "x"),
    ("RSS", "/index.xml", "rss"),
]

# Old page addresses, kept working by redirecting to their new home.
REDIRECTS = {
    "writing.html": "/",
    "learning.html": "/",
    "researching.html": "/posts/trust-signal-reward-hacking/",
    "reading.html": "/about/",
    "building.html": "/about/",
}

# --------------------------------------------------------------------------

ROOT = Path(__file__).parent
CONTENT = ROOT / "content"
STATIC = ROOT / "static"
OUT = ROOT / "_site"

ICONS = {
    "email": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 21" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z"></path><polyline points="22,6 12,13 2,6"></polyline></svg>',
    "github": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 19c-5 1.5-5-2.5-7-3m14 6v-3.87a3.37 3.37 0 0 0-.94-2.61c3.14-.35 6.44-1.54 6.44-7A5.44 5.44 0 0 0 20 4.77 5.07 5.07 0 0 0 19.91 1S18.73.65 16 2.48a13.38 13.38 0 0 0-7 0C6.27.65 5.09 1 5.09 1A5.07 5.07 0 0 0 5 4.77a5.44 5.44 0 0 0-1.5 3.78c0 5.42 3.3 6.61 6.44 7A3.37 3.37 0 0 0 9 18.13V22"></path></svg>',
    "linkedin": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 8a6 6 0 0 1 6 6v7h-4v-7a2 2 0 0 0-2-2 2 2 0 0 0-2 2v7h-4v-7a6 6 0 0 1 6-6z"></path><rect x="2" y="9" width="4" height="12"></rect><circle cx="4" cy="4" r="2"></circle></svg>',
    "x": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor"><path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z"></path></svg>',
    "rss": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 11a9 9 0 0 1 9 9"></path><path d="M4 4a16 16 0 0 1 16 16"></path><circle cx="5" cy="19" r="1"></circle></svg>',
}

THEME_INIT = """<script>
    if (localStorage.getItem("pref-theme") === "dark") {
        document.documentElement.dataset.theme = "dark";
    } else if (localStorage.getItem("pref-theme") === "light") {
        document.documentElement.dataset.theme = "light";
    } else if (window.matchMedia("(prefers-color-scheme: dark)").matches) {
        document.documentElement.dataset.theme = "dark";
    } else {
        document.documentElement.dataset.theme = "light";
    }
</script>"""

NOSCRIPT = """<noscript>
    <style>
        #theme-toggle, .top-link { display: none; }
        @media (prefers-color-scheme: dark) {
            :root {
                --theme: rgb(29, 30, 32); --entry: rgb(46, 46, 51); --primary: rgb(218, 218, 219);
                --secondary: rgb(155, 156, 157); --tertiary: rgb(65, 66, 68); --content: rgb(196, 196, 197);
                --code-block-bg: rgb(46, 46, 51); --code-bg: rgb(55, 56, 62); --border: rgb(51, 51, 51);
                color-scheme: dark;
            }
            .list { background: var(--theme); }
            .toc { background: var(--entry); }
        }
    </style>
</noscript>"""

THEME_TOGGLE = """<button id="theme-toggle" class="theme-toggle" accesskey="t" title="(Alt + T)" aria-label="Toggle theme">
                    <svg class="moon" xmlns="http://www.w3.org/2000/svg" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"></path></svg>
                    <svg class="sun" xmlns="http://www.w3.org/2000/svg" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="5"></circle><line x1="12" y1="1" x2="12" y2="3"></line><line x1="12" y1="21" x2="12" y2="23"></line><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"></line><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"></line><line x1="1" y1="12" x2="3" y2="12"></line><line x1="21" y1="12" x2="23" y2="12"></line><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"></line><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"></line></svg>
                </button>"""

SEARCH_ICON = '<svg xmlns="http://www.w3.org/2000/svg" width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"></circle><line x1="21" y1="21" x2="16.65" y2="16.65"></line></svg>'

TOP_LINK = '<a href="#top" id="top-link" class="top-link hidden" aria-label="go to top" title="Go to Top (Alt + G)" accesskey="g"><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="17 11 12 6 7 11"></polyline><polyline points="17 18 12 13 7 18"></polyline></svg></a>'


@dataclass
class Page:
    slug: str
    title: str
    date: date | None
    tags: list[str]
    summary: str
    body_html: str
    text: str
    toc: list = field(default_factory=list)
    draft: bool = False

    @property
    def url(self) -> str:
        return f"/posts/{self.slug}/"

    @property
    def reading_time(self) -> int:
        words = len(self.text.split())
        return max(1, (words + 212) // 213)


# ----------------------------- helpers -----------------------------------

def esc(s: str) -> str:
    return html.escape(s, quote=True)


def slugify(s: str) -> str:
    s = re.sub(r"[^\w\s-]", "", s.lower()).strip()
    return re.sub(r"[\s_]+", "-", s)


def fmt_date(d: date) -> str:
    return f"{d:%B} {d.day}, {d.year}"


def strip_tags(s: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", " ", s))


def parse_front_matter(raw: str, path: Path) -> tuple[dict, str]:
    if not raw.startswith("---"):
        return {}, raw
    try:
        _, fm, body = raw.split("---", 2)
    except ValueError:
        sys.exit(f"{path}: front matter starts with --- but never closes")
    meta = {}
    for line in fm.strip().splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            sys.exit(f"{path}: can't read front-matter line: {line!r}")
        key, value = line.split(":", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        meta[key.strip().lower()] = value
    return meta, body


def parse_tags(value: str) -> list[str]:
    value = value.strip().strip("[]")
    return [t.strip().strip("\"'") for t in value.split(",") if t.strip()]


def render_markdown(text: str) -> tuple[str, list]:
    md = markdown.Markdown(
        extensions=["extra", "toc", "sane_lists", "smarty"],
        extension_configs={"toc": {"toc_depth": "2-4"}},
    )
    body = md.convert(text)
    # PaperMod-style hover anchors on headings.
    body = re.sub(
        r'(<h([1-6]) id="([^"]+)">.*?)(</h\2>)',
        r'\1<a hidden class="anchor" aria-hidden="true" href="#\3">#</a>\4',
        body,
    )
    return body, md.toc_tokens


def load_page(path: Path) -> Page:
    meta, body = parse_front_matter(path.read_text(encoding="utf-8"), path)
    body_html, toc = render_markdown(body)
    text = strip_tags(body_html.replace('>#</a>', '></a>'))
    summary = meta.get("summary", "").strip()
    if not summary:
        words = text.split()
        summary = " ".join(words[:70]) + ("..." if len(words) > 70 else "")
    d = None
    if meta.get("date"):
        try:
            d = date.fromisoformat(meta["date"][:10])
        except ValueError:
            sys.exit(f"{path}: date must look like 2026-12-07, got {meta['date']!r}")
    return Page(
        slug=path.stem,
        title=meta.get("title", path.stem.replace("-", " ").title()),
        date=d,
        tags=parse_tags(meta.get("tags", "")),
        summary=summary,
        body_html=body_html,
        text=text,
        toc=toc,
        draft=meta.get("draft", "false").lower() == "true",
    )


def write(rel: str, content: str) -> None:
    path = OUT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


# ----------------------------- templates ---------------------------------

ACTIVE = ' class="active"'


def base(*, title: str, main: str, path: str, is_list: bool, description: str = DESCRIPTION,
         extra_scripts: str = "") -> str:
    page_title = SITE_TITLE if title == SITE_TITLE else f"{title} | {SITE_TITLE}"
    menu = "\n".join(
        f'            <li><a href="{url}" title="{name}"><span{ACTIVE if url == path else ""}>{name}</span></a></li>'
        for name, url in MENU
    )
    year = datetime.now().year
    return f"""<!DOCTYPE html>
<html lang="en" dir="auto" data-theme="auto">
<head>
<meta charset="utf-8">
<meta http-equiv="X-UA-Compatible" content="IE=edge">
<meta name="viewport" content="width=device-width, initial-scale=1, shrink-to-fit=no">
<title>{esc(strip_tags(page_title))}</title>
<meta name="description" content="{esc(strip_tags(description))}">
<meta name="author" content="{esc(AUTHOR)}">
<link rel="canonical" href="{BASE_URL}{path}">
<link rel="stylesheet" href="/css/style.css">
<link rel="icon" type="image/png" sizes="32x32" href="/assets/favicon-32.png">
<link rel="icon" type="image/png" sizes="192x192" href="/assets/favicon-192.png">
<link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">
<meta name="theme-color" content="#2e2e33">
<link rel="alternate" type="application/rss+xml" href="{BASE_URL}/index.xml" title="{esc(SITE_TITLE)}">
{NOSCRIPT}
{THEME_INIT}
</head>
<body{' class="list"' if is_list else ''} id="top">
<header class="header">
    <nav class="header-nav">
        <div class="logo">
            <a href="/" accesskey="h" title="{esc(SITE_TITLE)} (Alt + H)">{esc(SITE_TITLE)}</a>
            <div class="logo-switches">
                {THEME_TOGGLE}
            </div>
        </div>
        <ul id="menu" class="menu">
{menu}
        </ul>
    </nav>
</header>
<main class="main">
{main}
</main>
<footer class="footer">
    <span>&copy; {year} <a href="/">{esc(SITE_TITLE)}</a></span> &middot;
    <span>Theme based on <a href="https://github.com/adityatelange/hugo-PaperMod/" rel="noopener" target="_blank">PaperMod</a></span>
</footer>
{TOP_LINK}
<script src="/js/main.js"></script>
{extra_scripts}
</body>
</html>
"""


def post_meta(p: Page) -> str:
    parts = []
    if p.date:
        parts.append(f'<span title="{p.date.isoformat()}">Date: {fmt_date(p.date)}</span>')
    parts.append(f"<span>Estimated Reading Time: {p.reading_time} min</span>")
    parts.append(f"<span>Author: {esc(AUTHOR)}</span>")
    return "&nbsp;|&nbsp;".join(parts)


def entry(p: Page, extra_class: str = "") -> str:
    return f"""<article class="post-entry{extra_class}">
  <header class="entry-header">
    <h2 class="entry-hint-parent">{esc(p.title)}</h2>
  </header>
  <div class="entry-content">
    <p>{esc(p.summary)}</p>
  </div>
  <footer class="entry-footer">{post_meta(p)}</footer>
  <a class="entry-link" aria-label="post link to {esc(p.title)}" href="{p.url}"></a>
</article>"""


def toc_html(tokens: list) -> str:
    if not tokens:
        return ""

    def walk(items):
        out = ["<ul>"]
        for t in items:
            out.append(f'<li><a href="#{t["id"]}" aria-label="{t["name"]}">{t["name"]}</a>')
            if t["children"]:
                out.append(walk(t["children"]))
            out.append("</li>")
        out.append("</ul>")
        return "".join(out)

    return f"""<details class="toc">
    <summary accesskey="c" title="(Alt + C)">
        <span class="title">Table of Contents</span>
    </summary>
    <div class="inner">{walk(tokens)}</div>
</details>"""


def page_header(title: str, description: str = "") -> str:
    desc = f'\n  <div class="post-description">{description}</div>' if description else ""
    return f'<header class="page-header">\n  <h1>{title}</h1>{desc}\n</header>'


# ----------------------------- pages -------------------------------------

def build_home(posts: list[Page]) -> None:
    pages = [posts[i:i + POSTS_PER_PAGE] for i in range(0, len(posts), POSTS_PER_PAGE)] or [[]]
    social = "\n".join(
        f'        <a href="{url}" target="_blank" rel="noopener noreferrer me" title="{name}">{ICONS[icon]}</a>'
        for name, url, icon in SOCIAL
    )
    for n, chunk in enumerate(pages, start=1):
        parts = []
        if n == 1:
            parts.append(f"""<article class="first-entry home-info">
    <header class="entry-header">
        <h1>{HOME_TITLE}</h1>
    </header>
    <div class="entry-content md-content">
        <p>{HOME_TEXT}</p>
    </div>
    <footer class="entry-footer">
      <div class="social-icons">
{social}
      </div>
    </footer>
</article>""")
        parts.extend(entry(p) for p in chunk)
        if len(pages) > 1:
            links = []
            if n > 1:
                prev_url = "/" if n == 2 else f"/page/{n - 1}/"
                links.append(f'<a class="prev" href="{prev_url}">&laquo;&nbsp;Prev Page&nbsp;</a>')
            if n < len(pages):
                links.append(f'<a class="next" href="/page/{n + 1}/">Next Page&nbsp;&raquo;</a>')
            parts.append(f'<footer class="page-footer">\n  <nav class="pagination">\n    {"".join(links)}\n  </nav>\n</footer>')
        path = "/" if n == 1 else f"/page/{n}/"
        write("index.html" if n == 1 else f"page/{n}/index.html",
              base(title=SITE_TITLE, main="\n".join(parts), path=path, is_list=True))


def build_post(p: Page, newer: Page | None, older: Page | None) -> None:
    tags = "".join(f'<li><a href="/tags/{slugify(t)}/">{esc(t)}</a></li>' for t in p.tags)
    nav = ""
    if newer or older:
        links = ""
        if newer:
            links += f'<a class="prev" href="{newer.url}"><span class="title">&laquo; Prev</span><span>{esc(newer.title)}</span></a>'
        if older:
            links += f'<a class="next" href="{older.url}"><span class="title">Next &raquo;</span><span>{esc(older.title)}</span></a>'
        nav = f'<nav class="paginav">{links}</nav>'
    main = f"""<article class="post-single">
  <header class="post-header">
    <h1 class="post-title entry-hint-parent">{esc(p.title)}</h1>
    <div class="post-meta">{post_meta(p)}</div>
  </header>
  {toc_html(p.toc)}
  <div class="post-content md-content">{p.body_html}</div>
  <footer class="post-footer">
    <ul class="post-tags">{tags}</ul>
    {nav}
  </footer>
</article>"""
    write(f"posts/{p.slug}/index.html",
          base(title=p.title, main=main, path=p.url, is_list=False, description=p.summary))


def build_standalone(p: Page) -> None:
    main = f"""<article class="post-single">
  <header class="post-header">
    <h1 class="post-title">{esc(p.title)}</h1>
  </header>
  <div class="post-content md-content">{p.body_html}</div>
</article>"""
    write(f"{p.slug}/index.html", base(title=p.title, main=main, path=f"/{p.slug}/", is_list=False))


def build_archive(posts: list[Page]) -> None:
    out = [page_header("Archive")]
    years: dict[int, list[Page]] = {}
    for p in posts:
        years.setdefault(p.date.year, []).append(p)
    for year, ps in years.items():
        out.append(f'<div class="archive-year">\n  <h2 class="archive-year-header" id="{year}">'
                   f'<a class="archive-header-link" href="#{year}">{year}</a>'
                   f'<sup class="archive-count">&nbsp;{len(ps)}</sup></h2>')
        months: dict[str, list[Page]] = {}
        for p in ps:
            months.setdefault(f"{p.date:%B}", []).append(p)
        for month, mps in months.items():
            items = "\n".join(
                f'      <div class="archive-entry">\n        <h3 class="archive-entry-title entry-hint-parent">{esc(p.title)}</h3>\n'
                f'        <div class="archive-meta">{post_meta(p)}</div>\n'
                f'        <a class="entry-link" aria-label="post link to {esc(p.title)}" href="{p.url}"></a>\n      </div>'
                for p in mps
            )
            out.append(f'  <div class="archive-month">\n    <h3 class="archive-month-header" id="{year}-{month}">'
                       f'<a class="archive-header-link" href="#{year}-{month}">{month}</a>'
                       f'<sup class="archive-count">&nbsp;{len(mps)}</sup></h3>\n'
                       f'    <div class="archive-posts">\n{items}\n    </div>\n  </div>')
        out.append("</div>")
    write("archives/index.html", base(title="Archive", main="\n".join(out), path="/archives/", is_list=True))


def build_tags(posts: list[Page]) -> None:
    tags: dict[str, list[Page]] = {}
    names: dict[str, str] = {}
    for p in posts:
        for t in p.tags:
            s = slugify(t)
            names.setdefault(s, t)
            tags.setdefault(s, []).append(p)
    items = "\n".join(
        f'    <li><a href="/tags/{s}/">{esc(names[s])} <sup><strong><sup>{len(tags[s])}</sup></strong></sup> </a></li>'
        for s in sorted(tags, key=lambda s: names[s].lower())
    )
    main = page_header("Tags") + f'\n<ul class="terms-tags">\n{items}\n</ul>'
    write("tags/index.html", base(title="Tags", main=main, path="/tags/", is_list=True))
    for s, ps in tags.items():
        main = page_header(esc(names[s])) + "\n" + "\n".join(entry(p, " tag-entry") for p in ps)
        write(f"tags/{s}/index.html", base(title=names[s], main=main, path=f"/tags/{s}/", is_list=True))


def build_search(posts: list[Page]) -> None:
    main = page_header(f"Search&nbsp;{SEARCH_ICON}") + """
<div id="searchbox" class="searchbox">
    <input id="searchInput" disabled placeholder="Search &crarr;" aria-label="search" type="search" autocomplete="off" maxlength="64">
    <ul id="searchResults" class="searchResults" aria-label="search results"></ul>
</div>"""
    write("search/index.html", base(title="Search", main=main, path="/search/", is_list=True,
                                    extra_scripts='<script src="/js/search.js"></script>'))
    index = [
        {"title": p.title, "permalink": p.url, "summary": p.summary, "tags": p.tags,
         "content": " ".join(p.text.split())}
        for p in posts
    ]
    write("index.json", json.dumps(index, ensure_ascii=False))


def build_rss(posts: list[Page]) -> None:
    def pub(d: date) -> str:
        return format_datetime(datetime(d.year, d.month, d.day, tzinfo=timezone.utc))

    items = "\n".join(
        f"""    <item>
      <title>{esc(p.title)}</title>
      <link>{BASE_URL}{p.url}</link>
      <guid>{BASE_URL}{p.url}</guid>
      <pubDate>{pub(p.date)}</pubDate>
      <description>{esc(p.summary)}</description>
    </item>"""
        for p in posts[:20]
    )
    latest = pub(posts[0].date) if posts else ""
    write("index.xml", f"""<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>{esc(SITE_TITLE)}</title>
    <link>{BASE_URL}/</link>
    <description>{esc(DESCRIPTION)}</description>
    <language>en</language>
    <lastBuildDate>{latest}</lastBuildDate>
    <atom:link href="{BASE_URL}/index.xml" rel="self" type="application/rss+xml"/>
{items}
  </channel>
</rss>
""")


def build_404() -> None:
    write("404.html", base(title="404 Page not found", main='<div class="not-found">404</div>',
                           path="/404.html", is_list=False))


def build_redirects() -> None:
    for old, new in REDIRECTS.items():
        write(old, f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>{esc(BASE_URL + new)}</title>
<link rel="canonical" href="{BASE_URL}{new}"><meta name="robots" content="noindex">
<meta http-equiv="refresh" content="0; url={new}"></head></html>
""")


# ----------------------------- main --------------------------------------

def main() -> None:
    include_drafts = "--drafts" in sys.argv

    posts = []
    for path in sorted((CONTENT / "posts").glob("*.md")):
        p = load_page(path)
        if p.date is None:
            sys.exit(f"{path}: every post needs a date: line in its front matter")
        if p.draft and not include_drafts:
            continue
        posts.append(p)
    posts.sort(key=lambda p: (p.date, p.title), reverse=True)

    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(STATIC, OUT)
    (OUT / ".nojekyll").write_text("")

    build_home(posts)
    for i, p in enumerate(posts):
        newer = posts[i - 1] if i > 0 else None
        older = posts[i + 1] if i + 1 < len(posts) else None
        build_post(p, newer, older)
    build_archive(posts)
    build_tags(posts)
    build_search(posts)
    build_rss(posts)
    build_404()
    build_redirects()

    for path in sorted(CONTENT.glob("*.md")):
        build_standalone(load_page(path))

    print(f"Built {len(posts)} posts into {OUT.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
