#!/usr/bin/env python3
"""Refresh CloudStream metadata and validate repository manifests.

Downloads each upstream .cs3 binary, computes SHA-256 from the exact bytes,
and updates fileHash/fileSize only after a successful, non-empty download.
Never publishes a placeholder checksum.
"""
import hashlib
import json
import urllib.error
import urllib.request
from pathlib import Path

UPSTREAM = "https://raw.githubusercontent.com/phisher98/cloudstream-extensions-phisher/builds/plugins.json"
ALLOWED = {
    "AllMovieLandProvider", "AnimeDekhoProvider", "Animedubhindi", "AnimePahe",
    "Animesalt", "Aniworld", "Anizone", "Cinemacity", "DudeFilms",
    "Fivemovierulz", "FourKHDHub", "HDhub4u", "Hdmovie2", "HiAnime",
    "Hindmoviez", "MassTamilanProvider", "MovieBoxProvider", "Movies4u",
    "MoviesDrive", "MultiMoviesProvider", "TamilMV", "ToonHub", "Toonstream",
    "UHDmoviesProvider", "VegaMovies", "XonProvider",
}
HEADERS = {"User-Agent": "Telugu-CloudStream-Repo-builder"}
TIMEOUT = 40

def fetch(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as response:
        data = response.read()
        if response.status != 200 or not data:
            raise RuntimeError(f"Empty or unsuccessful response for {url}")
        return data

def main():
    source = json.loads(fetch(UPSTREAM))
    selected = [dict(item) for item in source if item.get("internalName") in ALLOWED]
    found = {item.get("internalName") for item in selected}
    missing = ALLOWED - found
    if missing:
        raise SystemExit("Missing upstream providers: " + ", ".join(sorted(missing)))

    failures = []
    for item in selected:
        try:
            binary = fetch(item["url"])
            item["fileSize"] = len(binary)
            item["fileHash"] = "sha256-" + hashlib.sha256(binary).hexdigest()
        except Exception as exc:
            failures.append(f"{item.get('internalName')}: {exc}")

    if failures:
        raise SystemExit("Refusing to write partial metadata:\n" + "\n".join(failures))

    path = Path("plugins.json")
    path.write_text(json.dumps(selected, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    validate()
    print(f"Updated and verified {len(selected)} CloudStream plugin entries.")

def validate():
    repo = json.loads(Path("repo.json").read_text(encoding="utf-8-sig"))
    plugins = json.loads(Path("plugins.json").read_text(encoding="utf-8"))
    if repo.get("manifestVersion") != 1 or not repo.get("pluginLists"):
        raise SystemExit("Invalid CloudStream repo.json")
    names = [p.get("internalName") for p in plugins]
    if len(names) != len(set(names)):
        raise SystemExit("Duplicate CloudStream internalName")
    for p in plugins:
        if not p.get("url", "").endswith(".cs3"):
            raise SystemExit(f"Invalid .cs3 URL: {p.get('internalName')}")
        if not str(p.get("fileHash", "")).startswith("sha256-"):
            raise SystemExit(f"Missing SHA-256: {p.get('internalName')}")
        if not isinstance(p.get("fileSize"), int) or p["fileSize"] <= 0:
            raise SystemExit(f"Invalid fileSize: {p.get('internalName')}")

    manifest = json.loads(Path("nuvio/manifest.json").read_text(encoding="utf-8"))
    for scraper in manifest.get("scrapers", []):
        target = Path("nuvio") / scraper["filename"]
        if not target.is_file():
            raise SystemExit(f"Missing Nuvio scraper file: {target}")
    print("Repository manifests and local scraper references are valid.")

if __name__ == "__main__":
    main()
