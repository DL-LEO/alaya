"""Knowledge switches and exhaustive, read-only fallback retrieval."""
import argparse
import json
import sys
import subprocess
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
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


def public_matches(root, scope, query, limit):
    # Only execute the sibling installed skill. Never run a script from the data repository.
    skill = Path(__file__).resolve().parents[2] / "personal_memory" / "vault.py"
    if not skill.is_file():
        raise AlayaError("Install personal_memory 1.1 alongside alaya for optional personal queries")
    try:
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-X", "utf8", str(skill), "--kb-root", str(root),
             "search", "--scope=" + scope, "--query=" + query],
            check=True, capture_output=True, timeout=35)
    except subprocess.SubprocessError as exc:
        raise AlayaError("Personal search unavailable. Check dependencies and legacy folders.") from exc
    records = json.loads(result.stdout)
    return [{k: row[k] for k in ("domain", "scope", "content", "evidence")}
            for row in records if row.get("sensitivity") == "normal" and
            row.get("domain") != "life" and row.get("scope") in ("global", scope)][:limit]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kb-root")
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--query")
    group.add_argument("--activate-all", action="store_true")
    group.add_argument("--set", nargs=2, metavar=("SWITCH", "on|off"))
    ap.add_argument("--limit", type=int, default=10)
    ap.add_argument("--personal-scope", help="Also request matching public memories for this scope")
    args = ap.parse_args()
    if args.personal_scope is not None and (not args.personal_scope.strip() or
            not (args.query or "").strip() or args.limit < 1):
        ap.error("Personal retrieval requires a scope, non-empty query and positive limit")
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
    if args.personal_scope is not None:
        result["personal_matches"] = public_matches(root, args.personal_scope, args.query, args.limit)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, AlayaError) as exc:
        sys.exit(str(exc))
