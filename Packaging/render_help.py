"""Regenerate the offline command reference with Python-Markdown 3.3.6."""
from pathlib import Path
import markdown

DOCS = Path(__file__).resolve().parents[1] / "Documentation"
SECTIONS = {
    "Character-tools": ("Character setup", [("Sample","try-the-sample"),("Import","engine-imports"),
                                             ("Setup","optional-setup"),("Verify","checks-and-limits")]),
    "Layouts": ("Start points and layout variants", [("Grid","try-a-start-point"),("Revisions","compare-revisions"),
                                                     ("MCP","with-an-assistant")]),
    "Benchmarks": ("Performance measurements", [("Requests","end-to-end-requests"),
                                                ("Timings","where-time-goes"),("Repeat","repeat-the-tests")]),
    "Interface": ("Command reference", [("Settings","local-settings"),("Projects","working-with-projects"),
                                         ("Coordinates","coordinate-contract"),("MCP","optional-mcp-setup")]),
    "Twinmotion": ("Twinmotion review", [("Overview","choose-a-path"),("Prepare","prepare-a-layout"),
                                         ("Live import","live-import"),("Unreal","transfer-into-unreal-with-datasmith")]),
    "Build": ("Build and verify", [("Setup","run-the-source"),("Verification","verification"),
                                   ("Portable ZIP","build-the-portable-zip")]),
}

for key, (title, links) in SECTIONS.items():
    content = (DOCS / (key + ".md")).read_text("utf8").replace(
        "[release](../../../releases/latest)", "release")
    body = markdown.markdown(content, extensions=["tables","fenced_code","toc"])
    body = body.replace("<table>",'<div class="scroller"><table>').replace("</table>","</table></div>")
    for item in SECTIONS:
        body = body.replace('href="'+item+'.md','href="'+item+'.html')
    body = body.replace('href="../START.md"','href="../Guide.html"')
    nav = "".join(f'<a href="#{slug}">{caption}</a>' for caption, slug in links)
    for _, slug in links:
        if f'id="{slug}"' not in body:
            raise ValueError(slug)
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} · Mayak Workshops</title><link rel="icon" href="../Hub/art/mark.svg"><link rel="stylesheet" href="guide.css"></head><body>
<header><nav><a class="brand" href="../Guide.html"><img src="../Hub/art/mark.svg" alt=""><b>Mayak Workshops</b></a><div class="group">{nav}</div></nav></header>
<main class="reference">{body}</main><footer><a href="../Guide.html">← Offline guide</a><a href="#">Back to top ↑</a></footer></body></html>
"""
    (DOCS / (key + ".html")).write_text(page,encoding="utf8",newline="\n")
