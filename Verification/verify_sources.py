"""Check the source manifest and offline documentation without downloading dependencies."""
from pathlib import Path
from urllib.parse import urlsplit, unquote
from html.parser import HTMLParser
import argparse
import gzip
import json
import hashlib
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Packaging"))
import build_windows


class Page(HTMLParser):
    def __init__(self, filename):
        super().__init__()
        self.ids = set()
        self.links = []
        self.lang = ""
        self.feed(filename.read_text("utf8"))

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "html":
            self.lang = attributes.get("lang")
        if attributes.get("id"):
            self.ids.add(attributes["id"])
        for key in ("href","src"):
            if attributes.get(key):
                self.links.append(urlsplit(attributes[key]))


def check(tracked):
    files = {name: path for path, name in build_windows.source_files(ROOT)}
    if tracked:
        names = subprocess.check_output(["git","ls-files","-z"], cwd=ROOT).decode("utf8")
        delta = set(files) ^ set(names.rstrip("\0").split("\0"))
        if delta:
            raise ValueError(f"Check staged files against Packaging/source-files.txt. Differences: {sorted(delta)}")
    forbidden = re.compile(r"(?i)\b[A-Z]:[\\/]Users[\\/]|-----BEGIN [A-Z ]*PRIVATE KEY-----"
                           r"|\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{24,}")
    assets = json.loads(files["Packaging/character-files.json"].read_text("ascii"))
    binary = {name for name in files if name.endswith((".glb", ".gz", ".fbx"))}
    if binary != set(assets):
        raise ValueError("Review binary asset inventory")
    for name, path in files.items():
        if name in assets:
            raw = path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != assets[name]:
                raise ValueError("Review asset provenance before replacing " + name)
            if path.suffix == ".gz":
                json.loads(gzip.decompress(raw))
            continue
        if path.suffix in (".png", ".ttf"):
            continue
        text = path.read_text("utf-8-sig")
        if forbidden.search(text):
            raise ValueError(f"Check for private data in {name}")
        if path.suffix == ".py":
            compile(text, name, "exec")
        if re.search(r"[\u0400-\u04ff]", text):
            raise ValueError(f"Review English localization in {name}")
    pages = {f:Page(f) for f in files.values() if f.suffix == ".html"}
    for file, page in pages.items():
        if page.lang != "en":
            raise ValueError(f"HTML language in {file.name}")
        for link in page.links:
            if link.scheme == "https":
                continue
            if link.scheme or link.netloc:
                raise ValueError(f"Unexpected URL in {file.name}")
            dst = (file.parent / unquote(link.path)).resolve() if link.path else file
            if not dst.is_file() or dst.relative_to(ROOT).as_posix() not in files:
                raise ValueError(f"Missing file for {file.name} link {link.path}")
            if link.fragment and dst in pages and link.fragment not in pages[dst].ids:
                raise ValueError(f"Missing anchor in {dst.name}")
    print(f"PASS {len(files)} manifest entries and {len(pages)} offline pages")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tracked",action="store_true",help="Also compare all Git-tracked files")
    check(parser.parse_args().tracked)
