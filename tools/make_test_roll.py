"""Build a synthetic phone camera roll for testing the archive scan (Phase A).

Real photos, fake life: everyday photos from the COCO 2017 validation set are
given realistic phone metadata (EXIF date, time zone, GPS, camera, embedded
thumbnail) and arranged into a two-year camera roll with planted events
(trips, a birthday, a match day), everyday filler, bursts of near-duplicates,
blurry and dark frames, screenshots, forwarded chat images with no EXIF and a
friend's phone with a different naming scheme.

The answer key goes to <out>/truth.json, OUTSIDE the photo folder, so the scan
can be scored: which moments were planted, which frames are flawed, which
burst frame is the keeper.

Output (gitignored, never commit):
  <out>/roll/          point the browser at this folder
  <out>/truth.json     what was planted
  <out>/.cache/        downloaded source photos (re-runs work offline)

Photos come through the Hugging Face dataset viewer API. COCO images carry
Flickr licences; the licence of each source is recorded in truth.json and
commercially usable ones (CC BY, CC BY-SA, no known restrictions, US Gov) are
preferred. This is test data only.

Run from the repo root:
  python tools/make_test_roll.py                  # ~3,000 files, long edge 1600 px
  python tools/make_test_roll.py --long-edge 4032 # phone-sized files, for speed tests
Needs: pillow, piexif.
"""
import argparse, concurrent.futures as cf, io, json, os, random, re, time, urllib.error, urllib.parse, urllib.request, zlib
from datetime import datetime, timedelta, timezone

import piexif
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

API = "https://datasets-server.huggingface.co/rows"
DATASET = "lmms-lab-encoder/COCO-Caption2017"
ROWS = 5000
GOOD_LICENCE = {4, 5, 7, 8}  # CC BY, CC BY-SA, no known restrictions, US Gov
UA = {"User-Agent": "archive-stories-test-roll/1.0"}

# first match wins, so the order matters (a cake is a birthday before it is food)
THEMES = [
    ("birthday", r"\b(birthday|candles?|cake|cakes)\b"),
    ("safari", r"\b(giraffes?|elephants?|zebras?)\b"),
    ("snow", r"\b(ski|skis|skier|skiers|skiing|snow\w*|slopes?)\b"),
    ("beach", r"\b(beach|surf\w*|ocean|sand|sandy|waves?|shore|kites?)\b"),
    ("match", r"\b(baseball|tennis|soccer|batter|pitcher|catcher|racket|racquet)\b"),
    ("pets", r"\b(dogs?|cats?|puppy|puppies|kittens?)\b"),
    ("food", r"\b(pizza|sandwich\w*|plate|food|meal|donuts?|salad|broccoli|dinner|breakfast|lunch|dessert)\b"),
    ("city", r"\b(street|city|bus|buses|traffic|downtown|buildings?|tower|clock|train|intersection)\b"),
]
PEOPLE = r"\b(man|woman|men|women|people|person|boy|girl|child|children|kids?|guy|lady|players?|crowd|group|couple|family|friends)\b"

HOME = ("Home", 12.9716, 77.5946, "+05:30")
EVENTS = [  # name, start (local), length in days, place, lat, lon, tz, theme mix, target photos
    ("Beach trip", "2025-02-14 09:00", 4, "Goa", 15.5520, 73.7517, "+05:30", {"beach": .7, "food": .2, "other": .1}, 260),
    ("Birthday party", "2025-06-21 18:30", .17, "Home", 12.9716, 77.5946, "+05:30", {"birthday": .85, "food": .15}, 90),
    ("Ski trip", "2025-12-27 09:00", 3, "Gulmarg", 34.0484, 74.3805, "+05:30", {"snow": .85, "food": .15}, 210),
    ("Safari day", "2026-03-08 06:30", .5, "Kabini", 11.9381, 76.3426, "+05:30", {"safari": 1}, 140),
    ("City break", "2026-05-01 09:00", 3, "Singapore", 1.2868, 103.8545, "+08:00", {"city": .7, "food": .3}, 240),
    ("Match day", "2026-09-13 14:00", .25, "Stadium", 12.9788, 77.5996, "+05:30", {"match": 1}, 110),
]
SPAN = ("2025-01-01", "2026-11-30")


def get(url, tries=8):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:  # be polite on rate limits: honour Retry-After, else back off
            if k == tries - 1 or e.code not in (429, 500, 502, 503, 504):
                raise
            wait = e.headers.get("Retry-After")
            time.sleep(min(120, float(wait) if wait and wait.isdigit() else 5 * 2 ** k) + random.random())
        except OSError:  # flaky network
            if k == tries - 1:
                raise
            time.sleep(2 ** k + random.random())


def build_index(cache):
    """All 5,000 rows: id, captions, licence, signed image URL. Resumes a partial index."""
    path, part = os.path.join(cache, "index.json"), os.path.join(cache, "index.partial.json")
    if os.path.exists(path) and time.time() - os.path.getmtime(path) < 6 * 3600:  # image links are signed and expire
        return json.load(open(path, encoding="utf-8"))
    out = json.load(open(part, encoding="utf-8")) if os.path.exists(part) and time.time() - os.path.getmtime(part) < 6 * 3600 else []
    for off in range(len(out), ROWS, 100):
        q = urllib.parse.urlencode({"dataset": DATASET, "config": "default", "split": "val", "offset": off, "length": 100})
        for r in json.loads(get(f"{API}?{q}"))["rows"]:
            row = r["row"]
            out.append({"id": row["file_name"].split(".")[0], "captions": row["answer"], "licence": row["license"],
                        "url": row["image"]["src"], "w": row["width"], "h": row["height"]})
        json.dump(out, open(part, "w", encoding="utf-8"))
        print(f"\rindex {len(out)}/{ROWS}", end="", flush=True)
        time.sleep(1.5)
    print()
    json.dump(out, open(path, "w", encoding="utf-8"))
    os.remove(part)
    return out


def theme_of(caps):
    text = " ".join(caps).lower()
    for name, rx in THEMES:
        if re.search(rx, text):
            return name
    return "other"


def fetch(rows, cache):
    src = os.path.join(cache, "src")
    os.makedirs(src, exist_ok=True)
    todo = [r for r in rows if not os.path.exists(os.path.join(src, r["id"] + ".jpg"))]

    def one(r):
        b = get(r["url"])
        open(os.path.join(src, r["id"] + ".jpg"), "wb").write(b)

    with cf.ThreadPoolExecutor(4) as ex:
        for i, _ in enumerate(ex.map(one, todo), 1):
            if i % 50 == 0 or i == len(todo):
                print(f"\rdownload {i}/{len(todo)}", end="", flush=True)
    if todo:
        print()


def dms(v):
    v = abs(v)
    d = int(v); m = int((v - d) * 60); s = round(((v - d) * 60 - m) * 60 * 100)
    return ((d, 1), (m, 1), (s, 100))


def exif_bytes(shot, img):
    t = shot["local"].strftime("%Y:%m:%d %H:%M:%S")
    th = img.copy(); th.thumbnail((160, 160)); tb = io.BytesIO(); th.save(tb, "JPEG", quality=75)
    zeroth = {piexif.ImageIFD.Make: shot["make"], piexif.ImageIFD.Model: shot["model"], piexif.ImageIFD.Orientation: 1,
              piexif.ImageIFD.DateTime: t, piexif.ImageIFD.Software: shot["software"]}
    ex = {piexif.ExifIFD.DateTimeOriginal: t, piexif.ExifIFD.DateTimeDigitized: t,
          piexif.ExifIFD.OffsetTimeOriginal: shot["tz"], piexif.ExifIFD.SubSecTimeOriginal: f"{shot['ms']:03d}",
          piexif.ExifIFD.PixelXDimension: img.width, piexif.ExifIFD.PixelYDimension: img.height,
          piexif.ExifIFD.FNumber: (18, 10), piexif.ExifIFD.ISOSpeedRatings: random.choice([50, 64, 100, 200, 400, 800]),
          piexif.ExifIFD.ExposureTime: (1, random.choice([60, 120, 250, 500, 1000]))}
    d = {"0th": zeroth, "Exif": ex, "1st": {piexif.ImageIFD.Compression: 6}, "thumbnail": tb.getvalue()}
    if shot.get("gps"):
        lat, lon = shot["gps"]
        d["GPS"] = {piexif.GPSIFD.GPSLatitudeRef: "N" if lat >= 0 else "S", piexif.GPSIFD.GPSLatitude: dms(lat),
                    piexif.GPSIFD.GPSLongitudeRef: "E" if lon >= 0 else "W", piexif.GPSIFD.GPSLongitude: dms(lon)}
    return piexif.dump(d)


def utc_ts(local, tz):
    sign = 1 if tz[0] == "+" else -1
    off = timedelta(hours=int(tz[1:3]), minutes=int(tz[4:6])) * sign
    return (local - off).replace(tzinfo=timezone.utc).timestamp()


def screenshot(rng):
    """A plain phone screenshot: app chrome, text lines, chat bubbles. No EXIF, like the real thing."""
    w, h = 1170, 2532
    bg = rng.choice([(255, 255, 255), (242, 242, 247), (17, 17, 17)])
    im = Image.new("RGB", (w, h), bg); d = ImageDraw.Draw(im)
    accent = rng.choice([(0, 122, 255), (37, 211, 102), (255, 59, 48), (88, 86, 214)])
    d.rectangle([0, 0, w, 260], fill=accent)
    ink = (60, 60, 67) if sum(bg) > 300 else (200, 200, 200)
    y = 320
    while y < h - 200:
        if rng.random() < .5:  # chat bubble
            bw = rng.randint(300, 800); x0 = 60 if rng.random() < .5 else w - 60 - bw
            d.rounded_rectangle([x0, y, x0 + bw, y + rng.randint(90, 220)], 40, fill=accent if x0 > 60 else (229, 229, 234))
            y += 260
        else:  # text line
            d.rectangle([60, y, 60 + rng.randint(400, 1050), y + 34], fill=ink); y += 70
    return im


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="testroll")
    ap.add_argument("--total", type=int, default=3000)
    ap.add_argument("--long-edge", type=int, default=1600)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    rng = random.Random(a.seed); random.seed(a.seed)
    cache = os.path.join(a.out, ".cache"); roll = os.path.join(a.out, "roll")
    os.makedirs(cache, exist_ok=True); os.makedirs(roll, exist_ok=True)
    if os.listdir(roll):
        raise SystemExit(f"{roll} is not empty; move it away first (nothing is overwritten).")

    rows = build_index(cache)
    for r in rows:
        r["theme"] = theme_of(r["captions"])
        r["people"] = bool(re.search(PEOPLE, " ".join(r["captions"]).lower()))
    pools = {}
    for r in sorted(rows, key=lambda r: (r["licence"] not in GOOD_LICENCE, rng.random())):
        pools.setdefault(r["theme"], []).append(r)
    print("pool sizes:", {k: len(v) for k, v in sorted(pools.items())})

    def take(theme):
        p = pools.get(theme) or pools["other"]
        return p.pop(0) if p else None

    shots = []  # one entry per *source frame*; bursts and flaws are added later

    # planted events: shooting sessions of 4-25 frames, spread across each day
    for name, start, days, place, lat, lon, tz, mix, n in EVENTS:
        t0 = datetime.strptime(start, "%Y-%m-%d %H:%M")
        frames = []
        for theme, share in mix.items():
            for _ in range(round(n * share)):
                r = take(theme)
                if r: frames.append(r)
        rng.shuffle(frames)
        if days >= 1:
            day_slots = [t0.replace(hour=0, minute=0) + timedelta(days=d) for d in range(int(days))]
            times = []
            left = len(frames)
            while left > 0:
                day = rng.choice(day_slots); k = min(left, rng.randint(4, 25)); left -= k
                s = day + timedelta(hours=rng.uniform(8, 20))
                times += [s + timedelta(minutes=rng.uniform(0, 40)) for _ in range(k)]
        else:
            times = [t0 + timedelta(hours=rng.uniform(0, days * 24)) for _ in frames]
        times.sort()
        friend = rng.random() < .6  # a friend shares some of their photos from this event
        for r, t in zip(frames, times):
            g = (lat + rng.gauss(0, .01), lon + rng.gauss(0, .01))
            shots.append({"src": r, "local": t, "tz": tz, "gps": g, "event": name, "place": place,
                          "kind": "friend" if friend and rng.random() < .15 else "photo"})

    # everyday filler across two years: evenings and weekends, at or near home
    d0, d1 = (datetime.strptime(x, "%Y-%m-%d") for x in SPAN)
    busy = {(s["local"].date()) for s in shots}
    filler_target = int(a.total * .6) - len(shots)
    days = [d0 + timedelta(days=i) for i in range((d1 - d0).days)]
    while filler_target > 0:
        day = rng.choice(days)
        if day.date() in busy:
            continue
        k = min(filler_target, rng.choice([1, 1, 2, 2, 3, 4, 6])); filler_target -= k
        base = day + timedelta(hours=rng.uniform(7.5, 22) if day.weekday() >= 5 else rng.choice([rng.uniform(7.5, 9), rng.uniform(18, 22.5)]))
        for _ in range(k):
            r = take(rng.choice(["other", "other", "other", "pets", "food", "city"]))
            if not r: break
            forwarded = rng.random() < .06
            g = None if rng.random() < .2 else (HOME[1] + rng.gauss(0, .03), HOME[2] + rng.gauss(0, .03))
            shots.append({"src": r, "local": base + timedelta(minutes=rng.uniform(0, 30)), "tz": HOME[3], "gps": g,
                          "event": None, "place": None, "kind": "received" if forwarded else "photo"})

    fetch([s["src"] for s in shots], cache)

    # expand: bursts, flaws, screenshots
    files = []
    for s in shots:
        s["ms"] = rng.randint(0, 999)
        s["flaw"] = None
        r = rng.random()
        if s["kind"] == "photo" and r < .05: s["flaw"] = "blur"
        elif s["kind"] == "photo" and r < .08: s["flaw"] = "dark"
        s["portrait"] = rng.random() < .3
        files.append(s)
        if s["kind"] == "photo" and s["flaw"] is None and rng.random() < (.25 if s["event"] else .08):
            bid = f"b{len(files)}"; s["burst"] = bid; s["keeper"] = True
            for j in range(rng.randint(2, 5)):
                v = dict(s); v["local"] = s["local"] + timedelta(seconds=.3 * (j + 1) + rng.uniform(0, .3))
                v["keeper"] = False; v["variant"] = j + 1; v["ms"] = rng.randint(0, 999)
                files.append(v)
    n_shots = max(30, a.total - len(files))
    for _ in range(n_shots):
        day = rng.choice(days)
        files.append({"kind": "screenshot", "local": day + timedelta(hours=rng.uniform(8, 23)), "tz": HOME[3],
                      "event": None, "place": None, "flaw": None, "ms": 0})
    files.sort(key=lambda f: f["local"])

    # names: own phone IMG_####, friend PXL_..., forwards IMG-YYYYMMDD-WA####
    seq, wa = 1, 1
    for f in files:
        if f["kind"] == "friend":
            f["name"] = f["local"].strftime("PXL_%Y%m%d_%H%M%S") + f"{f['ms']:03d}.jpg"
        elif f["kind"] == "received":
            f["name"] = f["local"].strftime("IMG-%Y%m%d-WA") + f"{wa:04d}.jpg"; wa += 1
        else:
            f["name"] = f"IMG_{seq:04d}." + ("PNG" if f["kind"] == "screenshot" else "JPG"); seq += 1

    def render(f):
        lr = random.Random(zlib.crc32(f["name"].encode()) ^ a.seed)
        path = os.path.join(roll, f["name"])
        if f["kind"] == "screenshot":
            screenshot(lr).save(path, optimize=True)
        else:
            im = Image.open(os.path.join(cache, "src", f["src"]["id"] + ".jpg")).convert("RGB")
            if f.get("portrait") and im.width > im.height:
                cw = int(im.height * 3 / 4); x0 = (im.width - cw) // 2; im = im.crop((x0, 0, x0 + cw, im.height))
            if f.get("variant"):  # burst neighbour: slight reframing, exposure drift, sometimes motion blur
                dx, dy = int(im.width * lr.uniform(-.03, .03)), int(im.height * lr.uniform(-.03, .03))
                im = im.crop((max(0, dx), max(0, dy), im.width + min(0, dx), im.height + min(0, dy)))
                im = im.rotate(lr.uniform(-1.2, 1.2), resample=Image.BICUBIC, expand=False)
                im = ImageEnhance.Brightness(im).enhance(lr.uniform(.88, 1.1))
            s = (a.long_edge if f["kind"] != "received" else 1280) / max(im.size)
            im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
            if f.get("variant") and lr.random() < .5:
                im = im.filter(ImageFilter.GaussianBlur(lr.uniform(1.2, 2.5)))
            if f["flaw"] == "blur":
                im = im.filter(ImageFilter.GaussianBlur(lr.uniform(3.5, 7)))
            elif f["flaw"] == "dark":
                im = ImageEnhance.Brightness(im).enhance(lr.uniform(.18, .32))
            if f["kind"] == "received":
                im.save(path, "JPEG", quality=70)
            else:
                make, model, sw = (("Google", "Pixel 7", "lineage-21") if f["kind"] == "friend" else ("Apple", "iPhone 14", "17.5.1"))
                im.save(path, "JPEG", quality=88, exif=exif_bytes({**f, "make": make, "model": model, "software": sw}, im))
        ts = utc_ts(f["local"], f["tz"]) if f["kind"] != "received" else utc_ts(f["local"] + timedelta(hours=lr.uniform(.2, 30)), f["tz"])
        os.utime(path, (ts, ts))

    with cf.ThreadPoolExecutor(8) as ex:
        for i, _ in enumerate(ex.map(render, files), 1):
            if i % 100 == 0 or i == len(files):
                print(f"\rwrite {i}/{len(files)}", end="", flush=True)
    print()

    truth = {"note": "Synthetic camera roll for testing. Source photos: COCO 2017 val (Flickr licences per file).",
             "events": [], "files": {}}
    for name, start, days, place, *_ in EVENTS:
        names = [f["name"] for f in files if f["event"] == name]
        ts = [f["local"] for f in files if f["event"] == name]
        truth["events"].append({"name": name, "place": place, "first": min(ts).isoformat(), "last": max(ts).isoformat(), "files": len(names)})
    for f in files:
        e = {"kind": f["kind"], "event": f["event"], "local": f["local"].isoformat(), "flaw": f["flaw"]}
        if "src" in f:
            e.update(src=f["src"]["id"], theme=f["src"]["theme"], people=f["src"]["people"], licence=f["src"]["licence"], caption=f["src"]["captions"][0])
        if "burst" in f:
            e.update(burst=f["burst"], keeper=f["keeper"])
        truth["files"][f["name"]] = e
    json.dump(truth, open(os.path.join(a.out, "truth.json"), "w", encoding="utf-8"), indent=1)

    kinds = {}
    for f in files: kinds[f["kind"]] = kinds.get(f["kind"], 0) + 1
    size = sum(os.path.getsize(os.path.join(roll, f["name"])) for f in files)
    print(f"{len(files)} files, {size / 1e6:.0f} MB in {roll}")
    print("kinds:", kinds, "| bursts:", len({f['burst'] for f in files if 'burst' in f}),
          "| flaws:", sum(1 for f in files if f["flaw"]))
    for e in truth["events"]:
        print(f"  {e['name']:15} {e['first'][:16]} -> {e['last'][:16]}  {e['files']} files")


if __name__ == "__main__":
    main()
