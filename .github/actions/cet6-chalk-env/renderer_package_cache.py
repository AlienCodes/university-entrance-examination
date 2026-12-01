"""Share signed Ubuntu package bytes across the Aiden workers; APT still selects the versions."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
from http.client import HTTPException
import json
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
from urllib.parse import quote, unquote, urlsplit
from urllib.request import Request, urlopen
import zipfile


REPO = 'AlienCodes/university-entrance-examination'
TAG = 'ielts-academic-aiden-cache-13-6-2'
MANIFEST = Path(__file__).with_name('noble-render-packages.json')
MIRRORS = ('https://azure.archive.ubuntu.com/ubuntu/', 'https://mirrors.mit.edu/ubuntu/',
           'https://archive.ubuntu.com/ubuntu/', 'https://mirror.math.princeton.edu/pub/ubuntu/')


def checked(path, size, digest):
    if not path.is_file() or path.stat().st_size != size:
        return False
    with path.open('rb') as inp:
        return hashlib.file_digest(inp, 'sha256').hexdigest() == digest


def fetch_deb(entry):
    pool, size, sha = entry
    for mirror in MIRRORS:
        try:
            request = Request(mirror + quote(pool, safe='/+~.:-'), headers={'User-Agent': 'IELTS-render-archive'})
            with urlopen(request, timeout=25) as response:
                data = response.read(size + 1)
        except (OSError, HTTPException):
            continue
        if len(data) == size and hashlib.sha256(data).hexdigest() == sha:
            return Path(pool).name, data
    raise RuntimeError(f'Could not retrieve the signed Ubuntu package {pool}')


def build(path, manifest):
    with ThreadPoolExecutor(max_workers=8) as pool, zipfile.ZipFile(path, 'w') as archive:
        for name, data in pool.map(fetch_deb, manifest['archives']):
            archive.writestr(zipfile.ZipInfo(name, (2026, 12, 1, 0, 0, 0)), data)
    if not checked(path, manifest['bytes'], manifest['sha256']):
        raise ValueError('Rebuilt Ubuntu package cache differs from the verified archive')


def published(manifest):
    name = manifest['asset']
    record = subprocess.check_output(
        ['gh', 'api', f'repos/{REPO}/releases/tags/{TAG}', '--jq',
         f'.assets[] | select(.name == "{name}") | [.size,.digest] | @tsv'], text=True).strip()
    if record and record != f"{manifest['bytes']}\tsha256:{manifest['sha256']}":
        raise ValueError(f'Unexpected size or SHA-256 for {name} on GitHub')
    return bool(record)


def publish():
    manifest = json.loads(MANIFEST.read_bytes())
    if published(manifest):
        return
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / manifest['asset']
        build(path, manifest)
        uploaded = subprocess.run(['gh', 'release', 'upload', TAG, str(path), '--repo', REPO])
        if not published(manifest):
            uploaded.check_returncode()
            raise ValueError('GitHub did not return the package cache digest')


def plan_files(archive, plan, destination):
    files = []
    available = set(archive.namelist())
    algorithms = {'MD5Sum': 'md5', 'SHA1': 'sha1', 'SHA256': 'sha256', 'SHA512': 'sha512'}
    for line in plan.splitlines():
        if not line.startswith("'"):
            continue
        uri, filename, size, fingerprint = shlex.split(line)
        member = unquote(urlsplit(uri).path.rsplit('/', 1)[-1])
        if member not in available:
            continue
        if not re.fullmatch(r'[a-z0-9][a-zA-Z0-9.+_:%~-]*\.deb', filename):
            raise ValueError('Invalid archive destination from APT')
        kind, _, digest = fingerprint.partition(':')
        if kind not in algorithms or archive.getinfo(member).file_size != int(size):
            continue
        data = archive.read(member)
        if hashlib.new(algorithms[kind], data).hexdigest() != digest:
            continue
        out = destination / filename
        out.write_bytes(data)
        files.append(out)
    return files


def seed(folder, source, install):
    manifest = json.loads(MANIFEST.read_bytes())
    bundle = folder / manifest['asset']
    if not bundle.exists():
        url = f'https://github.com/{REPO}/releases/download/{TAG}/{bundle.name}'
        subprocess.run(['curl', '--fail', '--silent', '--show-error', '--location', '--retry', '2',
                        '--connect-timeout', '8', '--max-time', '120', '--output', str(bundle), url], check=True)
    if not checked(bundle, manifest['bytes'], manifest['sha256']):
        bundle.unlink(missing_ok=True)
        raise ValueError('Downloaded Ubuntu package cache differs from its pinned digest')
    plan = subprocess.check_output(
        ['apt-get', '-qq', '--print-uris', '-o', 'Debug::NoLocking=1', '-o', 'Dir::Etc::sourceparts=-',
         '-o', 'Dir::Etc::sourcelist=' + str(source), *install], text=True, timeout=45)
    with tempfile.TemporaryDirectory(dir=folder) as stage, zipfile.ZipFile(bundle) as archive:
        files = plan_files(archive, plan, Path(stage))
        if files:
            subprocess.run(['sudo', '-n', 'install', '-m', '0644', '-t', '/var/cache/apt/archives/', *files], check=True)
    print(f'Loaded {len(files)} packages matching the current signed APT plan from GitHub.', flush=True)


if __name__ == '__main__':
    publish()
