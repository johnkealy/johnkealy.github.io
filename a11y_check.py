#!/usr/bin/env python3
"""Static WCAG 2.2 AA checks for the Lumentity site (no external dependencies).

Covers the automatable subset of WCAG 2.2 Level A/AA for this static site:
  1.1.1 non-text content (svg/iframe alternatives), 1.3.1 structure (headings,
  landmarks, skip link, labels), 1.4.3 contrast (computed from the CSS), 2.1.1/2.4.x
  keyboard & focus (hamburger aria-expanded/aria-controls, Escape close, focus-visible
  styles), 2.4.2/2.4.6 titles and headings, 2.4.7 focus visible, 2.4.11 focus not
  obscured (scroll padding), 2.5.8 target size (hamburger), 4.1.2 name/role/value.

Run:  python3 a11y_check.py
Exit code 0 = no failures found.
"""
import glob
import os
import re
import sys
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.abspath(__file__))
PAGES = sorted(
    glob.glob(os.path.join(ROOT, "*.html"))
    + glob.glob(os.path.join(ROOT, "services", "*.html"))
)
PAGES = [p for p in PAGES if os.path.basename(p) not in ("googlec07e148128108d7d.html",)]
# Draft page served as-is; the *.html glob above misses its -new suffix.
PAGES += [os.path.join(ROOT, "contact.html-new")]

# ---------------------------------------------------------------- contrast --

def _srgb(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

def _lum(hexc):
    hexc = hexc.lstrip("#")
    r, g, b = (int(hexc[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _srgb(r) + 0.7152 * _srgb(g) + 0.0722 * _srgb(b)

def contrast(fg, bg):
    a, b = _lum(fg), _lum(bg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)

def hexes(value):
    out = []
    for h in re.findall(r"#([0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})\b", value):
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        elif len(h) == 8:
            h = h[:6]
        out.append("#" + h)
    return out

# ------------------------------------------------------------ html parsing --

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input",
        "link", "meta", "param", "source", "track", "wbr"}


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.headings = []          # (level, text)
        self.svgs = []              # attrs dict
        self.iframes = []
        self.imgs = []
        self.links = []             # (attrs, text)
        self.buttons = []
        self.inputs = []
        self.ids = []
        self.has_main = False
        self.main_ids = []
        self.lang = None
        self.title = None
        self.viewport = False
        self._in_title = False
        self._cur_link = None
        self._cur_button = None
        self._cur_text = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang")
        if tag == "meta" and a.get("name") == "viewport":
            self.viewport = True
        if tag == "title":
            self._in_title = True
            self._title_text = []
        if tag == "main":
            self.has_main = True
            if a.get("id"):
                self.main_ids.append(a["id"])
        if a.get("id"):
            self.ids.append(a["id"])
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._cur_text = ("heading", int(tag[1]), [])
        if tag == "svg":
            self.svgs.append(a)
        if tag == "iframe":
            self.iframes.append(a)
        if tag == "img":
            self.imgs.append(a)
        if tag == "a":
            self._cur_link = (a, [])
        if tag == "button":
            self._cur_button = (a, [])
        if tag in ("input", "select", "textarea"):
            self.inputs.append(a)
        if tag not in VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.stack.pop()

    def handle_endtag(self, tag):
        if tag == "title" and self._in_title:
            self._in_title = False
            self.title = "".join(self._title_text).strip()
        if self._cur_text and self._cur_text[0] == "heading" and tag == "h%d" % self._cur_text[1]:
            self.headings.append((self._cur_text[1], "".join(self._cur_text[2]).strip()))
            self._cur_text = None
        if tag == "a" and self._cur_link:
            self.links.append((self._cur_link[0], "".join(self._cur_link[1]).strip()))
            self._cur_link = None
        if tag == "button" and self._cur_button:
            self.buttons.append((self._cur_button[0], "".join(self._cur_button[1]).strip()))
            self._cur_button = None
        if self.stack and self.stack[-1] == tag:
            self.stack.pop()

    def handle_data(self, data):
        if self._in_title:
            self._title_text.append(data)
        if self._cur_text:
            self._cur_text[2].append(data)
        if self._cur_link:
            self._cur_link[1].append(data)
        if self._cur_button:
            self._cur_button[1].append(data)

# ---------------------------------------------------------------- checks ---

BAD_LINK_TEXT = {"click here", "here", "read more", "more", "link", ""}

# (description, text-color, [backgrounds]) pairs used by the site's CSS.
# Gradients are evaluated against every stop (worst case wins).
def contrast_pairs(css):
    vars_ = {}
    m = re.search(r":root\s*\{([^}]*)\}", css)
    if m:
        for name, val in re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", m.group(1)):
            vars_[name] = val.strip()
    def resolve(v):
        m = re.fullmatch(r"\s*var\((--[\w-]+)\)\s*", v)
        if m:
            return vars_.get(m.group(1), v)
        return v
    pairs = [
        ("body text", "var(--ink)", ["var(--bg)"]),
        ("links", "var(--brand-light)", ["var(--bg)", "var(--card)"]),
        ("brand name / hamburger", "var(--brand)", ["var(--card)"]),
        ("nav links", "var(--ink)", ["var(--card)"]),
        ("nav CTA (btn-primary)", "#fff", ["var(--brand)"]),
        ("btn-primary hover", "#fff", ["var(--brand-light)"]),
        ("btn-gold text", "#1f2937", ["var(--gold)"]),
        ("btn-outline text", "var(--brand)", ["var(--card)"]),
        ("hero/cta heading", "#fff", ["#0b2545", "#003366", "#123f6d"]),
        ("hero eyebrow / em / stat strong", "var(--gold)", ["#0b2545", "#003366", "#123f6d"]),
        ("hero lede", "#dbe6f3", ["#0b2545", "#003366", "#123f6d"]),
        ("hero stat label", "#b9c9dc", ["#0b2545", "#123f6d"]),
        ("kicker", "var(--brand-light)", ["var(--bg)", "var(--card)"]),
        ("section h2", "var(--brand)", ["var(--bg)", "var(--card)"]),
        ("muted text", "var(--muted)", ["var(--bg)", "var(--card)"]),
        ("#334155 text", "#334155", ["var(--card)", "#eaf1f9"]),
        ("#475569 list text", "#475569", ["var(--card)"]),
        ("service-card arrow ::before", "var(--gold-dark)", ["var(--card)"]),
        ("person role (gold text)", "var(--gold-dark)", ["var(--card)"]),
        ("tag / avatar / tick ::before", "var(--brand)", ["#eaf1f9"]),
        ("case-top small", "#b9c9dc", ["var(--brand)"]),
        ("footer text & links", "#94a8c0", ["#0b1e33"]),
        ("footer headings & hover", "#fff", ["#0b1e33"]),
    ]
    out = []
    for desc, fg, bgs in pairs:
        fgv = resolve(fg)
        fg_hexes = hexes(fgv)
        if not fg_hexes:
            continue
        fg = fg_hexes[0]
        for bg in bgs:
            bg_hexes = hexes(resolve(bg))
            for bh in (bg_hexes or ["#ffffff"]):
                out.append((desc, fg, bh, contrast(fg, bh)))
    return out

def check(path):
    rel = os.path.relpath(path, ROOT)
    raw = open(path, encoding="utf-8").read()
    p = Page()
    p.feed(raw)
    css = "\n".join(re.findall(r"<style[^>]*>(.*?)</style>", raw, re.S))
    problems = []

    if not p.lang:
        problems.append("3.1.1: <html> missing lang attribute")
    if not p.title:
        problems.append("2.4.2: missing <title>")
    if not p.viewport:
        problems.append("1.4.10: missing viewport meta (reflow)")
    h1s = [h for h in p.headings if h[0] == 1]
    if len(h1s) != 1:
        problems.append(f"1.3.1/2.4.6: expected exactly one <h1>, found {len(h1s)}")
    prev = 0
    for lvl, text in p.headings:
        if prev and lvl > prev + 1:
            problems.append(f"1.3.1: heading level jumps h{prev} -> h{lvl} ('{text[:40]}')")
        prev = lvl

    if p.stack:
        problems.append(f"4.1.1/1.3.1: unbalanced markup, unclosed elements: {p.stack[:8]}")
    if not p.has_main:
        problems.append("1.3.1/2.4.1: no <main> landmark")
    elif "main" in p.stack:
        problems.append("1.3.1: <main> is never closed")
    skip = [a for a, t in p.links if a.get("href", "").startswith("#") and "skip" in (a.get("class") or "")]
    if not skip:
        problems.append("2.4.1: no skip link (a.skip-link) to bypass header")
    elif p.main_ids and skip[0]["href"][1:] not in p.main_ids:
        problems.append("2.4.1: skip link target #%s does not exist" % skip[0]["href"][1:])

    for i, a in enumerate(p.svgs):
        if a.get("aria-hidden") == "true":
            continue
        if a.get("role") == "img" and a.get("aria-label"):
            continue
        problems.append(f"1.1.1: svg #{i} has no aria-hidden/role+label: {str(a)[:80]}")
    for a in p.iframes:
        if not a.get("title"):
            problems.append(f"4.1.2: iframe without title: {a.get('src','')[:60]}")
    if "zf_div" in raw and 'f.title' not in raw:
        problems.append("4.1.2: JS-injected Zoho form iframe has no title set")
    for a in p.imgs:
        if "alt" not in a:
            problems.append("1.1.1: <img> missing alt")

    for a, text in p.buttons:
        name = text or a.get("aria-label") or ""
        if not name.strip():
            problems.append("4.1.2: <button> has no accessible name")
        if "hamburger" in (a.get("class") or "") and "aria-expanded" not in a:
            problems.append("4.1.2: hamburger button missing aria-expanded")
        if "hamburger" in (a.get("class") or "") and not a.get("aria-controls"):
            problems.append("4.1.2: hamburger button missing aria-controls")
    for a, text in p.links:
        name = (text or a.get("aria-label") or "").strip().lower()
        if name in BAD_LINK_TEXT:
            problems.append(f"2.4.4: link with unclear/empty text: href={a.get('href')}")

    for a in p.inputs:
        if a.get("type") in (None, "text", "email", "tel", "search", "url", "password", "number") or True:
            if a.get("type") == "hidden":
                continue
            if not (a.get("aria-label") or a.get("aria-labelledby") or a.get("id")):
                problems.append(f"3.3.2/4.1.2: input without label: {a.get('name') or a.get('type')}")

    dupes = {i for i in p.ids if p.ids.count(i) > 1}
    if dupes:
        problems.append(f"4.1.1: duplicate ids: {sorted(dupes)}")

    if "hamburger" in raw and "aria-expanded" in raw and "Escape" not in raw:
        problems.append("2.1.1: mobile menu not closable with Escape")
    if "hamburger" in raw and "aria-current" not in raw:
        problems.append("2.4.1: nav does not mark the current page (aria-current)")

    # CSS-level checks
    if ":focus-visible" not in css:
        problems.append("2.4.7: no :focus-visible styles defined")
    if "scroll-padding-top" not in css and "scroll-margin-top" not in css:
        problems.append("2.4.11: no scroll-padding/scroll-margin for sticky header")
    if "prefers-reduced-motion" not in css:
        problems.append("2.2.2/2.3.3: no prefers-reduced-motion handling")
    if ".skip-link" not in css:
        problems.append("2.4.1: skip link has no styles (never visible on focus)")
    if ".hamburger" in css and "min-height: 44px" not in css and "min-height:44px" not in css:
        problems.append("2.5.8: hamburger target not enlarged to >= 44px (24px min unmet)")

    for desc, fg, bg, r in contrast_pairs(css):
        if r < 4.5:
            problems.append(f"1.4.3: {desc} {fg} on {bg} = {r:.2f}:1 (< 4.5:1)")

    return rel, problems

def main():
    failures = 0
    for path in PAGES:
        rel, problems = check(path)
        if problems:
            failures += 1
            print(f"\n== {rel}")
            for pr in problems:
                print(f"   FAIL {pr}")
        else:
            print(f"OK   {rel}")
    print(f"\n{len(PAGES)} pages checked, {failures} with failures.")
    sys.exit(1 if failures else 0)

if __name__ == "__main__":
    main()
