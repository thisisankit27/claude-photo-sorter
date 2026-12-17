"""Step 4: build the folders.  python scripts/apply.py "/where/to/put/Sorted"

Reads labels from work/labels/*.json (Claude) and/or work/jev.json (Jev).
If both exist: Jev's answer wins when it is >= 70% confident, otherwise Claude's.
COPIES files into <output>/<Folder>/, duplicates into <output>/_Review/duplicates/ and files
deleted in the dashboard into <output>/_Review/deleted/.
On a Mac (same disk) copies are APFS clones: instant and they take no extra space.
Originals are never moved, renamed or deleted. Also writes sorted.csv, duplicates.csv and deleted.csv.
"""
import csv, glob, os, shutil, subprocess, sys

sys.path.insert(0, os.path.dirname(__file__))
from common import CATEGORIES, DATA, DELETED, JEV_OUT, LABELS, WORK, categories, load, save

OVERRIDES = os.path.join(WORK, "overrides.json")
src_dir = load(os.path.join(DATA, "source.json"), {}).get("source", "")
default = os.path.join(os.path.dirname(src_dir.rstrip("/")), os.path.basename(src_dir.rstrip("/")) + " (sorted)") if src_dir else ""
dest = os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] else default)
if not dest:
    sys.exit('Usage: python scripts/apply.py "/where/to/put/Sorted"')
if src_dir and os.path.abspath(dest).startswith(os.path.abspath(src_dir) + os.sep):
    sys.exit("Put the sorted folders outside the photos folder, or the next scan would count them twice.")
recs = load(os.path.join(DATA, "inventory.json"))
cats = {c["key"]: c for c in categories()}
dupes = load(os.path.join(DATA, "dupes.json"), [])

claude = {}
for f in sorted(glob.glob(os.path.join(LABELS, "*.json"))):
    claude.update({str(k): v for k, v in load(f).items()})
jev = load(JEV_OUT, {})
if not claude and not jev:
    sys.exit("No labels yet. Label the files first (Claude: work/labels/*.json, or Jev: scripts/label_jev.py).")

labels, fixed, missing = {}, 0, 0
for r in recs:
    k = str(r["id"])
    j = jev.get(k, {})
    pick = j.get("key") if j.get("confidence", 0) >= 0.7 or k not in claude else claude.get(k)
    pick = pick or claude.get(k)
    if pick is None:
        missing += 1
    if pick not in cats or cats[pick]["kind"] != r["kind"]:  # photos only in photo folders, videos in video folders
        fallback = [c for c in cats.values() if c["kind"] == r["kind"]][-1]["key"]
        fixed += pick is not None
        pick = fallback
    labels[k] = pick

for k, v in load(OVERRIDES, {}).items():  # moves made by hand in the dashboard win
    if k in labels and v in cats:
        labels[k] = v

save(os.path.join(DATA, "labels.json"), labels)
src_info = load(os.path.join(DATA, "source.json"), {})
src_info["sorted"] = os.path.abspath(dest)
save(os.path.join(DATA, "source.json"), src_info)
shutil.copy(CATEGORIES, os.path.join(DATA, "categories.json"))

dupe_of = {d: g for g in dupes for d in g["dupes"]}
deleted = set(load(DELETED, []))
byid = {r["id"]: r for r in recs}


def copy(src, dst):
    if sys.platform == "darwin" and subprocess.run(["cp", "-c", "-p", src, dst], capture_output=True).returncode == 0:
        return
    shutil.copy2(src, dst)


def folder_of(r):
    if r["id"] in deleted:
        return os.path.join("_Review", "deleted")
    if r["id"] in dupe_of:
        return os.path.join("_Review", "duplicates")
    return cats[labels[str(r["id"])]]["label"].replace("&", "and").replace("/", "-")


# Rebuilding: a copy already in the right folder stays, and a copy in the wrong folder is
# moved (not copied again), so updating after a few moves or deletes is quick and still works
# if the originals were deleted after sorting. Copies from last time that no longer belong to
# any file are removed, but only if their original still exists: then they are the last copy.
# Only files listed in the old sorted.csv are ever touched.
os.makedirs(dest, exist_ok=True)
old = {}
if os.path.exists(os.path.join(dest, "sorted.csv")):
    with open(os.path.join(dest, "sorted.csv")) as f:
        old = {row["original_path"]: row["file"] for row in csv.DictReader(f)}
plan, taken, used = [], set(), set()
for r in recs:
    folder, prev = folder_of(r), old.get(r["path"])
    if not (prev and os.path.isfile(os.path.join(dest, prev))):
        prev = None
    keep = prev if prev and os.path.dirname(prev) == folder else None
    plan.append((r, folder, keep, prev))
    taken.add(keep)
    used.add(prev)
for orig, rel in old.items():
    if rel not in used and os.path.isfile(os.path.join(dest, rel)) and os.path.exists(orig):
        os.remove(os.path.join(dest, rel))
lost, counts = 0, {}

with open(os.path.join(dest, "sorted.csv"), "w", newline="") as fc, \
     open(os.path.join(dest, "duplicates.csv"), "w", newline="") as fd, \
     open(os.path.join(dest, "deleted.csv"), "w", newline="") as fx:
    wc, wd, wx = csv.writer(fc), csv.writer(fd), csv.writer(fx)
    wc.writerow(["file", "folder", "original_path"])
    wd.writerow(["duplicate", "kept_copy", "type", "duplicate_path", "kept_path"])
    wx.writerow(["file", "original_path"])
    for n, (r, folder, rel, prev) in enumerate(plan, 1):
        if not rel:
            os.makedirs(os.path.join(dest, folder), exist_ok=True)
            rel = os.path.join(folder, r["name"])
            if rel in taken or os.path.exists(os.path.join(dest, rel)):  # same name from another folder/year
                b, e = os.path.splitext(r["name"])
                rel = os.path.join(folder, f"{b}__{r['id']}{e}")
            if prev:
                os.replace(os.path.join(dest, prev), os.path.join(dest, rel))  # moved to another folder
            elif not os.path.exists(os.path.join(dest, rel)):
                if not os.path.exists(r["path"]):
                    lost += 1  # deleted from disk: no original and no copy from last time
                    continue
                copy(r["path"], os.path.join(dest, rel))
            taken.add(rel)
        if r["id"] in deleted:
            wx.writerow([r["name"], r["path"]])
        elif r["id"] in dupe_of:
            g = dupe_of[r["id"]]
            k = byid[g["keep"]]
            wd.writerow([r["name"], k["name"], g["type"], r["path"], k["path"]])
        wc.writerow([rel, folder, r["path"]])
        counts[folder] = counts.get(folder, 0) + 1
        if n % 25 == 0 or n == len(recs):
            print(f"PROGRESS {n} {len(recs)}", flush=True)
        if n % 500 == 0:
            print(f"  done {n}/{len(recs)}", flush=True)
for d, subdirs, files in os.walk(dest, topdown=False) if old else []:  # folders the rebuild left empty
    if d != dest and not os.listdir(d):
        os.rmdir(d)

print(f"Sorted into {dest}")
for k, c in cats.items():
    name = c["label"].replace("&", "and").replace("/", "-")
    print(f"  {c['label']:24} {counts.get(name, 0)}")
for name in (os.path.join("_Review", "duplicates"), os.path.join("_Review", "deleted")):
    if counts.get(name):
        print(f"  {name:24} {counts[name]}")
if lost:
    print(f"  ({lost} files were deleted from disk, so they are left out)")
if missing or fixed:
    print(f"  ({missing} files had no label and {fixed} had a wrong-type label; they went to the last folder of their kind)")
