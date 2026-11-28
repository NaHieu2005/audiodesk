"""Build the offline AudioDesk catalog snapshot from AutoEq and Wikimedia Commons."""

import argparse
import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from html import unescape
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit
from zoneinfo import ZoneInfo

import httpx

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "frontend/src/catalog-source.json"
PHOTOS = ROOT / "frontend/public/catalog"
REVISION = "7ae0f56d53074872b028649617a22bbb4232feb7"
USER_AGENT = "AudioDeskCatalog/1.0 (https://github.com/NaHieu2005/audiodesk)"
INDEX_ENTRY = re.compile(r"^- \[(?P<name>[^\]\n]+)\]\(\./(?P<path>.+?)\) by ", re.M)
LICENSES = {
    "CC0": "https://creativecommons.org/publicdomain/zero/1.0/",
    "CC BY 4.0": "https://creativecommons.org/licenses/by/4.0/",
    "CC BY-SA 2.1 jp": "https://creativecommons.org/licenses/by-sa/2.1/jp/",
    "CC BY-SA 3.0": "https://creativecommons.org/licenses/by-sa/3.0/",
    "CC BY-SA 4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
}


@dataclass(frozen=True)
class Selection:
    slug: str
    entry: str
    brand: str
    demo_price_vnd: int
    commons_file: str | None = None
    display_name: str | None = None


# Demo prices are editorial inputs. Only model names and form factors come from AutoEq.
SELECTIONS = (
    Selection(
        "sennheiser-hd-650", "Sennheiser HD 650", "Sennheiser", 8490000, "Sennheiser HD650 headphones.jpg"
    ),
    Selection(
        "apple-airpods-pro-2",
        "Apple AirPods Pro2",
        "Apple",
        5490000,
        "AirPods Pro (2nd generation).jpg",
        "Apple AirPods Pro (thế hệ 2)",
    ),
    Selection("sony-mdr-7506", "Sony MDR-7506", "Sony", 2490000, "Sony MDR-7506 7615.jpg"),
    Selection(
        "samsung-galaxy-buds2-pro",
        "Samsung Galaxy Buds2 Pro",
        "Samsung",
        3290000,
        "Samsung Galaxy Buds 2 Pro.png",
    ),
    Selection(
        "audio-technica-ath-m70x",
        "Audio-Technica ATH-M70x",
        "Audio-Technica",
        6490000,
        "Audio-Technica ATH-M70x Headphones.jpg",
    ),
    Selection("sony-wf-1000xm4", "Sony WF-1000XM4", "Sony", 4190000, "Sony WF-1000XM4.jpg"),
    Selection(
        "bose-quietcomfort-earbuds-ii",
        "Bose QuietComfort Earbuds II",
        "Bose",
        5690000,
        "Bose QuietComfort Earbuds II.jpg",
    ),
    Selection("sony-wfc500", "Sony WF-C500", "Sony", 1590000, "Sony in-ear headphone WF-C500.jpg"),
    Selection("sony-wh-1000xm5", "Sony WH-1000XM5", "Sony", 7690000),
    Selection("audio-technica-ath-m50x", "Audio-Technica ATH-M50x", "Audio-Technica", 3790000),
    Selection("akg-k371", "AKG K371", "AKG", 3590000),
    Selection("moondrop-aria", "Moondrop Aria", "Moondrop", 1790000),
)
CATEGORY_FILES = {
    "category-dac": "KORG DS-DAC-10 - 1-bit USB-DAC (photozou 208854840).jpg",
    "category-cables": "Earphone jack audio cable.jpg",
    "category-speakers": "Altec Lansing Bookshelf Speakers.jpg",
}


def fetch(client: httpx.Client, url: str, max_bytes: int, *, params=None) -> tuple[bytes, str]:
    with client.stream("GET", url, params=params) as response:
        response.raise_for_status()
        body = bytearray()
        for part in response.iter_bytes():
            if len(body) + len(part) > max_bytes:
                raise ValueError(f"Response exceeds size limit for {response.url.host}")
            body.extend(part)
        return bytes(body), response.headers.get("content-type", "").split(";", 1)[0]


def extract_models(index: str, revision: str) -> list[dict]:
    entries = {}
    for match in INDEX_ENTRY.finditer(index):
        path = unquote(match["path"])
        directory = path.rsplit("/", 1)[0]
        form = next((form for form in ("over-ear", "in-ear") if directory.endswith(form)), None)
        if form:
            entries.setdefault(match["name"], (path, form))

    products = []
    for selection in SELECTIONS:
        if selection.entry not in entries:
            raise ValueError(f"Selected model missing from AutoEq: {selection.entry}")
        path, form = entries[selection.entry]
        products.append(
            {
                "id": selection.slug,
                "name": selection.display_name or selection.entry,
                "brand": selection.brand,
                "form": form,
                "price": selection.demo_price_vnd,
                "source": f"https://github.com/jaakkopasanen/AutoEq/tree/{revision}/results/{quote(path)}",
                "photo": None,
            }
        )
    return products


def fetch_photos(client: httpx.Client) -> tuple[dict[str, dict], dict[str, bytes]]:
    titles = {item.slug: item.commons_file for item in SELECTIONS if item.commons_file}
    titles.update(CATEGORY_FILES)
    filenames = {slug: f"File:{filename}" for slug, filename in titles.items()}
    body, _ = fetch(
        client,
        "https://commons.wikimedia.org/w/api.php",
        2_000_000,
        params={
            "action": "query",
            "format": "json",
            "formatversion": 2,
            "maxlag": 5,
            "prop": "imageinfo",
            "iiprop": "url|extmetadata",
            "iiurlwidth": 640,
            "titles": "|".join(filenames.values()),
        },
    )
    payload = json.loads(body)
    if "error" in payload:
        raise ValueError("Wikimedia Commons could not return image metadata. Try again later.")
    pages = {page["title"]: page.get("imageinfo", []) for page in payload["query"]["pages"]}
    photos = {}
    assets = {}
    for slug, title in filenames.items():
        if not pages.get(title):
            raise ValueError(f"No Wikimedia file metadata for {title}")
        info = pages[title][0]
        metadata = info["extmetadata"]
        license_name = metadata.get("LicenseShortName", {}).get("value", "")
        artist = unescape(re.sub(r"<[^>]+>", "", metadata.get("Artist", {}).get("value", ""))).strip()
        if license_name not in LICENSES or not artist:
            raise ValueError(f"Unsupported or incomplete photo attribution for {title}")
        image_url = info["thumburl"].split("?", 1)[0]
        image_location = urlsplit(image_url)
        if image_location.scheme != "https" or image_location.hostname not in {
            "thumb.wikimedia.org",
            "upload.wikimedia.org",
        }:
            raise ValueError(f"Unexpected image host for {title}")
        body, content_type = fetch(client, image_url, 2_500_000)
        extension = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}.get(content_type)
        if extension is None:
            raise ValueError(f"Unexpected image content type for {title}")
        filename = f"{slug}.{extension}"
        assets[filename] = body
        photos[slug] = {
            "path": f"/catalog/{filename}",
            "title": title.removeprefix("File:"),
            "author": artist,
            "license": license_name,
            "licenseUrl": LICENSES[license_name],
            "source": f"https://commons.wikimedia.org/wiki/{quote(title.replace(' ', '_'), safe=':')}",
            "resized": info["thumburl"].split("?", 1)[0] != info["url"].split("?", 1)[0],
        }
    return photos, assets


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", default=REVISION, help="AutoEq commit SHA to import")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-f0-9]{40}", args.revision):
        parser.error("--revision must be a full 40-character Git commit SHA")

    try:
        with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=20) as client:
            url = f"https://raw.githubusercontent.com/jaakkopasanen/AutoEq/{args.revision}/results/INDEX.md"
            index, _ = fetch(client, url, 4_000_000)
            products = extract_models(index.decode("utf-8"), args.revision)
            photos, assets = fetch_photos(client)
    except (httpx.HTTPError, ValueError, KeyError, OSError) as exc:
        sys.exit(f"Catalog import stopped: {exc}. The existing snapshot was kept.")

    for product in products:
        product["photo"] = photos.get(product["id"])
    snapshot = {
        "revision": args.revision,
        "importedOn": datetime.now(ZoneInfo("Asia/Bangkok")).date().isoformat(),
        "products": products,
        "categoryPhotos": {slug: photos[slug] for slug in CATEGORY_FILES},
    }
    PHOTOS.mkdir(parents=True, exist_ok=True)
    for filename, contents in assets.items():
        (PHOTOS / filename).write_bytes(contents)
    pending = SNAPSHOT.with_suffix(".tmp")
    pending.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    pending.replace(SNAPSHOT)
    print(
        f"Imported {len(products)} models and {len(assets)} licensed photos, including category references."
    )


if __name__ == "__main__":
    main()
