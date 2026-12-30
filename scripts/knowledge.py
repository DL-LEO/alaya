"""Knowledge switches and exhaustive, read-only fallback retrieval."""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

from lib.runtime import (AlayaError, FileLock, atomic_write_json, knowledge_paths,
                         load_effective_config, read_json, resolve_kb_root)
from lib.yaml_utils import extract_title, get_all_cards, get_field_float, read_frontmatter

SWITCHES = ("boost", "decay", "sleep")


def configure(paths, changes):
    with FileLock(paths["alaya"] / ".xunxi.lock"):
        raw = read_json(paths["config"])
        k = raw.setdefault("knowledge", {})
        for name, value in changes.items():
            key = name + "_enabled"
            if name not in SWITCHES or type(value) is not bool:
                raise AlayaError("Invalid switch")
            if name == "decay" and value and not k.get(key):
                k["decay_since"] = date.today().isoformat()
            if name == "sleep" and not value:
                k["sleep_counter"] = 0
            k[key] = value
        atomic_write_json(paths["config"], raw)


def scan(wiki, k, query=""):
    terms = query.casefold().split()
    for category, name, path in get_all_cards(wiki):
        content, meta, _ = read_frontmatter(path)
        key = category + "/" + name
        title = extract_title(meta, name)
        text = (key + "\n" + content).casefold()
        if not all(t in text for t in terms):
            continue
        strength = get_field_float(meta, "strength")
        low = strength is not None and strength <= k["sleep_threshold"]
        personal = category.split("/")[0].casefold() == "personal-memory"
        asleep = bool(not personal and k["sleep_enabled"] and low)
        heading = (title + " " + key).casefold()
        relevance = sum(t in heading for t in terms)
        # Exact identity wins even for an old or sleeping card.
        rank = (query.casefold() == key.casefold(), relevance, not asleep)
        yield rank, {"id": key, "title": title, "active": not asleep}, low


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kb-root")
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--query")
    group.add_argument("--activate-all", action="store_true")
    group.add_argument("--set", nargs=2, metavar=("SWITCH", "on|off"))
    ap.add_argument("--limit", type=int, default=10)
    args = ap.parse_args()
    root = resolve_kb_root(args.kb_root)
    paths = knowledge_paths(root)
    load_effective_config(root)
    if args.set:
        switch, mode = args.set
        if mode not in ("on", "off"):
            ap.error("Expected on or off")
        configure(paths, {switch: mode == "on"})
    if args.activate_all:
        configure(paths, {s: False for s in SWITCHES})
    k = load_effective_config(root)["knowledge"]
    rows = list(scan(paths["wiki"], k, args.query or ""))
    result = {s: k[s + "_enabled"] for s in SWITCHES}
    result.update(total=len(rows), active=sum(row["active"] for _, row, _ in rows),
                  historical_low=sum(low for _, _, low in rows))
    if args.query:
        result["matches"] = [r[1] for r in sorted(rows, key=lambda r:r[0], reverse=True)[:args.limit]]
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, AlayaError) as exc:
        sys.exit(str(exc))
