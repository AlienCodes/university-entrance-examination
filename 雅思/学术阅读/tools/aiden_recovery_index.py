"""Share the authorized recording archive listings across a production matrix."""
import json
import os
from functools import lru_cache
from pathlib import Path
import re
import subprocess
import sys

from release_assets import read_github, transient_read_error


ROOT = Path(__file__).resolve().parents[3]
SAVED = ROOT / ".github/ielts-aiden-recovery-index.json"
BRANCH = "codex/ielts-academic-reading"
WORKFLOW = ".github/workflows/ielts-aiden-production.yml"
AUXILIARY = ".github/workflows/ielts-aiden-available-illustrations.yml"
REFILL = ".github/workflows/ielts-aiden-corrected-reads.yml"
DIAGNOSIS = ".github/workflows/ielts-aiden-diagnosis.yml"
LESSON_ID = r"(C[1-9][0-9]*T[1-4]P[1-3])"
RECORDING = re.compile(rf"aiden-{LESSON_ID}-checks-[1-9][0-9]*")
MEASURED_PHRASE = re.compile(rf"aiden-measured-phrase-{LESSON_ID}-([1-9][0-9]*)-([1-9][0-9]*)")


def recording_match(workflow, name):
    if workflow == DIAGNOSIS:
        return MEASURED_PHRASE.fullmatch(name)
    if workflow in (WORKFLOW, AUXILIARY, REFILL):
        return RECORDING.fullmatch(name)
    return None


def read_index(path, repository):
    data = json.loads(path.read_bytes())
    if data.get("version") != 1 or data.get("repository") != repository:
        raise ValueError("Recording index belongs to a different repository or format")
    return data["runs"]


@lru_cache(maxsize=1)
def additional_runs():
    # Register a supplementary renderer explicitly. Its job artifacts use the
    # same signed Aiden recording format as the primary production workflow.
    path = ROOT / ".github/ielts-aiden-recording-sources.json"
    numbers = json.loads(path.read_bytes()) if path.is_file() else []
    if not isinstance(numbers, list) or any(type(n) is not int or n <= 0 for n in numbers):
        raise ValueError("Invalid supplementary recording sources")
    spec_file = ROOT / ".github/ielts-aiden-corrected-reads.json"
    if spec_file.is_file():
        spec = json.loads(spec_file.read_bytes())
        recordings = spec.get("recording_runs", [])
        if not isinstance(recordings, list) or any(type(n) is not int or n <= 0 for n in recordings):
            raise ValueError("Invalid corrected-read recording sources")
        if spec.get("recover_failed_reads") is True:
            numbers.extend(recordings)
    return tuple(dict.fromkeys(numbers))


def recovery_runs(config):
    extra = additional_runs() if config.get("batch") == "13-6" else ()
    # Workers can check out a newer branch that already lists their own run
    # as a source for the queued batch. That run has no finished input for itself.
    current = os.getenv("GITHUB_RUN_ID")
    return [number for number in dict.fromkeys((*extra, *config.get("recover_runs", [])))
            if str(number) != current]


def check_run(info, number):
    expected_paths = (WORKFLOW,)
    if info["path"] in (AUXILIARY, REFILL, DIAGNOSIS):
        config = json.loads((ROOT / ".github/ielts-aiden-batch.json").read_bytes())
        if config.get("batch") == "13-6" and (number in additional_runs() or number in config.get("recover_runs", ())):
            expected_paths = (AUXILIARY, REFILL, DIAGNOSIS)
    if (info["id"] != number or info["head_branch"] != BRANCH or info["path"] not in expected_paths
            or not re.fullmatch(r"[0-9a-f]{40}", info["head_sha"])):
        raise ValueError(f"Run {number} is not an authorized recording source")
    return info


def run_info(repository, number):
    if type(number) is not int or number < 1:
        raise ValueError("Invalid recording source run")
    endpoint = f"repos/{repository}/actions/runs/{number}"
    fields = "{id,head_branch,path,head_sha,run_attempt,status,updated_at}"
    return check_run(json.loads(read_github(["gh", "api", endpoint, "--jq", fields])), number)


def list_recordings(repository, info):
    endpoint = f"repos/{repository}/actions/runs/{info['id']}/artifacts?per_page=100"
    fields = ".artifacts[] | select(.expired == false) | {id,name,digest,size_in_bytes,expires_at,workflow_run} | @json"
    results = []
    for line in read_github(["gh", "api", endpoint, "--paginate", "--jq", fields]).splitlines():
        asset = json.loads(line)
        if not recording_match(info["path"], asset["name"]):
            continue
        source = asset.pop("workflow_run")
        if source["id"] != info["id"] or source["head_sha"] != info["head_sha"]:
            raise ValueError(f"Recording {asset['id']} belongs to a different run")
        results.append(asset)
    return sorted(results, key=lambda asset: asset["id"], reverse=True)


@lru_cache(maxsize=1)
def indexes(repository):
    shared_path = os.environ.get("IELTS_AIDEN_RECOVERY_INDEX")
    shared = read_index(Path(shared_path), repository) if shared_path else {}
    saved = read_index(SAVED, repository) if SAVED.is_file() else {}
    return shared, saved


@lru_cache(maxsize=32)
def recording_source(repository, number):
    shared, saved = indexes(repository)
    if str(number) in shared:
        entry = shared[str(number)]
        return check_run(entry["run"], number), entry["artifacts"]
    # Older workflow definitions and standalone jobs can reuse the saved listing
    # after checking that GitHub still reports the same completed attempt.
    info = run_info(repository, number)
    entry = saved.get(str(number))
    if entry and info["status"] == "completed" and info == entry["run"]:
        return info, entry["artifacts"]
    return info, None


def build(destination, settled_only=False):
    repository = os.environ["GITHUB_REPOSITORY"]
    config = json.loads((ROOT / ".github/ielts-aiden-batch.json").read_bytes())
    stored = read_index(SAVED, repository) if SAVED.is_file() else {}
    records = {}
    for number in recovery_runs(config):
        try:
            info = run_info(repository, number)
            if settled_only and info["status"] != "completed":
                continue
            old = stored.get(str(number))
            if old and info["status"] == "completed" and old["run"] == info:
                assets = old["artifacts"]
            else:
                assets = list_recordings(repository, info)
        except subprocess.CalledProcessError as exc:
            if not transient_read_error(exc):
                raise
            # An unavailable historical run must not block the other lessons.
            # An omitted run can still be fetched by its consumer.
            print(f"Run {number} temporarily unavailable for the shared index", file=sys.stderr)
            continue
        records[str(number)] = {"run": info, "artifacts": assets}
    destination.write_text(json.dumps({"version": 1, "repository": repository, "runs": records},
                                     ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"Indexed {len(records)} runs and {sum(len(r['artifacts']) for r in records.values())} recording archives")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    parser.add_argument("--completed-only", action="store_true")
    args = parser.parse_args()
    build(args.destination, args.completed_only)
