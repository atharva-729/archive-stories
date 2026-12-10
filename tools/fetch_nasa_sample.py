"""Download a sample archive from the NASA Image and Video Library (public domain), with dates and credits.

Reads a list of NASA ids (e.g. tools/apollo11_picks.json), downloads each original, scales it so the long
side is at most 2880 px (enough for a full-height 1080x1920 crop of a 3:2 photo), and writes <out>/pNN.jpg
plus <out>/credits.json (title, date, year, photographer, source page).

Run from the repo root:
  python tools/fetch_nasa_sample.py tools/apollo11_picks.json img/apollo11
Needs: pillow (and truststore on machines whose network re-signs HTTPS).
"""
import io, json, os, sys, time, urllib.parse, urllib.request

try:
    import truststore; truststore.inject_into_ssl()
except ImportError:
    pass
from PIL import Image

UA = {"User-Agent": "archive-stories-sample/1.0 (https://github.com/atharva-729/archive-stories)"}


def get(url, tries=5):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url.replace(" ", "%20"), headers=UA), timeout=120) as r:
                return r.read()
        except Exception:
            if k == tries - 1: raise
            time.sleep(2 * 2 ** k)


def main():
    ids, out = json.load(open(sys.argv[1], encoding="utf-8")), sys.argv[2]
    os.makedirs(out, exist_ok=True)
    credits = []
    for i, nid in enumerate(ids, 1):
        meta = json.loads(get("https://images-api.nasa.gov/search?" + urllib.parse.urlencode({"nasa_id": nid})))["collection"]["items"][0]["data"][0]
        urls = [u["href"] for u in json.loads(get(f"https://images-api.nasa.gov/asset/{urllib.parse.quote(nid)}"))["collection"]["items"]]
        jpg = [u for u in urls if u.lower().endswith(".jpg")]
        best = next((u for k in ("~orig", "~large", "~medium") for u in jpg if k in u), jpg[0])
        im = Image.open(io.BytesIO(get(best))).convert("RGB")
        im.thumbnail((2880, 2880), Image.LANCZOS)
        name = f"p{i:02d}.jpg"
        im.save(os.path.join(out, name), "JPEG", quality=86, optimize=True, progressive=True)
        date = meta.get("date_created", "")[:10]
        credits.append({"file": name, "title": meta.get("title", ""), "author": "NASA" + (f" / {meta['photographer']}" if meta.get("photographer") else ""),
                        "licence": "Public domain (NASA)", "licence_url": "https://www.nasa.gov/nasa-brand-center/images-and-media/",
                        "source": f"https://images.nasa.gov/details/{nid}", "date": date, "year": int(date[:4]) if date[:4].isdigit() else None,
                        "nasa_id": nid, "size": list(im.size)})
        print(f"{name} {im.size} {date} {nid} {meta.get('title','')[:50]}")
    json.dump(credits, open(os.path.join(out, "credits.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
