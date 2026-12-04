"""Recover completed phrase recordings from an earlier run of this production workflow."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
import zipfile

from aiden_profile import IDENTITY, PAUSE_POLICY, rejected_sources
from aiden_recovery_index import AUXILIARY, DIAGNOSIS, REFILL, WORKFLOW, list_recordings, recording_match, recording_source, recovery_runs
from lesson import PID, PROJECT
from release_assets import fetch, inventory, rate_limit_delay, transient_read_error, upload_tag


REVIEW_TAKES = 5


def reviewed_master_failures():
    return rejected_sources(PID)


def diagnostic_reports(report):
    """Keep the latest attempt at its original path and four prior attempts in bounded slots."""
    latest = report.parent / 'rejected' / report.name
    yield latest
    for slot in range(1, REVIEW_TAKES):
        stem = hashlib.sha256(f'{report.stem}:rereading:{slot}'.encode()).hexdigest()
        yield latest.with_name(stem + '.json')


def rejected_seed(report, key, printed):
    if (not isinstance(key,str) or not re.fullmatch(re.escape(PID) + r":[1-9]\d*",key)
            or not isinstance(printed,str) or not printed.strip() or not report.is_file()):
        return None
    entry = json.loads(report.read_bytes())
    if (entry.get("accepted") is not False or entry.get("key") != key or entry.get("printed") != printed
            or type(entry.get("seed")) is not int or not entry.get("issue")):
        return None
    raw = report.with_suffix(".flac")
    if raw.is_file() and hashlib.sha256(raw.read_bytes()).hexdigest() == entry.get("sha256"):
        return entry["seed"]
    return None


def merge_master_reviews(old, new):
    """Retain every full-track finding for these same source bytes across snapshots."""
    if (old['sha256'], old['key'], old['printed']) != (new['sha256'], new['key'], new['printed']):
        raise ValueError('Master findings refer to different recordings')
    masters = [r for r in (old, new) if r.get('stage') == 'mastered-mp3']
    result = dict(masters[-1])
    issues = dict.fromkeys(issue for r in masters for issue in [*r.get('other_master_issues', []), r['issue']])
    issues.pop(result['issue'])
    if issues:
        result['other_master_issues'] = list(issues)
    else:
        result.pop('other_master_issues', None)
    examples = []
    for record in (old, new):
        for example in [record.get('source_example'), *record.get('other_source_examples', [])]:
            if example and example != result.get('source_example') and example not in examples:
                examples.append(example)
    if examples:
        result['other_source_examples'] = examples
    return result


def save_master_failure(raw, data, key, printed, issue):
    digest = data["sha256"]
    if type(data.get("seed")) is not int or data.get("policy") != PAUSE_POLICY:
        raise ValueError("Missing seed or narration policy for a mastered recording")
    folder = raw.parent / "rejected"
    folder.mkdir(exist_ok=True)
    note = folder / (digest + ".json")
    existing = rejected_seed(note, key, printed) is not None
    content = raw.read_bytes()
    if not content.startswith(b"fLaC") or hashlib.sha256(content).hexdigest() != digest:
        raise ValueError("A mastered failure must refer to its original FLAC")
    evidence = dict(data, accepted=False, key=key, printed=printed, stage="mastered-mp3", issue=issue)
    if existing:
        old = json.loads(note.read_bytes())
        evidence = merge_master_reviews(old, evidence)
        if evidence == old:
            return
    else:
        note.with_suffix(".flac").write_bytes(content)
    temporary = note.with_suffix('.tmp')
    temporary.write_text(json.dumps(evidence, ensure_ascii=False))
    temporary.replace(note)


def previous_master_failures(folder, key, printed):
    for note in (folder / "rejected").glob("*.json"):
        data = json.loads(note.read_bytes())
        if (data.get("stage") == "mastered-mp3" and data.get("policy") == PAUSE_POLICY
                and data.get("sha256") == note.stem
                and data.get("key") == key and data.get("printed") == printed
                and rejected_seed(note, key, printed) is not None):
            for issue in [*data.get("other_master_issues", []), data["issue"]]:
                if key in ("C10T4P2:36", "C11T4P3:13", "C11T4P3:25", "C12T2P1:14", "C12T2P1:26", "C9T1P3:15", "C13T1P2:45", "C13T2P2:25", "C13T2P2:26", "C12T3P1:19", "C10T3P3:2", "C10T3P3:10", "C8T3P1:10", "C8T3P1:21", "C8T3P1:22",
                           "C10T1P1:33", "C10T2P2:19", "C10T2P2:27", "C9T2P2:25", "C9T2P2:27", "C9T2P2:36", "C8T1P3:15", "C8T1P3:29", "C7T3P1:39", "C7T4P1:37",
                           "C8T4P2:23", "C8T4P2:27", "C6T2P3:12", "C6T2P3:19"):
                    from aiden_recorded_reference import rechecked_master_takes
                    if (key, note.stem, printed, issue) in rechecked_master_takes(key.split(':', 1)[0]):
                        continue
                if key == "C7T2P3:6":
                    from aiden_recorded_reference import rechecked_transport_takes
                    if (note.stem, printed, issue) in rechecked_transport_takes():
                        continue
                if key in ("C9T1P1:9", "C9T1P1:13", "C9T1P1:21", "C9T1P1:32"):
                    from aiden_perkin import rechecked_chemist_master
                    if rechecked_chemist_master(note.stem, printed, issue):
                        continue
                if key == "C9T1P1:31":
                    from aiden_pullar import rechecked_master
                    if rechecked_master(note.stem, printed, issue):
                        continue
                if key == "C9T1P1:41":
                    from aiden_aniline import rechecked_master
                    if rechecked_master(note.stem, printed, issue):
                        continue
                if key == "C10T4P3:32":
                    from aiden_evolution_names import rechecked_raff_time
                    if rechecked_raff_time(note.stem, printed, issue):
                        continue
                if key == "C10T4P3:38":
                    from aiden_evolution_names import rechecked_bachia_tree
                    if rechecked_bachia_tree(note.stem, printed, issue):
                        continue
                if key == "C7T2P1:4":
                    from aiden_pagoda import rechecked_hanshin_master
                    if rechecked_hanshin_master(note.stem, printed, issue):
                        continue
                if key == "C7T2P1:31":
                    from aiden_pronunciation import rechecked_craftsmen_join
                    if rechecked_craftsmen_join(note.stem, printed, issue):
                        continue
                if key == "C7T3P2:28":
                    from aiden_place_names import rechecked_aleut_join
                    if rechecked_aleut_join(note.stem, printed, issue):
                        continue
                yield note.stem, data["seed"], issue


def keep_alternate(folder, stem, data, wav):
    """Keep distinct authenticated takes for a text-bound cache slot for fresh listening."""
    if type(data.get("seed")) is not int or data.get("stage") == "mastered-mp3":
        return
    directory = folder / "alternates" / stem
    directory.mkdir(parents=True, exist_ok=True)
    note = directory / (data["sha256"] + ".json")
    if note.exists() or len(list(directory.glob("*.json"))) >= REVIEW_TAKES:
        return
    note.with_suffix(".flac").write_bytes(wav)
    note.write_text(json.dumps(data, ensure_ascii=False))


def read_aac_returns(raw):
    report = json.loads(raw)
    if (report.get("lesson"), report.get("narrator")) != (PID, IDENTITY):
        raise ValueError("Saved AAC rereads belong to another lesson or voice")
    result = {}
    for row in report["takes"]:
        if (row.get("kind") != "pre-render-aac" or not row.get("text") or not row.get("issue")
                or any(type(row.get(k)) is not int or row[k] < 1 for k in ("sentence", "phrase"))
                or any(not re.fullmatch(r"[0-9a-f]{64}", row.get(k, ""))
                       for k in ("flac_sha256", "master_mp3_sha256"))):
            raise ValueError("Incomplete source identity in saved AAC rereads")
        result[row["flac_sha256"]] = row
    return result


def merge_aac_returns(folder, raw):
    path = folder.parent / "native-aac-retakes.json"
    rows = read_aac_returns(raw)
    if path.is_file():
        rows.update(read_aac_returns(path.read_bytes()))
    temp = path.with_suffix(".recovery.tmp")
    temp.write_text(json.dumps(dict(lesson=PID, narrator=IDENTITY, takes=list(rows.values())), ensure_ascii=False))
    temp.replace(path)


def restore_archive(archive, folder, *, include_aac_returns=True, archived_sources=None):
    folder.mkdir(parents=True, exist_ok=True)
    restored = 0
    with zipfile.ZipFile(archive) as z:
        for note in z.namelist():
            if note == "native-aac-retakes.json":
                if include_aac_returns:
                    merge_aac_returns(folder, z.read(note))
                continue
            alt = re.fullmatch(r"aiden-takes/alternates/([0-9a-f]{64})/([0-9a-f]{64})\.json", note)
            if alt:
                data = json.loads(z.read(note))
                wav = z.read(note[:-5] + ".flac")
                if (data.get("sha256") != alt[2] or hashlib.sha256(wav).hexdigest() != alt[2]
                        or not wav.startswith(b"fLaC")):
                    raise ValueError("An alternate take differs from its saved bytes")
                if data.get("accepted") is False:
                    if (not re.fullmatch(re.escape(PID) + r":[1-9]\d*", data.get("key", ""))
                            or not data.get("printed") or not data.get("issue")):
                        raise ValueError("Rejected alternate lacks its printed phrase")
                elif data.get("policy") != PAUSE_POLICY or not data.get("transcript") or not data.get("timed"):
                    raise ValueError("Alternate take lacks its original recognition evidence")
                keep_alternate(folder, alt[1], data, wav)
                continue
            if re.fullmatch(r"aiden-takes/rejected/[0-9a-f]{64}\.json", note):
                details = z.read(note)
                data = json.loads(details)
                key, printed, seed = (data.get(k) for k in ("key", "printed", "seed"))
                if (data.get("accepted") is not False or not isinstance(key, str)
                        or not re.fullmatch(re.escape(PID) + r":[1-9]\d*", key)
                        or not printed or not data.get("issue") or type(seed) is not int):
                    continue
                if data.get("stage") == "mastered-mp3" and (
                    Path(note).stem != data.get("sha256") or data.get("policy") != PAUSE_POLICY
                ):
                    continue
                rejected = folder / "rejected" / Path(note).name
                previous = rejected_seed(rejected, key, printed)
                wav = z.read(note[:-5] + ".flac")
                if not wav.startswith(b"fLaC") or hashlib.sha256(wav).hexdigest() != data.get("sha256"):
                    raise ValueError("Rejected recording does not match its diagnostic evidence")
                if previous is not None:
                    old = json.loads(rejected.read_bytes())
                    if old['sha256'] == data['sha256'] and 'mastered-mp3' in (old.get('stage'), data.get('stage')):
                        merged = merge_master_reviews(old, data)
                        if merged != old:
                            rejected.write_text(json.dumps(merged, ensure_ascii=False))
                        continue
                    if previous >= seed:
                        if old["sha256"] != data["sha256"]:
                            keep_alternate(folder, rejected.stem, data, wav)
                        continue
                    if old["sha256"] != data["sha256"]:
                        keep_alternate(folder, rejected.stem, old, rejected.with_suffix(".flac").read_bytes())
                rejected.parent.mkdir(exist_ok=True)
                rejected.with_suffix(".flac").write_bytes(wav)
                rejected.write_bytes(details)
                continue
            if not re.fullmatch(r"aiden-takes/[0-9a-f]{64}\.json", note):
                continue
            details = z.read(note)
            data = json.loads(details)
            if data.get("policy") != PAUSE_POLICY or data.get("accepted") is False:
                continue
            wavename = note[:-5] + ".flac"
            wav = z.read(wavename)
            if (not data.get("transcript") or not data.get("timed") or not wav.startswith(b"fLaC")
                    or hashlib.sha256(wav).hexdigest() != data.get("sha256")):
                raise ValueError("An archived recording differs from its recognition evidence")
            if archived_sources is not None:
                archived_sources.add(data["sha256"])
            target = folder / Path(wavename).name
            meta = folder / Path(note).name
            if target.exists() and meta.exists():
                previous = json.loads(meta.read_bytes())
                if hashlib.sha256(target.read_bytes()).hexdigest() != previous.get("sha256"):
                    raise ValueError("A restored recording has inconsistent metadata")
                if previous["sha256"] != data["sha256"]:
                    keep_alternate(folder, target.stem, data, wav)
                continue
            target.write_bytes(wav)
            meta.write_bytes(details)
            restored += 1
    return restored


def restore_measured_phrase(archive, folder, sentence, phrase, artifact_id):
    """Restore checked takes normally and keep this measurement's raw trials with their report."""
    if type(artifact_id) is not int or artifact_id < 1:
        raise ValueError("Invalid measured-phrase artifact ID")
    name = f"{PID}-{sentence}.json"
    folder.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder.parent) as temp, zipfile.ZipFile(archive) as z:
        if name not in z.namelist():
            # An interrupted setup can upload the previously restored cache before the first trial.
            print(f"{PID}: no measurement for {sentence}.{phrase} in artifact {artifact_id}", flush=True)
            return 0
        report = z.read(name)
        data = json.loads(report)
        if ((data.get("lesson"), data.get("model"), data.get("scope")) != (PID, IDENTITY, "phrase")
                or type(data.get("sentence")) is not int or data["sentence"] != sentence
                or type(data.get("phrase")) is not int or data["phrase"] != phrase
                or type(data.get("phrase_passed")) is not bool or not isinstance(data.get("calls"), list)):
            raise ValueError("The diagnostic report belongs to a different phrase, scope or narrator")
        staged = Path(temp)
        recordings = []
        for index, call in enumerate(data["calls"]):
            if "recording" not in call:
                continue
            seed = call.get("seed")
            member = f"rendered/{PID}-{sentence}-{index}-{seed}.flac"
            if call.get("phase") != "generate" or type(seed) is not int or call["recording"] != member:
                raise ValueError("Unexpected source path in a measured phrase")
            wav = z.read(member)
            if not wav.startswith(b"fLaC") or hashlib.sha256(wav).hexdigest() != call.get("sha256"):
                raise ValueError("A measured trial differs from its original FLAC")
            (staged / "rendered").mkdir(exist_ok=True)
            (staged / member).write_bytes(wav)
            recordings.append(member)
        (staged / name).write_bytes(report)
        count = restore_archive(archive, folder, include_aac_returns=False)
        destination = folder.parent / "phrase-diagnostics" / str(artifact_id)
        # Publish the report last, after its relative recording links resolve.
        for member in (*recordings, name):
            target = destination / member
            target.parent.mkdir(parents=True, exist_ok=True)
            (staged / member).replace(target)
    return count


def snapshot_names():
    return (PID + "-takes-a.zip", PID + "-takes-b.zip")


def remember_archived(folder, digests):
    receipt = folder.parent / "native-archived-source-digests.json"
    temporary = receipt.with_suffix(".tmp")
    temporary.write_text(json.dumps(sorted(set(digests))))
    temporary.replace(receipt)


def pack_snapshot(folder, archive):
    recordings = {}
    with zipfile.ZipFile(archive, "w") as result:
        for note in sorted(folder.glob("*.json")):
            if not re.fullmatch(r"[0-9a-f]{64}", note.stem):
                continue
            data = json.loads(note.read_bytes())
            if data.get("policy") != PAUSE_POLICY or not data.get("transcript") or not data.get("timed"):
                continue
            wav = note.with_suffix(".flac")
            with wav.open("rb") as src:
                digest = hashlib.file_digest(src, "sha256").hexdigest()
            if digest != data["sha256"]:
                raise ValueError("Recording no longer matches its recognition evidence: " + note.stem)
            recordings[note.stem] = digest
            result.write(wav, "aiden-takes/" + wav.name)
            result.write(note, "aiden-takes/" + note.name, compress_type=zipfile.ZIP_DEFLATED)
        for note in sorted((folder / "rejected").glob("*.json")):
            if not re.fullmatch(r"[0-9a-f]{64}", note.stem):
                continue
            data = json.loads(note.read_bytes())
            if data.get("stage") == "mastered-mp3" and (
                note.stem != data.get("sha256") or data.get("policy") != PAUSE_POLICY
            ):
                continue
            if rejected_seed(note,data.get("key"),data.get("printed")) is None:
                continue
            wav = note.with_suffix(".flac")
            result.write(wav, "aiden-takes/rejected/" + wav.name)
            result.write(note, "aiden-takes/rejected/" + note.name, compress_type=zipfile.ZIP_DEFLATED)
        for note in sorted((folder / "alternates").glob("*/*.json")):
            if not all(re.fullmatch(r"[0-9a-f]{64}", name) for name in (note.stem, note.parent.name)):
                continue
            data = json.loads(note.read_bytes())
            wav = note.with_suffix(".flac")
            if data.get("sha256") != note.stem or hashlib.sha256(wav.read_bytes()).hexdigest() != note.stem:
                raise ValueError("Cannot archive an alternate recording with a different digest")
            for item in (note, wav):
                result.write(item, "aiden-takes/" + item.relative_to(folder).as_posix())
        returned = folder.parent / "native-aac-retakes.json"
        if returned.is_file():
            read_aac_returns(returned.read_bytes())
            result.write(returned, returned.name, compress_type=zipfile.ZIP_DEFLATED)
        manifest = dict(lesson=PID, narrator=IDENTITY, policy=PAUSE_POLICY, takes=recordings)
        result.writestr("snapshot.json", json.dumps(manifest, sort_keys=True))
    return len(recordings)


def restore_snapshot(stage, folder, archived_sources=None):
    names = snapshot_names()
    try:
        candidates = [a for name, a in inventory(stage).items() if name in names]
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"{PID}: snapshot inventory unavailable ({type(exc).__name__}), checking saved job artifacts", flush=True)
        return
    if not candidates:
        return
    for asset in sorted(candidates, key=lambda a: a["id"], reverse=True):
        try:
            with tempfile.TemporaryDirectory(dir=folder.parent) as temp:
                path = fetch(asset, temp)
                with zipfile.ZipFile(path) as z:
                    info = json.loads(z.read("snapshot.json"))
                    if (info["lesson"], info["narrator"], info["policy"]) != (PID, IDENTITY, PAUSE_POLICY):
                        raise ValueError("Snapshot belongs to a different lesson or narrator")
                    notes = {Path(n).stem for n in z.namelist() if re.fullmatch(r"aiden-takes/[a-f0-9]{64}\.json", n)}
                    if not notes or notes != set(info["takes"]):
                        raise ValueError("Incomplete snapshot")
                    for name in notes:
                        note = json.loads(z.read("aiden-takes/" + name + ".json"))
                        if note["sha256"] != info["takes"][name] or note.get("policy") != PAUSE_POLICY:
                            raise ValueError("Snapshot and recognition report disagree")
                count = restore_archive(path, folder)
                if archived_sources is not None:
                    archived_sources.update(info["takes"].values())
            print(f"{PID}: recovered {count} accepted takes from {asset['name']}", flush=True)
        except (KeyError, OSError, ValueError, zipfile.BadZipFile, subprocess.SubprocessError) as exc:
            print(f"{PID}: unable to restore {asset['name']} ({type(exc).__name__}), checking the preceding copy", flush=True)


class PeriodicSnapshot:
    def __init__(self, folder):
        self.folder = folder
        group = os.environ.get("IELTS_AIDEN_BATCH", "")
        self.stage = os.environ.get("STAGING") if group in ("13-6", "5-1") else None
        allowed = (WORKFLOW, AUXILIARY, REFILL) if group == "13-6" else (WORKFLOW,)
        workflow_ref = os.environ.get("GITHUB_WORKFLOW_REF", "")
        if (self.stage != "ielts-academic-aiden-cache-" + group
                or not any("/" + path + "@" in workflow_ref for path in allowed)):
            self.stage = None
        self.next_check = time.monotonic() + 600
        self.saved_files = set()

    def after_sentence(self, *, force=False, required_sources=None):
        now = time.monotonic()
        if not self.stage or (not force and now < self.next_check):
            return
        self.next_check = now + 600
        try:
            files = {(str(note.relative_to(self.folder)),hashlib.sha256(note.read_bytes()).digest())
                     for pattern in ("*.json", "rejected/*.json", "alternates/*/*.json")
                     for note in self.folder.glob(pattern)}
            returned = self.folder.parent / "native-aac-retakes.json"
            if returned.is_file():
                files.add((returned.name, hashlib.sha256(returned.read_bytes()).digest()))
            if not files and required_sources:
                raise ValueError("The completed recording has no source takes to archive")
            if not files or files == self.saved_files:
                return
            inventory.cache_clear()
            remote = inventory(self.stage)
            names = snapshot_names()
            # Keep the newest verified generation while replacing the earlier one.
            target = min(names, key=lambda name: remote.get(name, {}).get("id", 0))
            with tempfile.TemporaryDirectory(dir=self.folder.parent) as temp:
                archive = Path(temp) / target
                count = pack_snapshot(self.folder, archive)
                with zipfile.ZipFile(archive) as packed:
                    archived = set(json.loads(packed.read("snapshot.json"))["takes"].values())
                if required_sources and required_sources - archived:
                    raise ValueError(f"Completed recording sources missing from snapshot: {sorted(required_sources - archived)}")
                if not count:
                    return
                with archive.open("rb") as src:
                    digest = "sha256:" + hashlib.file_digest(src, "sha256").hexdigest()
                subprocess.run(["gh", "release", "upload", upload_tag(self.stage), str(archive), "--clobber"], check=True, timeout=120)
                inventory.cache_clear()
                asset = inventory(self.stage).get(target, {})
                if (asset.get("digest"), asset.get("size")) != (digest, archive.stat().st_size):
                    raise ValueError("Uploaded snapshot does not match local bytes")
            remember_archived(self.folder, archived)
            self.saved_files = files
            print(f"{PID}: saved {count} complete takes in {target}", flush=True)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            if required_sources:
                raise
            self.next_check = time.monotonic() + 120
            print(f"{PID}: snapshot pending after {type(exc).__name__}; retrying during this recording", flush=True)


def save_completed(folder):
    snapshot = PeriodicSnapshot(folder)
    if not snapshot.stage:
        return
    timing = json.loads((PROJECT / "audio/timings.json").read_bytes())["cet4_male"][PID]
    if timing.get("recovered_master"):
        return
    selected = {phrase["sha256"] for sentence in timing["narration_review"].values() for phrase in sentence["phrases"]}
    receipt = folder.parent / "native-archived-source-digests.json"
    archived = set(json.loads(receipt.read_bytes())) if receipt.is_file() else set()
    missing = selected - archived
    if missing:
        snapshot.after_sentence(force=True, required_sources=missing)


def download_historical_artifact(base, asset, path):
    endpoint = f"{base}/actions/artifacts/{asset['id']}/zip"
    for attempt, delay in enumerate((0, 2, 8)):
        if delay:
            time.sleep(delay)
        # A new redirect avoids reusing an expired signed storage URL.
        url = endpoint if not attempt else f"{endpoint}?retry={time.time_ns()}"
        with path.open("wb") as output:
            result = subprocess.run(["gh", "api", url], stdout=output, stderr=subprocess.PIPE)
        if result.returncode == 0:
            with path.open("rb") as source:
                digest = hashlib.file_digest(source, "sha256").hexdigest()
            if path.stat().st_size != asset["size_in_bytes"] or "sha256:" + digest != asset["digest"]:
                raise ValueError(f"Incomplete or altered recording archive {asset['id']}")
            return True
        reason = result.stderr.decode(errors="replace").lower()
        if "http 404" in reason or "http 410" in reason:
            break
        reset_delay = rate_limit_delay(reason, attempt)
        if reset_delay is not None:
            if attempt < 2:
                time.sleep(reset_delay)
            continue
        if not any(error in reason for error in ("http 500", "http 502", "http 503", "http 504",
                                                 "timed out", "timeout", "unexpected eof", "connection reset",
                                                 "tls handshake", "blob.core.windows.net")):
            raise RuntimeError(f"Cannot retrieve job artifact {asset['id']} (gh exit {result.returncode})")
    print(f"{PID}: historical artifact {asset['id']} unavailable; using the other saved recordings", flush=True)
    return False


def recover():
    config = json.loads(Path(".github/ielts-aiden-batch.json").read_text())
    runs = recovery_runs(config)
    work = Path(os.environ["IELTS_WORK"])
    stage = os.environ.get("STAGING", "")
    archived = set()
    if stage == "ielts-academic-aiden-cache-13-6":
        # A later rejected take can supersede an intact earlier recording in a
        # runner snapshot. Restore independently checked originals first. Their
        # filenames still bind them to the text, reading profile and phrase.
        reviewed = Path(__file__).resolve().parents[1] / "审校/Aiden/13-6/复验原声" / (PID + ".zip")
        if reviewed.is_file():
            count = restore_archive(reviewed, work / "aiden-takes", archived_sources=archived)
            print(f"{PID}: restored {count} independently reviewed original recordings", flush=True)
    if stage in ("ielts-academic-aiden-cache-13-6", "ielts-academic-aiden-cache-5-1"):
        restore_snapshot(stage, work / "aiden-takes", archived)
        # These bytes were verified in Git or Release. A job artifact alone expires.
        remember_archived(work / "aiden-takes", archived)
    if not runs:
        return
    repository = os.environ["GITHUB_REPOSITORY"]
    base = "repos/" + repository
    for run_id in runs:
        if type(run_id) is not int or run_id < 1:
            raise ValueError("Invalid source run")
        try:
            info, artifacts = recording_source(repository, run_id)
            if artifacts is None:
                artifacts = list_recordings(repository, info)
        except subprocess.CalledProcessError as error:
            if not transient_read_error(error):
                raise
            print(f"{PID}: old run {run_id} unavailable after retries; retaining verified takes", flush=True)
            continue
        for asset in artifacts:
            match = recording_match(info["path"], asset["name"])
            if (not match or match[1] != PID
                    or datetime.fromisoformat(asset["expires_at"]) <= datetime.now(timezone.utc)):
                continue
            with tempfile.TemporaryDirectory(dir=work) as temp:
                path = Path(temp) / "recordings.zip"
                if not download_historical_artifact(base, asset, path):
                    continue
                folder = work / "aiden-takes"
                if info["path"] == DIAGNOSIS:
                    count = restore_measured_phrase(path, folder, int(match[2]), int(match[3]), asset["id"])
                else:
                    count = restore_archive(path, folder)
            print(f"{PID} recovered {count} complete recordings from job artifact {asset['id']}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save-completed", action="store_true", help="Archive new sources selected by the finished master")
    folder = Path(os.environ["IELTS_WORK"]) / "aiden-takes"
    if parser.parse_args().save_completed:
        save_completed(folder)
    else:
        recover()
