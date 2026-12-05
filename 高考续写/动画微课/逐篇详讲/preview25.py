"""Publish a single ZIP of the 25 finished movies from the two specified production runs."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
from zipfile import ZipFile, ZipInfo, ZIP_STORED

import deliver

TAG = "gaokao-continuation-25-preview-2026-r3"
ASSET = "gaokao-continuation-25-videos.zip"
SNOW_RUN = 47547208201
CLASS_RUN = 47548650302
SNOW_TAG = "gaokao-snow-night-final-d9316881221a"
SNOW_SHA256 = "85aa1c122a4c9569070d762d5abafb833330815694c0d57d31ffca196885a4e6"
SNOW_BYTES = 67137218
IDS = tuple(f"x{i:02d}" for i in range(1, 29) if i not in (4, 13, 14))
SOURCE = Path(__file__).with_name("阶段25篇来源.json")
LIMIT = 2 * 1024**3


def confirm_sources(repo):
    plan = deliver.read_json(SOURCE)
    if tuple(plan) != IDS or len({v["artifact_id"] for v in plan.values()}) != 25:
        raise ValueError("阶段包应包括指定25个独立成片")
    snow = deliver.get_release(repo, SNOW_TAG)
    if not snow or snow["tag_name"] != SNOW_TAG or snow["draft"] or snow["prerelease"]:
        raise ValueError("雪夜正式版尚未发布")
    (asset,) = [a for a in snow["assets"] if a["name"] == "x01.mp4"]
    deliver.confirm_asset(asset, dict(bytes=SNOW_BYTES, sha256=SNOW_SHA256))
    for run in (SNOW_RUN, CLASS_RUN):
        expected = {pid for pid in IDS if (pid == "x01") == (run == SNOW_RUN)}
        artifacts = {}
        page = 1
        while True:
            section = deliver.api(repo, f"actions/runs/{run}/artifacts?per_page=100&page={page}")
            for row in section["artifacts"]:
                pid = row["name"].removeprefix("checked-video-")
                if (
                    row["name"] == "checked-video-" + pid
                    and pid in expected
                    and row["id"] == plan[pid]["artifact_id"]
                ):
                    if row["expired"] or row["workflow_run"]["id"] != run:
                        raise ValueError(f"{pid} 预审成片归档已失效")
                    artifacts[pid] = dict(
                        artifact_id=row["id"],
                        bytes=row["size_in_bytes"],
                        sha256=row["digest"].removeprefix("sha256:"),
                    )
            if page * 100 >= section["total_count"]:
                break
            page += 1
        if artifacts != {pid: plan[pid] for pid in expected}:
            raise ValueError(f"归档与逐篇固定的生产来源或SHA-256不同：{run}")
    return plan


def download(repo, source, path):
    for attempt in range(3):
        with path.open("wb") as out:
            process = deliver.gh(
                "api",
                f"repos/{repo}/actions/artifacts/{source['artifact_id']}/zip",
                stdout=out,
                stderr=subprocess.PIPE,
                check=False,
            )
        if (
            process.returncode == 0
            and path.stat().st_size == source["bytes"]
            and deliver.sha256(path) == source["sha256"]
        ):
            return
        if attempt < 2:
            time.sleep(2**attempt)
    raise RuntimeError(f"无法完整下载已登记的成片归档 {source['artifact_id']}")


def append_movie(bundle, pid, archive, paper, title, stage):
    with ZipFile(archive) as zipped:
        video = pid + ".mp4"
        manuscript = "manuscript.md" if pid == "x01" else "lesson.json"
        needed = [video, manuscript, "video-checked.json", "pronunciation-checked.json"]
        if any(zipped.namelist().count(n) != 1 for n in needed):
            raise ValueError(f"{pid} 缺少单片验收文件")
        report = json.loads(zipped.read("video-checked.json"))
        confirmed_title = report["title"]
        if (
            report["id"] != pid
            or report["paper"] != paper
            or confirmed_title not in ({title, "雪夜被困"} if pid == "x01" else {title})
            or report["series_edition"] != deliver.EDITION
            or report["held_frames"] != 48
            or report["hold_seconds"] != 2
            or report["frames"] <= 48
            or not 0 <= report["silent_tail_peak"] < 0.001
        ):
            raise ValueError(f"{pid} 原题、版本或单片音画验收不符")
        for name in needed[1:]:
            (stage / name).write_bytes(zipped.read(name))
        if deliver.sha256(stage / manuscript) != report["manuscript_sha256"]:
            raise ValueError(f"{pid} 逐字稿与本次单片验收不符")
        deliver.check_readings(pid, stage, report)
        if report.get("pacing_sha256"):
            for name in ("timeline.json", "pacing-checked.json"):
                if zipped.namelist().count(name) != 1:
                    raise ValueError(f"{pid} 缺少已登记的停顿验收")
                (stage / name).write_bytes(zipped.read(name))
            deliver.check_pacing(pid, stage, report)
        media = zipped.getinfo(video)
        if media.file_size != report["bytes"] or media.file_size <= 0:
            raise ValueError(f"{pid} MP4长度与验收记录不符")
        if pid == "x01" and (report["sha256"] != SNOW_SHA256 or media.file_size != SNOW_BYTES):
            raise ValueError("雪夜首篇不是已公开的正式MP4")
        year = re.match(r"(?:19|20)\d{2}(?:[—–-](?:19|20)\d{2}学)?年", paper)
        if not year:
            raise ValueError(f"{pid} 题库中缺少年份")
        filename = deliver.video_name(pid, year[0], confirmed_title)
        if bundle.fp.tell() + media.file_size + 65536 >= LIMIT:
            raise ValueError("单ZIP超过GitHub单附件上限")
        entry = ZipInfo(filename, date_time=(2026, 1, 1, 0, 0, 0))
        entry.file_size = media.file_size
        entry.external_attr = 0o100644 << 16
        digest = sha256()
        with zipped.open(media) as src, bundle.open(entry, "w") as dst:
            while chunk := src.read(deliver.CHUNK):
                digest.update(chunk)
                dst.write(chunk)
        if digest.hexdigest() != report["sha256"]:
            raise ValueError(f"{pid} 的实际MP4 SHA-256与单片验收值不一致")
        return dict(id=pid, file=filename, bytes=media.file_size, sha256=digest.hexdigest())


def pack(repo, plan, directory, ids=IDS, asset=ASSET):
    if tuple(plan) != tuple(ids):
        raise ValueError("视频来源与指定篇目不一致")
    papers = deliver.papers()
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / asset
    entries = []
    with ZipFile(path, "w", compression=ZIP_STORED, allowZip64=False) as bundle:
        for pid in ids:
            with tempfile.TemporaryDirectory() as tmp:
                stage = Path(tmp)
                archive = stage / "source.zip"
                download(repo, plan[pid], archive)
                row = append_movie(bundle, pid, archive, *papers[pid], stage)
            entries.append(row)
            print(f"{len(entries)}/{len(ids)}　{row['file']}　{row['bytes']:,}字节", flush=True)
    if path.stat().st_size >= LIMIT or len({r["sha256"] for r in entries}) != len(ids):
        raise ValueError("附件大小或逐篇独立性校验失败")
    with ZipFile(path) as saved:
        if saved.namelist() != [r["file"] for r in entries]:
            raise ValueError("合集中视频的中文文件名或顺序不符")
        for row in entries:
            digest = sha256()
            with saved.open(row["file"]) as item:
                while chunk := item.read(deliver.CHUNK):
                    digest.update(chunk)
            if digest.hexdigest() != row["sha256"]:
                raise ValueError("已写入的MP4与验收不符：" + row["file"])
    return entries


def trusted_tag(repo, tag):
    if (
        os.environ.get("GITHUB_REF") != "refs/tags/" + tag
        or deliver.api(repo, "commits/" + tag)["sha"]
        != subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    ):
        raise ValueError("只能从指向当前提交的指定标签发布")


def publish(repo, tag, output, asset, ids, plan, title, description):
    entries = pack(repo, plan, output, ids, asset)
    zip_file = output / asset
    records = {asset: dict(bytes=zip_file.stat().st_size, sha256=deliver.sha256(zip_file))}
    notes = description + "\n\n" + "\n".join("- " + r["file"] for r in entries)
    (output / "verified-sources.json").write_text(
        json.dumps(
            dict(tag=tag, archive=records, tracks=[dict(row, source=plan[row["id"]]) for row in entries]),
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    deliver.publish_assets(repo, tag, title, notes, output, records, len(entries))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    repo = os.environ["GITHUB_REPOSITORY"]
    trusted_tag(repo, TAG)
    plan = confirm_sources(repo)
    publish(
        repo,
        TAG,
        a.output,
        ASSET,
        IDS,
        plan,
        "高考读后续写 · 25篇已验收视频（阶段合集）",
        "一个 ZIP 包含25部已经通过单片验收的视频。第04、13、14篇仍在修订，本包保留其他篇目的原编号。",
    )


if __name__ == "__main__":
    main()
