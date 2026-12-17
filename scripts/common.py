"""Shared paths and helpers. Everything the tool writes lives inside this repo:
  dashboard/data/   inventory, thumbnails, labels (what the dashboard reads)
  work/             contact sheets and raw labels (scratch)
Your original photos are only ever read, never changed.
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "dashboard", "data")
THUMBS = os.path.join(DATA, "thumbs")
WORK = os.path.join(ROOT, "work")
LABELS = os.path.join(WORK, "labels")      # Claude writes one JSON per batch here
JEV_OUT = os.path.join(WORK, "jev.json")   # Jev labels (optional)
CATEGORIES = os.path.join(ROOT, "categories.json")
DUPE_CHOICES = os.path.join(WORK, "dupe_choices.json")  # picks made in the dashboard: id -> "keep" | "dupe"
DELETED = os.path.join(DATA, "deleted.json")  # ids deleted in the dashboard: their copies go to _Review/deleted

IMG = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp", ".gif", ".bmp", ".tif", ".tiff"}
VID = {".mov", ".mp4", ".m4v", ".3gp", ".avi", ".mkv", ".webm"}


def load(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path) as f:
        return json.load(f)


def save(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(obj, f, indent=1)


def resolve_dupes(groups, sizes, choices=None):
    """Apply the picks made in the dashboard to duplicate groups.

    Each group lists its files in `members`, biggest first. Without a pick the biggest is kept
    and the rest are duplicates. A group always keeps at least one file, so every duplicate
    has a kept copy in a normal folder. Groups where everything is kept stay listed (with no
    duplicates) so the choice can be undone.
    """
    choices = load(DUPE_CHOICES, {}) if choices is None else choices
    out = []
    for g in groups:
        members = g.get("members") or [g["keep"]] + g["dupes"]  # older dupes.json had no members
        auto = {m: "keep" if i == 0 else "dupe" for i, m in enumerate(members)}
        kept = [m for m in members if choices.get(str(m), auto[m]) == "keep"] or members[:1]
        dupes = [m for m in members if m not in kept]
        out.append({"keep": kept[0], "kept": kept, "dupes": dupes, "members": members, "type": g["type"],
                    "freed": sum(sizes.get(m, 0) for m in dupes), "changed": kept != members[:1]})
    return out


def categories():
    cats = load(CATEGORIES)
    keys = [c["key"] for c in cats]
    assert len(keys) == len(set(keys)), "categories.json has duplicate keys"
    for kind in ("photo", "video"):
        assert any(c["kind"] == kind for c in cats), f"categories.json needs at least one {kind} folder"
    return cats
