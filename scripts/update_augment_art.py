"""Build the offline display catalog from Tencent's original full-size icons."""

import argparse
import json
from io import BytesIO
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

import requests
from PIL import Image
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ROOT = Path(__file__).resolve().parents[1] / "lolhex" / "data"
INDEX = "https://game.gtimg.cn/images/lol/act/img/js/kiwi/kiwi_augments.json"
PREFIX = "https://game.gtimg.cn/images/lol/act/img/rune/"


def download(url):
    with requests.Session() as session:
        session.mount("https://", HTTPAdapter(max_retries=Retry(
            total=3, backoff_factor=0.5, status_forcelist=[429, 500, 502, 503, 504])))
        response = session.get(url, timeout=20)
        response.raise_for_status()
        return response.content


def source_map(rows, static):
    urls = {str(a["augmentID"]): a["large_Icon"] for a in rows if a.get("large_Icon")}
    # A retired entry may still be present in the bundled statistics.
    for key, meta in static.items():
        icon = meta.get("icon") or ""
        if icon.endswith("_large.png"):
            urls.setdefault(key, icon)
        elif icon.endswith("_small.png"):
            urls.setdefault(key, icon.removesuffix("_small.png") + "_large.png")
    for url in urls.values():
        if not url.startswith(PREFIX) or not url.endswith(".png") or "/" in url[len(PREFIX):]:
            raise ValueError(url)
    return {key: url[len(PREFIX):] for key, url in sorted(urls.items())}


def fetch(name):
    content = download(PREFIX + name)
    if not content.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError(name)
    with Image.open(BytesIO(content), formats=["PNG"]) as image:
        image.verify()
    return name, content


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path)
    args = parser.parse_args()
    rows = json.loads(args.index.read_bytes() if args.index else download(INDEX))
    static = json.loads((ROOT / "static_bundled.json").read_bytes())["augments"]
    mapping = source_map(rows, static)
    missing = json.loads((ROOT / "bundled/augments.json").read_bytes()).keys() - mapping.keys()
    if missing:
        raise ValueError(f"Missing icon URLs for {sorted(missing)}")
    with ThreadPoolExecutor(max_workers=5) as pool:
        files = dict(pool.map(fetch, sorted(set(mapping.values()))))
    files["index.json"] = json.dumps(mapping, sort_keys=True, indent=2).encode()
    target = ROOT / "augment_art.zip"
    temporary = target.with_suffix(".zip.tmp")
    with ZipFile(temporary, "w", compression=ZIP_STORED) as bundle:
        for name, blob in files.items():
            bundle.writestr(ZipInfo(name), blob)
    temporary.replace(target)
    print(f"{len(mapping)} IDs, {len(files)-1} icons, {target.stat().st_size} bytes")


if __name__ == "__main__":
    main()
