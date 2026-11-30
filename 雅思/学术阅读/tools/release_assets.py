"""Read all release assets, including pages beyond GitHub's first hundred."""
from functools import lru_cache
import argparse
import hashlib
import json
import os
import random
import shutil
import tempfile
from http.client import IncompleteRead
from urllib.request import urlopen
from pathlib import Path
import subprocess
import sys
import time
from urllib.parse import quote


def is_rate_limited(reason):
    return any(part in reason.lower() for part in ("api rate limit", "secondary rate limit", "http 429"))


def rate_limit_delay(reason, attempt):
    if not is_rate_limited(reason):
        return None
    # Look up the core reset time only after GitHub actually reports a limit.
    # Secondary limits do not provide a reset in /rate_limit; back off in minutes.
    delay = 60 * (2 ** attempt)
    try:
        core = json.loads(subprocess.check_output(
            ["gh", "api", "rate_limit", "--jq", ".resources.core"],
            text=True, stderr=subprocess.PIPE, timeout=15))
        if core["remaining"] == 0:
            delay = max(1, core["reset"] - time.time() + 1)
    except (subprocess.SubprocessError, ValueError, KeyError, TypeError):
        pass
    return delay + random.uniform(1, 5)


def transient_read_error(error):
    reason = (error.stderr or '').lower()
    return is_rate_limited(reason) or any(part in reason for part in (
        'http 500', 'http 502', 'http 503', 'http 504', 'timed out', 'unexpected eof',
        'unexpected end of json input', 'connection reset'))


def read_github(command, destination=None):
    for attempt in range(3):
        try:
            if destination is None:
                return subprocess.check_output(command, text=True, stderr=subprocess.PIPE)
            with destination.open("wb") as output:
                subprocess.run(command, stdout=output, text=True, stderr=subprocess.PIPE, check=True)
            return
        except subprocess.CalledProcessError as exc:
            if attempt == 2 or not transient_read_error(exc):
                if exc.stderr:
                    sys.stderr.write(exc.stderr)
                raise
            delay = rate_limit_delay(exc.stderr or "", attempt)
            if delay is not None:
                print(f"GitHub read limit reached; retrying in {delay:.0f}s", file=sys.stderr, flush=True)
            time.sleep(delay if delay is not None else (2, 8)[attempt])


def upload_tag(tag):
    # The original 13–6 release contains 1,000 files and its public links are in use.
    return tag + '-2' if tag == 'ielts-academic-aiden-cache-13-6' else tag


def release_inventory(tag, repository):
    route = f"repos/{repository}/releases/tags/{quote(tag, safe='')}"
    release = json.loads(read_github(["gh", "api", route, "--jq", "{url,assets}"]))
    assets = release["assets"]
    endpoint = release["url"] + "/assets"
    # Verify the embedded list is complete even if GitHub caps the representation.
    # Asking for the next single item avoids fetching hundreds of unchanged assets again.
    unique = len({item["id"] for item in assets})
    next_item = read_github(["gh", "api", f"{endpoint}?per_page=1&page={unique + 1}", "--jq", "length"]).strip()
    if next_item != "0" or unique != len(assets):
        lines = read_github(["gh","api","--paginate","--jq",".[] | @json",endpoint+"?per_page=100"])
        assets = [json.loads(line) for line in lines.splitlines() if line.strip()]
    return {asset['name']:asset for asset in assets if asset['state']=='uploaded'}


@lru_cache(maxsize=12)
def inventory(tag, repo=None):
    repository = repo or os.getenv("GH_REPO") or os.getenv("GITHUB_REPOSITORY") or "{owner}/{repo}"
    assets = release_inventory(tag, repository)
    next_tag = upload_tag(tag)
    if next_tag != tag:
        for name, item in release_inventory(next_tag, repository).items():
            previous = assets.get(name)
            # Jobs already running at the time of the switch can still update a rolling receipt.
            if previous is None or (item['updated_at'], item['id']) >= (previous['updated_at'], previous['id']):
                assets[name] = item
    return assets


def fetch(asset,folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / asset['name']
    digest = asset.get('digest') or ''
    def matches(path):
        if path.stat().st_size != asset['size']:
            return False
        if not digest.startswith('sha256:'):
            return True
        with path.open('rb') as stream:
            return hashlib.file_digest(stream, 'sha256').hexdigest() == digest[7:]
    if dest.is_file() and digest.startswith('sha256:') and matches(dest):
        return dest
    with tempfile.NamedTemporaryFile(dir=folder,prefix=dest.name+'.',suffix='.partial',delete=False) as temp:
        tmp = Path(temp.name)
    try:
        public = asset.get('browser_download_url') or ''
        if digest.startswith('sha256:') and public.startswith('https://github.com/') and '/releases/download/' in public:
            try:
                with urlopen(public, timeout=90) as response, tmp.open('wb') as out:
                    shutil.copyfileobj(response, out, length=1024*1024)
                if matches(tmp):
                    tmp.replace(dest)
                    return dest
            except (OSError, EOFError, IncompleteRead):
                pass
        # A named CDN URL can change during replacement. Fall back to the
        # immutable API asset ID and verify the advertised digest again.
        read_github(['gh','api','-H','Accept: application/octet-stream',asset['url']], destination=tmp)
        if not matches(tmp):
            raise ValueError('GitHub asset size or checksum differs: '+asset['name'])
        tmp.replace(dest)
        return dest
    finally:
        tmp.unlink(missing_ok=True)


def upload(tag, file, *, replace=False):
    """Recover a timed-out transfer without replacing an immutable asset."""
    path=Path(file)
    command=['gh','release','upload',upload_tag(tag),str(path)]
    if replace:
        command.append('--clobber')
    for delay in (0,3,12,30):
        if delay:
            time.sleep(delay)
        attempt=subprocess.run(command, capture_output=True, text=True)
        inventory.cache_clear()
        if attempt.returncode==0:
            return
        # GitHub can finish writing the file even when the response is lost.
        try:
            remote=inventory(tag).get(path.name,{})
        except subprocess.CalledProcessError:
            remote={}
        if remote.get('size')==path.stat().st_size:
            with path.open('rb') as stream:
                expected='sha256:'+hashlib.file_digest(stream,'sha256').hexdigest()
            if remote.get('digest')==expected:
                return
        reason=attempt.stderr.casefold()
        if not any(s in reason for s in ('timeout','timed out','connection reset','unexpected eof',
                                          'http 500','http 502','http 503','http 504','tls handshake')):
            break
    raise subprocess.CalledProcessError(attempt.returncode,command,stderr=attempt.stderr)


if __name__=='__main__':
    if sys.argv[1:2] == ['upload']:
        parser = argparse.ArgumentParser()
        parser.add_argument('tag')
        parser.add_argument('files', nargs='+', type=Path)
        parser.add_argument('--replace', action='store_true')
        request = parser.parse_args(sys.argv[2:])
        for file in request.files:
            upload(request.tag, file, replace=request.replace)
        sys.exit(0)
    parser=argparse.ArgumentParser()
    parser.add_argument('tag')
    parser.add_argument('asset')
    parser.add_argument('folder',type=Path)
    parser.add_argument('--if-present',action='store_true')
    args=parser.parse_args()
    asset=inventory(args.tag).get(args.asset)
    if asset is not None:
        fetch(asset,args.folder)
    elif not args.if_present:
        raise SystemExit('Missing GitHub release asset: '+args.asset)
