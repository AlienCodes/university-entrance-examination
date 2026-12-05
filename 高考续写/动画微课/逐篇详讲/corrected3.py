"""Release only the corrected x04, x13 and x14 movies once their individual checks finish."""

import argparse
import os
from pathlib import Path
import re
import time

import deliver
from preview25 import publish, trusted_tag

TAG = "gaokao-continuation-3-corrected-2026"
ASSET = "gaokao-continuation-3-corrected-videos.zip"
IDS = ("x04", "x13", "x14")
RUN = 47575076300
COMMIT = "d54ebb3d233712d5de083082b95d545f348dcd69"


class PendingVideos(Exception):
    pass


def corrected_sources(repo):
    run = deliver.api(repo, f"actions/runs/{RUN}")
    if (
        run["id"] != RUN
        or run["head_sha"] != COMMIT
        or run["head_branch"] != deliver.PRODUCTION_BRANCH
        or run["path"] != ".github/workflows/gaokao-continuation-manuscripts.yml"
    ):
        raise ValueError("三部修订片的生产运行或来源提交不符")
    plan = {}
    page = 1
    while True:
        data = deliver.api(repo, f"actions/runs/{RUN}/artifacts?per_page=100&page={page}")
        for a in data["artifacts"]:
            pid = a["name"].removeprefix("checked-video-")
            if pid not in IDS or a["name"] != "checked-video-" + pid:
                continue
            if (
                pid in plan
                or a["expired"]
                or a["size_in_bytes"] <= 0
                or a["id"] <= 0
                or a["workflow_run"]["id"] != RUN
                or a["workflow_run"]["head_sha"] != COMMIT
                or not re.fullmatch(r"sha256:[0-9a-f]{64}", a["digest"] or "")
            ):
                raise ValueError(f"{pid} 的修订工件缺少唯一有效的来源或 SHA-256")
            plan[pid] = dict(
                artifact_id=a["id"], bytes=a["size_in_bytes"], sha256=a["digest"][7:], run=RUN, commit=COMMIT
            )
        if page * 100 >= data["total_count"]:
            break
        page += 1
    if set(plan) != set(IDS):
        raise PendingVideos("三篇增补仍缺少通过单片验收的成片：" + ", ".join(sorted(set(IDS) - set(plan))))
    return {pid: plan[pid] for pid in IDS}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--wait-minutes", type=int, default=0)
    args = parser.parse_args()
    output = args.output
    repo = os.environ["GITHUB_REPOSITORY"]
    trusted_tag(repo, TAG)
    deadline = time.monotonic() + args.wait_minutes * 60
    while True:
        try:
            plan = corrected_sources(repo)
            break
        except PendingVideos as pending:
            if time.monotonic() >= deadline:
                raise
            print(pending, flush=True)
            time.sleep(60)
    publish(
        repo,
        TAG,
        output,
        ASSET,
        IDS,
        plan,
        "高考读后续写 · 三篇修订视频（04、13、14）",
        "此 ZIP 包含第04、13和14篇通过单片验收的修订视频。已有25篇阶段合集的用户可以单独下载这三篇。",
    )


if __name__ == "__main__":
    main()
