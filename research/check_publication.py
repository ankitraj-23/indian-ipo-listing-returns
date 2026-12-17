"""Check the files intended for publication for private data, local paths and broken links."""

import argparse
import csv
import re
import shutil
import subprocess
from contextlib import closing
from pathlib import Path

from PIL import Image

from ipo_db import connect_readonly

ROOT = Path(__file__).resolve().parents[1]
PRIVATE_SUFFIXES = {".db", ".sqlite", ".sqlite3", ".xls", ".xlsx", ".zip", ".env", ".pem", ".key"}
PRIVATE_PARTS = {"data", "__pycache__", ".venv", "venv"}
PRIVATE_COLUMNS = {"issue_id", "company", "isin", "source_row_id", "payload", "issue_price", "listing_open", "listing_close"}
LOCAL_OR_SECRET = re.compile(
    r"/(?:home|users)/[\w.-]+|[a-z]:\\users\\|-----begin [a-z ]*private key|ghp_[a-z0-9]{30}|github_pat_\w{30}"
    r"|sk-[\w-]{32}|akia[0-9a-z]{16}", re.I)
LINK = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)\)")


def public_files(root=ROOT):
    """Tracked and untracked files that are not ignored, or every file in a copy without Git."""
    if (root / ".git").exists():
        listed = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                                cwd=root, capture_output=True, text=True, check=True).stdout.split("\0")
        names = {Path(name) for name in listed if name and (root / name).exists()}
    else:
        names = {p.relative_to(root) for p in root.rglob("*") if p.is_file()}
        names = {p for p in names if p.parts[0] not in PRIVATE_PARTS and "__pycache__" not in p.parts}
    return sorted(names)


def text_of(path):
    """Searchable content of a public file, including image and PDF metadata."""
    if path.suffix == ".png":
        with Image.open(path) as image:
            image.verify()
            return str(image.info)
    if path.suffix == ".pdf":
        if not (shutil.which("pdftotext") and shutil.which("pdfinfo")):
            return path.read_bytes().decode("latin-1")
        return "\n".join(subprocess.run(command, capture_output=True, text=True, check=True).stdout
                         for command in (["pdftotext", str(path), "-"], ["pdfinfo", str(path)]))
    return path.read_text(encoding="utf-8")


def anchors(text):
    """GitHub heading anchors, outside code blocks."""
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    return {re.sub(r"[^\w\- ]", "", title.lower()).strip().replace(" ", "-")
            for title in re.findall(r"^#+ (.+)$", text, re.M)}


def link_problems(root, name, text):
    for target in LINK.findall(re.sub(r"```.*?```", "", text, flags=re.S)):
        if re.match(r"https?://|mailto:", target):
            continue
        path, _, anchor = target.partition("#")
        linked = (root / name.parent / path) if path else root / name
        if not linked.exists():
            yield f"{name}: missing link target {target}"
        elif anchor and linked.suffix == ".md" and anchor not in anchors(linked.read_text(encoding="utf-8")):
            yield f"{name}: missing anchor {target}"


def identifiers(db):
    """Internal keys, ISINs and issuer names that must never appear in public text."""
    with closing(connect_readonly(db)) as conn:
        keys = {row[0].casefold() for table in ("companies", "issues", "source_rows", "source_files")
                for row in conn.execute(f"SELECT id FROM {table}")}
        names = {row[0].casefold() for row in conn.execute("SELECT name FROM companies UNION SELECT isin FROM issues") if row[0]}
    return keys, names


def problems(root=ROOT, db=None):
    keys, names = identifiers(db) if db else (set(), set())
    for name in public_files(root):
        path = root / name
        if path.is_symlink() or name.suffix.lower() in PRIVATE_SUFFIXES or PRIVATE_PARTS & set(name.parts):
            yield f"{name}: private file type or location"
            continue
        text = text_of(path)
        if match := LOCAL_OR_SECRET.search(text):
            yield f"{name}: local path or credential ({match.group()[:12]}...)"
        if name.suffix == ".csv":
            header = next(csv.reader(text.splitlines()))
            # Missing-value counts use the source column names. Everything else is checked.
            if name.name != "missing.csv" and PRIVATE_COLUMNS & set(header):
                yield f"{name}: issue-level columns"
        if name.suffix == ".md" and not name.name.endswith(".src.md"):
            yield from link_problems(root, name, text)
        folded = text.casefold()
        if keys & set(re.findall(r"[0-9a-f]{16,}", folded)):
            yield f"{name}: internal identifier"
        for value in names:
            if value in folded and re.search(rf"(?<!\w){re.escape(value)}(?!\w)", folded):
                yield f"{name}: issuer or security identifier"
                break


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, help="Also search for identifiers from this local snapshot")
    found = list(problems(db=parser.parse_args().db))
    print("\n".join(found) or f"{len(public_files())} files checked, no problems found")
    raise SystemExit(bool(found))
