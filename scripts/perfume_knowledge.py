"""Idempotent card activation and calendar-based strength settlement."""

import os
from datetime import date, datetime
from pathlib import Path

from lib.runtime import atomic_write_text, is_within
from lib.yaml_utils import (
    find_card,
    get_field,
    get_field_float,
    get_all_cards,
    read_frontmatter,
    rebuild_content,
    set_field,
)


def _as_date(value):
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def _read_card(wiki_dir, card_path):
    candidate = Path(card_path)
    parts = str(card_path).replace("\\", "/").split("/", 1)
    if len(parts) == 2 and parts[0] in ("wiki", "wiki-knowledge"):
        candidate = Path(wiki_dir) / parts[1]
    elif not candidate.is_absolute():
        direct = Path(wiki_dir) / candidate
        candidate = direct if direct.is_file() else Path(find_card(wiki_dir, candidate.stem) or "")
    from lib.yaml_utils import is_knowledge_card
    if not candidate.is_file() or not is_within(candidate, wiki_dir) or not is_knowledge_card(candidate):
        return None
    result = read_frontmatter(candidate)
    if not result:
        return None
    content, yaml_str, dash = result
    return content, yaml_str, dash, candidate


def settled_strength(meta, strength, kcfg, today):
    """Settle elapsed active days before applying an increment on the same date."""
    settled = _as_date(get_field(meta, "strength_updated_at"))
    if not settled or not kcfg.get("decay_enabled"):
        return strength, 0
    base = max(settled, _as_date(kcfg.get("decay_since")) or today,
               _as_date(get_field(meta, "last_activated")) or settled)
    days = max(0, (today-base).days)
    half = get_field_float(meta, "half_life")
    decay = float(kcfg.get("strength_decay", 0.982276))
    if half and half > 0 and abs(half - 30.0) > 1e-9:
        decay = 0.5 ** (1.0/half)
    return round(strength * decay ** days, 6), days


def plan_boost_cards(wiki_dir, cited_cards, kcfg, today, event_id):
    writes = []
    dirty = list(kcfg.get("dirty_categories", []))
    if not kcfg.get("boost_enabled"):
        return [], dirty
    for card_path in cited_cards or []:
        result = _read_card(wiki_dir, card_path)
        if not result:
            continue
        content, yaml_str, dash, path = result
        category = path.resolve().parent.relative_to(Path(wiki_dir).resolve()).as_posix()
        if category.split("/")[0].casefold() == "personal-memory":
            continue
        if get_field(yaml_str, "last_activation_event") == event_id:
            continue
        old = get_field_float(yaml_str, "strength")
        value, _ = settled_strength(yaml_str, old if old is not None else 0.5, kcfg, _as_date(str(today)))
        strength = min(1.0, max(0.0, value) + 0.03)
        try:
            count = int(get_field(yaml_str, "activation_count") or 0) + 1
        except ValueError:
            count = 1
        yaml_str = set_field(yaml_str, "strength", "%.4f" % strength)
        yaml_str = set_field(yaml_str, "activation_count", str(count))
        yaml_str = set_field(yaml_str, "last_activated", str(today))
        yaml_str = set_field(yaml_str, "strength_updated_at", str(today))
        yaml_str = set_field(yaml_str, "last_activation_event", event_id)
        writes.append((path, rebuild_content(yaml_str, dash, content)))
        if category not in dirty:
            dirty.append(category)
    return writes, dirty


def boost_cards(wiki_dir, cited_cards, kcfg, today, event_id="manual"):
    writes, dirty = plan_boost_cards(wiki_dir, cited_cards, kcfg, today, event_id)
    for path, content in writes:
        atomic_write_text(path, content)
    return len(writes), dirty


def plan_decay_all(wiki_dir, kcfg, today):
    if not kcfg.get("decay_enabled"):
        return [], 0, 0, 0
    today_date = today if isinstance(today, date) else _as_date(str(today))
    if today_date is None:
        raise ValueError("today must be YYYY-MM-DD or a date")
    threshold = float(kcfg.get("sleep_threshold", 0.1))
    writes = []
    total = decayed = slept = 0
    for _category, _name, path_string in get_all_cards(wiki_dir):
        if _category.split("/")[0].casefold() == "personal-memory":
            continue
        path = Path(path_string)
        result = read_frontmatter(path)
        if not result:
            continue
        content, yaml_str, dash = result
        strength = get_field_float(yaml_str, "strength")
        if strength is None:
            continue
        total += 1
        last_settlement = _as_date(get_field(yaml_str, "strength_updated_at"))

        # Compatibility baseline: the first new-style run never back-charges history.
        if last_settlement is None:
            yaml_str = set_field(yaml_str, "strength_updated_at", today_date.isoformat())
            writes.append((path, rebuild_content(yaml_str, dash, content)))
            continue

        new_strength, days = settled_strength(yaml_str, strength, kcfg, today_date)
        if not days:
            continue
        if kcfg.get("sleep_enabled") and strength > threshold and new_strength <= threshold:
            slept += 1
        yaml_str = set_field(yaml_str, "strength", "%.6f" % new_strength)
        yaml_str = set_field(yaml_str, "strength_updated_at", today_date.isoformat())
        writes.append((path, rebuild_content(yaml_str, dash, content)))
        decayed += 1
    return writes, total, decayed, slept


def decay_all(wiki_dir, kcfg, today):
    writes, total, decayed, slept = plan_decay_all(wiki_dir, kcfg, today)
    for path, content in writes:
        atomic_write_text(path, content)
    return total, decayed, slept


def wake_seeds(wiki_dir, keyword, kcfg, today):
    if not kcfg.get("sleep_enabled"):
        return 0
    keyword_lower = keyword.casefold()
    wake_strength = float(kcfg.get("wake_strength", 0.5))
    threshold = float(kcfg.get("sleep_threshold", 0.1))
    count = 0
    for _category, name, path_string in get_all_cards(wiki_dir):
        if keyword_lower not in name.casefold().replace("-", " "):
            continue
        if _category.split("/")[0].casefold() == "personal-memory":
            continue
        path = Path(path_string)
        result = read_frontmatter(path)
        if not result:
            continue
        content, yaml_str, dash = result
        strength = get_field_float(yaml_str, "strength")
        if strength is None or strength >= threshold:
            continue
        yaml_str = set_field(yaml_str, "strength", str(wake_strength))
        yaml_str = set_field(yaml_str, "last_activated", str(today))
        yaml_str = set_field(yaml_str, "strength_updated_at", str(today))
        atomic_write_text(path, rebuild_content(yaml_str, dash, content))
        count += 1
    return count


def sleep_check(kcfg):
    if not kcfg.get("sleep_enabled"):
        return False, 0, int(kcfg.get("sleep_notification_threshold", 30))
    counter = int(kcfg.get("sleep_counter", 0))
    threshold = int(kcfg.get("sleep_notification_threshold", 30))
    return counter >= threshold, counter, threshold
