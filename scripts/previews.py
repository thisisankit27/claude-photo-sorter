"""Square previews for the dashboard: 256px in dashboard/data/thumbs/, 72px in dashboard/data/mini/.
Used by scan.py (from your photos) and open_sorted.py (from sorted copies). Only reads the file."""
import json, os, shutil, subprocess

from PIL import Image, ImageOps
import imagehash

try:
    from pillow_heif import register_heif_opener
    register_heif_opener()
except ImportError:
    pass

from common import DATA, THUMBS

HAS_FFMPEG = shutil.which("ffmpeg") and shutil.which("ffprobe")
MINI = os.path.join(DATA, "mini")  # 72px copies for the animation, so hundreds can move smoothly


def fresh_dirs():
    for d in (THUMBS, MINI):
        if os.path.isdir(d):
            shutil.rmtree(d)
        os.makedirs(d)


def square(im, size=256):
    im = im.convert("RGB")
    s = min(im.size)
    left, top = (im.width - s) // 2, (im.height - s) // 2
    return im.crop((left, top, left + s, top + s)).resize((size, size))


def video_info(path, thumb):
    if not HAS_FFMPEG:
        return 0, 0, 0.0
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height:stream_tags=rotate:format=duration", "-of", "json", path],
                       capture_output=True, text=True)
    j = json.loads(r.stdout or "{}")
    s = (j.get("streams") or [{}])[0]
    w, h = s.get("width", 0), s.get("height", 0)
    if str(s.get("tags", {}).get("rotate", "0")) in ("90", "-90", "270"):
        w, h = h, w
    dur = float(j.get("format", {}).get("duration", 0) or 0)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "1" if dur > 2 else "0", "-i", path, "-frames:v", "1",
                    "-vf", "scale=256:256:force_original_aspect_ratio=increase,crop=256:256", thumb])
    return w, h, dur


def placeholder(i, color=(230, 228, 222)):
    Image.new("RGB", (256, 256), color).save(os.path.join(THUMBS, f"{i}.jpg"))
    Image.new("RGB", (72, 72), color).save(os.path.join(MINI, f"{i}.jpg"))


def make_previews(rec, path):
    """Writes both previews for rec["id"] from the file at path, and fills in w, h, duration, phash
    (or error if the file can't be read)."""
    i = rec["id"]
    thumb = os.path.join(THUMBS, f"{i}.jpg")
    try:
        if rec["kind"] == "video":
            rec["w"], rec["h"], rec["duration"] = video_info(path, thumb)
            if not os.path.exists(thumb):  # no ffmpeg: grey placeholder so the dashboard still works
                Image.new("RGB", (256, 256), (60, 60, 66)).save(thumb)
        else:
            with Image.open(path) as im:
                rec["w"], rec["h"] = im.size
                im.draft("RGB", (512, 512))
                square(ImageOps.exif_transpose(im)).save(thumb, quality=80)
        with Image.open(thumb) as t:
            rec["phash"] = str(imagehash.phash(t))
            t.convert("RGB").resize((72, 72)).save(os.path.join(MINI, f"{i}.jpg"), quality=72)
    except Exception as e:  # unreadable file: keep it in the inventory, flag it
        rec["error"] = str(e)[:200]
        placeholder(i)
    return rec
