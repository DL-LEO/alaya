"""Shared, deterministic knowledge tree. Never follow links or junctions."""
import os
import re
from pathlib import Path
from lib.runtime import AlayaError


def linked(p):
    return p.is_symlink() or bool(getattr(p.lstat(), "st_file_attributes", 0) & 1024)


def visible(p):
    return not p.name.startswith((".", "~$")) and not linked(p)


def allowed(parts):
    key = tuple(x.casefold() for x in parts)
    return not set(key).intersection({"assets", "_data", "raw"}) and key[:2] not in {
        ("personal-memory", "life"), ("personal-memory", "private"),
        ("personal-memory", "inbox"), ("personal-memory", "conversations")}


def walk(root):
    root = Path(root)
    if not root.is_dir():
        return
    if linked(root):
        raise AlayaError("Linked wiki root")
    def fail(error):
        raise error
    for parent, dirs, files in os.walk(root, onerror=fail):
        base = Path(parent)
        parts = base.relative_to(root).parts
        dirs[:] = sorted((d for d in dirs if visible(base/d) and allowed(parts+(d,))), key=str.casefold)
        pages = [base/f for f in sorted(files, key=str.casefold) if f.lower().endswith(".md")
                 and not f.lower().endswith((".bak.md", ".tmp.md", ".orig.md", ".backup.md"))
                 and visible(base/f)]
        yield "/".join(parts), pages, dirs


def discover_categories(root):
    # Mixed parents and leaves must contain a card or a category page.
    from lib.yaml_utils import is_knowledge_card, is_category_file
    return [key for key, pages, _ in walk(root)
            if key and any(is_category_file(p) or is_knowledge_card(p) for p in pages)]


def category_path(root, category, normalize=False):
    from lib.yaml_utils import slugify
    parts = str(category).replace("\\", "/").split("/")
    target = Path(root)
    result = []
    if linked(target):
        raise AlayaError("Linked wiki root")
    for part in parts:
        if (not part or part.startswith((".", "~$")) or part != part.strip().rstrip(".")
                or re.search(r'[:*?"<>|\[\]\x00-\x1f]', part) or
                re.match(r'^(con|prn|aux|nul|com\d|lpt\d)(\.|$)', part, re.I)):
            raise AlayaError("Invalid category component")
        if normalize and not (target/part).exists():
            part = slugify(part)
        if target.is_dir():
            part = next((p.name for p in target.iterdir() if p.name.casefold()==part.casefold()), part)
        result.append(part)
        target = target/part
        if not allowed(result) or target.is_symlink() or (target.exists() and (linked(target) or not target.is_dir())):
            raise AlayaError("Reserved or linked category")
    return "/".join(result)


def indexed_categories(text):
    return set(re.findall(r"^- \[\[([^\]|\r\n]+)/[^/\]|\r\n]+(?:\||\]\])", text, re.M))
