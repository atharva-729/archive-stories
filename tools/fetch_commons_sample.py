"""Download a sample archive from Wikimedia Commons, with credits.

Reads a list of Commons file titles (e.g. tools/jaisalmer_picks.json), downloads each at story quality
(landscape 1920 px wide, portrait 1280 px wide, so a 1080x1920 slide never upscales), and writes
<out>/pNN.jpg plus <out>/credits.json (author, licence, licence URL, source page) for the end card
and LICENSE_NOTES.md. Only files under CC BY, CC BY-SA, CC0 or public domain are accepted.

An entry can be {"title": ..., "tall": true}: that photo fills the whole 9:16 frame (the title-behind-the-scene
slide), so it is fetched at 1920 px tall (or the original, if smaller) instead.

Run from the repo root:
  python tools/fetch_commons_sample.py tools/jaisalmer_picks.json img/jaisalmer
Needs: pillow (and truststore on machines whose network re-signs HTTPS).
"""
import io, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

try:
    import truststore; truststore.inject_into_ssl()   # use the OS certificate store where HTTPS is inspected
except ImportError:
    pass
from PIL import Image

API = "https://commons.wikimedia.org/w/api.php"
UA = {"User-Agent": "archive-stories-sample/1.0 (https://github.com/atharva-729/archive-stories)"}
OK = re.compile(r"^(CC BY(-SA)? [0-9.]+|CC0|Public domain)$", re.I)


def get(url, tries=6):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
                time.sleep(.5); return r.read()
        except urllib.error.HTTPError as e:
            if e.code != 429 or k == tries - 1: raise
            ra = e.headers.get("Retry-After"); time.sleep(float(ra) if ra and ra.isdigit() else 5 * 2 ** k)


def year_of(date, title):
    """The year a photo was taken, from its EXIF date, else from its title; None if neither says."""
    m = re.search(r"(19|20)\d\d", date) or re.search(r"(19|20)\d\d", title)
    return int(m.group(0)) if m else None


def main():
    picks, out = json.load(open(sys.argv[1], encoding="utf-8")), sys.argv[2]
    os.makedirs(out, exist_ok=True)
    credits = []
    for i, pick in enumerate(picks, 1):
        title, tall = (pick["title"], pick.get("tall")) if isinstance(pick, dict) else (pick, False)
        q = {"action": "query", "format": "json", "titles": title, "prop": "imageinfo", "iiprop": "size|url|extmetadata",
             "iiextmetadatafilter": "LicenseShortName|LicenseUrl|Artist|DateTimeOriginal"}
        p = next(iter(json.loads(get(API + "?" + urllib.parse.urlencode(q)))["query"]["pages"].values()))
        ii = p["imageinfo"][0]; em = ii["extmetadata"]
        lic = em.get("LicenseShortName", {}).get("value", "").strip()
        if not OK.match(lic):
            raise SystemExit(f"{title}: licence {lic!r} not allowed")
        w = 1920 if ii["width"] >= ii["height"] else 1280
        if tall:
            w = min(ii["width"], round(1920 * ii["width"] / ii["height"]))
        q2 = dict(q, iiurlwidth=w)
        ii2 = next(iter(json.loads(get(API + "?" + urllib.parse.urlencode(q2)))["query"]["pages"].values()))["imageinfo"][0]
        url = re.sub(r"^https://thumb\.wikimedia\.org", "https://upload.wikimedia.org", ii2.get("thumburl") or ii["url"]).split("?")[0]
        im = Image.open(io.BytesIO(get(url))).convert("RGB")
        if not tall and max(im.size) > 1920:
            im.thumbnail((1920, 1920), Image.LANCZOS)
        name = f"p{i:02d}.jpg"
        im.save(os.path.join(out, name), "JPEG", quality=86, optimize=True, progressive=True)
        credits.append({"file": name, "title": title, "author": re.sub(r"<[^>]+>", "", em.get("Artist", {}).get("value", "")).strip() or "unknown",
                        "licence": lic, "licence_url": em.get("LicenseUrl", {}).get("value", ""), "source": ii["descriptionurl"],
                        "date": em.get("DateTimeOriginal", {}).get("value", "")[:10], "size": list(im.size),
                        "year": year_of(re.sub(r"<[^>]+>", "", em.get("DateTimeOriginal", {}).get("value", "")), title)})
        print(f"{name} {im.size} {lic:12} {title[5:60]}")
    json.dump(credits, open(os.path.join(out, "credits.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
