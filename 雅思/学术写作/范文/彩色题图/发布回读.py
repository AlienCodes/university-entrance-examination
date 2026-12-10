"""Read every release asset, including sets larger than the first API page."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
from urllib.request import Request, urlopen

from 打包 import BASE, RECEIPT, REPO, TAG, published_names, verify_release


def fetch_assets(dest, public=False):
    # A release tag only becomes a public REST lookup after publication.
    # The CLI also locates drafts and returns their stable numeric API URL.
    info = json.loads(
        subprocess.check_output(
            ["gh", "release", "view", TAG, "--repo", REPO, "--json", "apiUrl,isDraft,url,tagName"]
        )
    )
    if info["tagName"] != TAG or (public and info["isDraft"]):
        raise ValueError("Unexpected release or visibility")
    release_id = info["apiUrl"].rstrip("/").rsplit("/", 1)[-1]
    if not release_id.isdigit():
        raise ValueError("Invalid release API URL")
    listings = subprocess.check_output(
        [
            "gh",
            "api",
            "--paginate",
            f"repos/{REPO}/releases/{release_id}/assets?per_page=100",
            "--jq",
            ".[] | [.id,.name,.size] | @tsv",
        ],
        text=True,
    )
    assets = {}
    for line in listings.splitlines():
        identifier, name, size = line.split("\t")
        if name in assets:
            raise ValueError(("Duplicate asset", name))
        assets[name] = (identifier, int(size))
    if set(assets) != published_names() | {RECEIPT}:
        raise ValueError(("Wrong published inventory", set(assets) ^ (published_names() | {RECEIPT})))
    dest.mkdir(parents=True, exist_ok=True)

    def get(name):
        identifier, size = assets[name]
        tmp = dest / ("." + name + ".download")
        for attempt in range(4):
            try:
                with tmp.open("wb") as sink:
                    if public:
                        r = Request(
                            BASE + "/" + name,
                            headers={
                                "User-Agent": "IELTS-HD-Verification/1.0",
                                "Accept": "application/octet-stream",
                            },
                        )
                        with urlopen(r, timeout=80) as stream:
                            shutil.copyfileobj(stream, sink, 1024 * 1024)
                    else:
                        cmd = [
                            "gh",
                            "api",
                            "-H",
                            "Accept: application/octet-stream",
                            f"repos/{REPO}/releases/assets/{identifier}",
                        ]
                        subprocess.run(cmd, stdout=sink, check=True, timeout=180)
                if tmp.stat().st_size != size:
                    raise OSError(("Incomplete download", name, size))
                os.replace(tmp, dest / name)
                return
            except (OSError, subprocess.SubprocessError):
                if attempt == 3:
                    raise
                time.sleep(2**attempt)

    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(get, assets))
    verify_release(dest)
    print(f"Downloaded and checked all {len(assets)} assets from {info['url']}.", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("dest", type=Path)
    p.add_argument("--public", action="store_true")
    args = p.parse_args()
    fetch_assets(args.dest, args.public)
