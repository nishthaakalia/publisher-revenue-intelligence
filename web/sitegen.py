"""Builds index.html for a repo in the Industry Experience Series from a small config."""
import html
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def build(repo_dir: Path, repo: str, title: str, sub: str, keywords: str, description: str,
          nav: list, body: str, role_line: str, data_note: str, extra_badges: str = ""):
    cluster = json.loads((HERE / "cluster.json").read_text())
    navh = "".join(f'<a href="#{a}">{t}</a>' for a, t in nav) + '<a href="#related">Series</a>'
    url = f"https://nishthaakalia.github.io/{repo}/"
    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)} · Nishtha Kalia</title>
<meta name="description" content="{html.escape(description)}">
<meta name="keywords" content="{html.escape(keywords)}, Nishtha Kalia">
<meta name="author" content="Nishtha Kalia">
<meta property="og:title" content="{html.escape(title)} · Nishtha Kalia">
<meta property="og:description" content="{html.escape(description)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{url}docs/screenshots/site_top.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="{url}">
<link rel="icon" type="image/svg+xml" href="web/favicon.svg">
<link rel="stylesheet" href="web/style.css">
<script type="application/ld+json">{json.dumps({"@context": "https://schema.org", "@type": "SoftwareSourceCode", "name": title, "description": description, "author": {"@type": "Person", "name": "Nishtha Kalia", "url": "https://nishthaakalia.github.io/"}, "codeRepository": f"https://github.com/nishthaakalia/{repo}", "license": "https://opensource.org/licenses/MIT", "programmingLanguage": "Python"})}</script>
</head>
<body>
<header class="hero">
  <span class="mono" aria-hidden="true">NK</span>
  <p class="series">Industry Experience Series</p>
  <h1>{html.escape(title)}</h1>
  <p class="sub">{sub}</p>
  <div class="badges">
    <a class="badge primary" href="#{nav[0][0]}">Open the dashboard</a>
    <a class="badge" href="https://github.com/nishthaakalia/{repo}">GitHub repository</a>
    {extra_badges}
    <a class="badge" href="https://nishthaakalia.github.io/">Portfolio</a>
  </div>
</header>
<nav class="top">{navh}</nav>
<main>
<p class="disclaim">{role_line}</p>
{body}
<section id="related">
  <h2>Related projects: Industry Experience Series<small>Independent projects, each demonstrating the skills from one role on my resume.</small></h2>
  <div class="grid" id="relatedGrid"></div>
  <p class="kn">More of my work: <a href="https://github.com/nishthaakalia">GitHub profile</a> · <a href="https://nishthaakalia.github.io/">Portfolio website</a></p>
</section>
<p class="note">{data_note}</p>
</main>
<footer>
  Code and documentation: MIT © 2026 Nishtha Kalia · Datasets keep their original licences ·
  <a href="https://github.com/nishthaakalia/{repo}">GitHub</a> · <a href="https://github.com/nishthaakalia">Profile</a> · <a href="https://nishthaakalia.github.io/">Portfolio</a>
</footer>
<script>const CLUSTER = {json.dumps(cluster)}; const SELF = "{repo}";</script>
<script src="web/common.js"></script>
<script src="web/data.js"></script>
<script src="web/app.js"></script>
<script>related(document.getElementById("relatedGrid"), CLUSTER, SELF);</script>
</body>
</html>
"""
    (repo_dir / "index.html").write_text(page)
    (repo_dir / ".nojekyll").write_text("")


def related_md(repo: str) -> str:
    cluster = json.loads((HERE / "cluster.json").read_text())
    rows = "\n".join(f"| [{p['title']}](https://github.com/nishthaakalia/{p['repo']}) | {p['skills']} | [▶ live demo](https://nishthaakalia.github.io/{p['repo']}/) |"
                     for p in cluster if p["repo"] != repo)
    return f"""## Related projects: Industry Experience Series

Independent projects I built to demonstrate the skills from each role on my resume. Each one runs end to end on public or clearly labelled synthetic data.

| Project | Skills demonstrated | Live |
|---|---|---|
{rows}

More of my work: **[GitHub profile](https://github.com/nishthaakalia)** · **[Portfolio website](https://nishthaakalia.github.io/)**
"""
