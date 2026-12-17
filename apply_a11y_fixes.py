#!/usr/bin/env python3
"""Apply WCAG 2.2 AA fixes to every Lumentity page (stdlib only, idempotent).

Run from the repo root:  python3 apply_a11y_fixes.py

Fixes applied per page:
  2.4.1  skip link + <main> landmark wrapping header..footer content
  4.1.2  hamburger aria-expanded/aria-controls + nav id; new menu script with
         Escape-to-close, focus return, and aria-current on the current page
  1.1.1  decorative svgs get aria-hidden; chaos-logo gets role="img"
  4.1.2  GTM noscript iframe title; Zoho form iframe title (contact pages)
  2.4.7  :focus-visible styles; 2.4.11 scroll-padding/margin for sticky header;
         2.2.2/2.3.3 prefers-reduced-motion; 2.5.8 hamburger enlarged to 44px
  1.4.3  --gold-dark (#8A6A00) for gold text on light backgrounds; --muted
         darkened to #5A6B7E for contrast margin
  1.3.1  footer/assurance h4 -> h3; work.html case-study h3 -> h2;
         contact pages get a page-hero with the missing <h1> plus a labelled
         form heading above the Zoho embed
  2.4.6  accessibility.html copy updated WCAG 2.1 -> 2.2
"""
import glob
import os
import re

ROOT = os.path.dirname(os.path.abspath(__file__))
PAGES = sorted(
    glob.glob(os.path.join(ROOT, "*.html"))
    + glob.glob(os.path.join(ROOT, "services", "*.html"))
)
PAGES = [p for p in PAGES if os.path.basename(p) != "googlec07e148128108d7d.html"]
# Draft page served as-is; the *.html glob above misses its -new suffix.
PAGES += [os.path.join(ROOT, "contact.html-new")]

CONTACT_FILES = {"contact.html", "contact.html-new"}

NEW_MENU_SCRIPT = r"""<script>
  (function () {
    var btn = document.querySelector('.hamburger');
    var nav = document.querySelector('.main-nav');
    if (!btn || !nav) { return; }
    function setMenu(open) {
      nav.classList.toggle('active', open);
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
    }
    btn.addEventListener('click', function () {
      setMenu(!nav.classList.contains('active'));
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && nav.classList.contains('active')) {
        setMenu(false);
        btn.focus();
      }
    });
    // Close the menu after following one of its links
    nav.querySelectorAll('a').forEach(function (link) {
      link.addEventListener('click', function () { setMenu(false); });
    });
    // Highlight the current page in the nav
    var path = location.pathname.replace(/\/$/, '').replace(/\.html$/, '') || '/';
    nav.querySelectorAll('a').forEach(function (link) {
      var href = link.getAttribute('href');
      if (!href || href.charAt(0) !== '/') { return; }
      var target = href.replace(/\/$/, '').replace(/\.html$/, '') || '/';
      if (path === target || (target !== '/' && path.indexOf(target + '/') === 0)) {
        link.setAttribute('aria-current', 'page');
      }
    });
  })();
</script>"""

A11Y_CSS = r"""
    /* ---- Accessibility (WCAG 2.2 AA) ---- */
    html { scroll-padding-top: 90px; }
    [id] { scroll-margin-top: 90px; }
    .skip-link {
      position: absolute;
      left: -10000px;
      top: 0;
      z-index: 200;
      background: var(--brand);
      color: #fff;
      padding: 12px 18px;
      border-radius: 0 0 8px 0;
      font-weight: 700;
    }
    .skip-link:focus { left: 0; color: #fff; outline: 3px solid var(--gold); }
    #main-content:focus { outline: none; }
    a:focus-visible, button:focus-visible, summary:focus-visible,
    input:focus-visible, select:focus-visible, textarea:focus-visible, iframe:focus-visible {
      outline: 3px solid currentColor;
      outline-offset: 2px;
      border-radius: 4px;
    }
    .hamburger { min-width: 44px; min-height: 44px; padding: 10px; line-height: 1; }
    @media (prefers-reduced-motion: reduce) {
      *, *::before, *::after {
        animation-duration: 0.01ms !important;
        animation-iteration-count: 1 !important;
        transition-duration: 0.01ms !important;
        scroll-behavior: auto !important;
      }
    }
"""

CONTACT_HERO = r"""
<div class="page-hero">
  <div class="container">
    <div class="eyebrow">Contact</div>
    <h1>Start a conversation about your mission</h1>
    <p class="lede">
      Tell us what you're working on and what's in the way — we'll reply with honest
      thoughts, whether or not it turns into a project.
    </p>
  </div>
</div>
"""


def fix(raw, name):
    report = []
    if 'id="main-content"' in raw and "setMenu" in raw:
        return raw, [("already applied", 0)]

    def rep(label, pattern, repl, count=0, flags=0):
        nonlocal raw
        raw, n = re.subn(pattern, repl, raw, count=count, flags=flags)
        report.append((label, n))

    # 2.4.1: skip link as the first element in <body>
    rep("skip-link", r"(<body[^>]*>)",
        lambda m: m.group(1) + '\n  <a class="skip-link" href="#main-content">Skip to main content</a>',
        count=1)
    # 2.4.1: <main> landmark wraps everything between header and footer
    rep("main open", r"(</header>)",
        lambda m: m.group(1) + '\n\n<main id="main-content" tabindex="-1">', count=1)
    rep("main close", r'(<footer class="site-footer">)',
        lambda m: "</main>\n\n" + m.group(1), count=1)

    # 2.4.6: contact pages lost their hero/<h1> when the Zoho embed was added
    if name in CONTACT_FILES and "<h1>" not in raw:
        raw = raw.replace('<main id="main-content" tabindex="-1">',
                          '<main id="main-content" tabindex="-1">' + CONTACT_HERO, 1)
        report.append(("contact hero h1", 1))
    else:
        report.append(("contact hero h1", 0))

    # 4.1.2: hamburger button state + controlled nav
    rep("hamburger aria", r'<button class="hamburger" aria-label="Toggle menu">',
        '<button class="hamburger" aria-label="Toggle menu" aria-expanded="false" aria-controls="site-nav">',
        count=1)
    rep("nav id", r'<nav class="main-nav" aria-label="Main navigation">',
        '<nav class="main-nav" id="site-nav" aria-label="Main navigation">', count=1)

    # 1.1.1: svg alternatives
    rep("logo svg aria-hidden",
        r'<svg width="40" height="40" viewBox="0 0 100 100" aria-label="Lumentity logo mark">',
        '<svg width="40" height="40" viewBox="0 0 100 100" aria-hidden="true" focusable="false">', count=1)
    rep("26px icons aria-hidden", r'<svg width="26" height="26" viewBox="0 0 24 24"',
        '<svg width="26" height="26" viewBox="0 0 24 24" aria-hidden="true" focusable="false"')
    rep("chaos-logo role", r'(<svg class="chaos-logo"[^>]*?)>',
        lambda m: m.group(1) + ' role="img">')

    # 4.1.2: GTM noscript iframe title
    rep("gtm iframe title", r'(style="display:none;visibility:hidden")(></iframe>)',
        r'\1 title="Google Tag Manager"\2')

    # 2.1.1/4.1.2: menu script with Escape close, focus return, aria-current
    rep("menu script", r"<script>\s*document\.querySelector\('\.hamburger'\)[\s\S]*?</script>",
        lambda m: NEW_MENU_SCRIPT, count=1)

    # 2.4.7 / 2.4.11 / 2.2.2 / 2.5.8: CSS additions
    rep("a11y css", r"(</style>)", lambda m: A11Y_CSS + m.group(1), count=1)

    # 1.4.3: palette — dark gold for light backgrounds, more muted margin
    rep("--gold-dark", r"^(\s*)(--gold:\s*#FFC107;)",
        lambda m: m.group(0) + "\n" + m.group(1) + "--gold-dark: #8A6A00;",
        count=1, flags=re.M)
    rep("--muted darker", r"--muted:\s*#64748b;", "--muted: #5A6B7E;", count=1)

    # 1.4.3: gold text on white -> gold-dark
    rep("person-card role color", r"(\.person-card \.role \{[^}]*?color:\s*)var\(--gold\)",
        lambda m: m.group(1) + "var(--gold-dark)")
    rep("service-card arrow color", r"(\.service-card ul li::before \{[^}]*?color:\s*)var\(--gold\)",
        lambda m: m.group(1) + "var(--gold-dark)")

    # 1.3.1: h4 -> h3 in footer and contact assurance (markup + CSS selectors)
    n_h4 = raw.count("<h4>")
    if n_h4:
        raw = raw.replace("<h4>", "<h3>").replace("</h4>", "</h3>")
        raw = raw.replace(".footer-grid h4", ".footer-grid h3")
        raw = raw.replace(".assurance .item h4", ".assurance .item h3")
    report.append(("h4 -> h3 (markup+css)", n_h4))

    # 1.3.1: work.html case-study h3 -> h2 (fixes the h1 -> h3 jump)
    if name == "work.html":
        rep("case-study h3 markup", r'(<div class="case-top">[^<]*</div>\s*)<h3>([^<]*)</h3>',
            lambda m: m.group(1) + "<h2>" + m.group(2) + "</h2>")
        rep("case-study h3 css", r"\.case-study h3\b", ".case-study h2")

    # contact pages: heading + note above the Zoho mount point; iframe title
    if name in CONTACT_FILES:
        rep("zf form heading", r'(<div class="contact-form zf-wrap">\s*\n)(\s*)<div id="zf_div',
            lambda m: (m.group(1) + m.group(2) + '<h2>Send us a message</h2>\n'
                       + m.group(2) + '<p class="form-note">Use the form below, or write to us directly at '
                       + 'talk@lumentity.com — it lands in our inbox and a senior person replies, '
                       + 'usually within one business day.</p>\n'
                       + m.group(2) + '<div id="zf_div'),
            count=1)
        rep("zoho iframe title", r'^(\s*)(f\.style\.border = "none";)',
            lambda m: m.group(0) + '\n' + m.group(1) + 'f.title = "Lumentity contact form";',
            count=1, flags=re.M)

    # accessibility statement: WCAG 2.1 -> 2.2
    if name == "accessibility.html":
        n = raw.count("WCAG 2.1")
        raw = raw.replace("WCAG 2.1", "WCAG 2.2")
        report.append(("WCAG 2.1 -> 2.2", n))

    return raw, report


def main():
    for path in PAGES:
        rel = os.path.relpath(path, ROOT)
        with open(path, encoding="utf-8") as fh:
            raw = fh.read()
        new, report = fix(raw, os.path.basename(path))
        warns = []
        if new.count("<main") != 1 or new.count("</main>") != 1:
            warns.append("main landmark count != 1")
        if 'class="skip-link"' not in new:
            warns.append("skip link missing")
        if "<h4>" in new or "</h4>" in new:
            warns.append("h4 still present")
        if new != raw:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(new)
        print(f"== {rel}")
        for label, n in report:
            print(f"   {label}: {n}")
        for w in warns:
            print(f"   WARN {w}")


if __name__ == "__main__":
    main()
