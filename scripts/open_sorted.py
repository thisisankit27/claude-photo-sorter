"""Open a folder this tool sorted before, to browse and tidy it in the dashboard.

  python scripts/open_sorted.py "/path/to/Photos (sorted)"

Reads sorted.csv and duplicates.csv in that folder and makes previews from the sorted copies,
so it works even if the original photos were deleted after sorting. Each file keeps the folder
it is in now. Nothing in the sorted folder is changed. Files deleted from it by hand are
listed but hidden by the dashboard.
"""
import csv, os, re, sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(__file__))
from common import CATEGORIES, DATA, DELETED, LABELS, VID, load, resolve_dupes, save
from previews import fresh_dirs, make_previews, placeholder

dest = os.path.abspath(os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 else ""))
listing = os.path.join(dest, "sorted.csv")
if not os.path.isfile(listing):
    sys.exit(f"{dest} has no sorted.csv, so it was not sorted by this tool.")
with open(listing) as f:
    rows = list(csv.DictReader(f))
if not rows:
    sys.exit("sorted.csv is empty.")
DUPES, DELETED_DIR = os.path.join("_Review", "duplicates"), os.path.join("_Review", "deleted")
folder_name = lambda label: label.replace("&", "and").replace("/", "-")  # same as apply.py
kind_of = lambda path: "video" if os.path.splitext(path)[1].lower() in VID else "photo"

# Folders: match each folder on disk to a folder in categories.json, and add any that are missing
# (sorted with other folders), so that opening never moves a file.
cats = load(CATEGORIES, [])
added = False
key_of = {folder_name(c["label"]): c["key"] for c in cats}
for folder in dict.fromkeys(r["folder"] for r in rows):
    if folder in key_of or folder in (DUPES, DELETED_DIR):
        continue
    kinds = [kind_of(r["original_path"]) for r in rows if r["folder"] == folder]
    kind = "video" if kinds.count("video") > len(kinds) / 2 else "photo"
    key, n = re.sub(r"[^a-z0-9]+", "-", folder.lower()).strip("-")[:24] or "folder", 2
    while any(c["key"] == key for c in cats):
        key = f"{key}-{n}"; n += 1
    last = max(i for i, c in enumerate(cats) if c["kind"] == kind) if any(c["kind"] == kind for c in cats) else len(cats)
    cats.insert(last, {"key": key, "kind": kind, "label": folder, "emoji": "📁", "rule": folder})  # catch-all stays last
    key_of[folder] = key
    added = True
    print(f"  added folder {folder!r} ({kind})", flush=True)
if added:
    save(CATEGORIES, cats)
save(os.path.join(DATA, "categories.json"), cats)

# One record per file, as if it was scanned: path is the original (so apply.py and sorted.csv
# keep matching), previews come from the copy.
fresh_dirs()
recs = []
for i, r in enumerate(rows):
    orig = r["original_path"]
    copy = os.path.join(dest, r["file"])
    recs.append({"id": i, "path": orig, "name": os.path.basename(orig), "ext": os.path.splitext(orig)[1].lower(),
                 "kind": kind_of(orig), "bytes": os.path.getsize(copy) if os.path.isfile(copy) else 0})


def preview(rec):
    copy = os.path.join(dest, rows[rec["id"]]["file"])
    src = rec["path"] if os.path.exists(rec["path"]) else copy
    if os.path.isfile(src):
        make_previews(rec, src)
    else:
        placeholder(rec["id"])  # deleted from disk by hand: the dashboard hides it
    return rec


print(f"Opening {dest}: {len(recs)} files", flush=True)
with ThreadPoolExecutor(8) as ex:
    for n, _ in enumerate(ex.map(preview, recs), 1):
        if n % 20 == 0 or n == len(recs):
            print(f"PROGRESS {n} {len(recs)}", flush=True)

# Duplicates: duplicates.csv names each duplicate's kept copy by original path.
by_path = {r["path"]: r["id"] for r in recs}
groups = {}
dpath = os.path.join(dest, "duplicates.csv")
if os.path.isfile(dpath):
    with open(dpath) as f:
        for d in csv.DictReader(f):
            k, x = by_path.get(d["kept_path"]), by_path.get(d["duplicate_path"])
            if k is None or x is None:
                continue
            g = groups.setdefault(k, {"members": [k], "type": "exact"})
            g["members"].append(x)
            if d.get("type") == "near":
                g["type"] = "near"
dupes = resolve_dupes(list(groups.values()), {r["id"]: r["bytes"] for r in recs}, {})

# Labels: the folder each file is in. Duplicates take their kept copy's folder; deleted files
# (and anything else unknown) go to the last folder of their kind if they are ever brought back.
labels = {}
for r, row in zip(recs, rows):
    labels[str(r["id"])] = key_of.get(row["folder"])
for g in dupes:
    for x in g["dupes"]:
        labels[str(x)] = labels.get(str(g["keep"]))
for r in recs:
    k = labels[str(r["id"])]
    if not k or next(c["kind"] for c in cats if c["key"] == k) != r["kind"]:
        labels[str(r["id"])] = [c for c in cats if c["kind"] == r["kind"]][-1]["key"]

deleted = [r["id"] for r, row in zip(recs, rows) if row["folder"] == DELETED_DIR]
src = os.path.commonpath([os.path.dirname(r["path"]) for r in recs]) if len({r["path"][:1] for r in recs}) == 1 else ""
save(os.path.join(DATA, "inventory.json"), recs)
save(os.path.join(DATA, "dupes.json"), dupes)
save(DELETED, deleted)
save(os.path.join(DATA, "labels.json"), labels)
save(os.path.join(LABELS, "opened.json"), labels)  # what apply.py reads when the folders are updated
save(os.path.join(DATA, "source.json"), {"source": src, "limit": 0, "sorted": dest, "opened": True})
built = os.path.getmtime(listing)
for f in (os.path.join(DATA, "dupes.json"), DELETED):
    os.utime(f, (built, built))  # just opened: nothing to update in the folders yet
gone = {r["id"] for r in recs if not r["bytes"]}
n_dupes = sum(1 for g in dupes for x in g["dupes"] if x not in gone)
print(f"Opened {len(recs) - len(gone)} files, {n_dupes} duplicates, {len(set(deleted) - gone)} deleted"
      + (f" ({len(gone)} files were deleted from the folder by hand)" if gone else ""), flush=True)
