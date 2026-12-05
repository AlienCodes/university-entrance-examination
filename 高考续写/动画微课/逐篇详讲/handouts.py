"""Build the editable handouts only from the manuscript assets of the published video release."""

import argparse
from collections import Counter
from datetime import datetime
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import tempfile
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

import deliver
from handout_papers import paper_content
from handout_snow import snow_content
from handout_word import lesson_content, write_document


TAG = "gaokao-continuation-28-handouts-2026-v4"
BUNDLE = "gaokao-continuation-28-editable-handouts.zip"
IDS = tuple(f"x{i:02}" for i in range(1, 29))


def file_record(path):
    return dict(bytes=path.stat().st_size, sha256=deliver.sha256(path))


def published_inputs(repo, video_tag, directory):
    if video_tag != deliver.TAG:
        raise ValueError("要求本系列的正式视频标签")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    for tag in (video_tag, TAG):
        if deliver.api(repo, "commits/" + tag)["sha"] != head:
            raise ValueError(f"预置标签与当前定稿提交不符：{tag}")
    release = deliver.get_release(repo, video_tag)
    if (
        not release
        or release["draft"]
        or release["prerelease"]
        or release["tag_name"] != video_tag
        or not release["published_at"]
    ):
        raise ValueError("视频全集尚未正式发布，无法开始制作讲义")
    assets = {a["name"]: a for a in release["assets"]}
    if len(assets) != len(release["assets"]):
        raise ValueError("视频 Release 出现重复附件")
    deliver.gh(
        "release",
        "download",
        video_tag,
        "--repo",
        repo,
        "--dir",
        directory,
        "--pattern",
        "videos.json",
        "--pattern",
        deliver.SOURCES_ZIP,
    )
    videos = directory / "videos.json"
    manifest = deliver.read_json(videos)
    if manifest.get("commit") != head or manifest.get("edition") != deliver.EDITION:
        raise ValueError("视频收据不是指定的正式定稿版本")
    bundles = manifest["volumes"]
    source = manifest["production_sources"]
    names = [f"{deliver.PREFIX}-{i:02}.zip" for i in range(1, len(bundles) + 1)]
    if (
        not names
        or [a["file"] for a in bundles] != names
        or source["file"] != deliver.SOURCES_ZIP
        or set(assets) != set(names) | {"videos.json", deliver.SOURCES_ZIP}
    ):
        raise ValueError("正式视频分卷或源稿包不齐")
    deliver.confirm_asset(assets["videos.json"], file_record(videos))
    counts = Counter(row["volume"] for row in manifest["videos"])
    if set(counts) != set(names) or any(counts[a["file"]] != a["lessons"] for a in bundles):
        raise ValueError("视频分卷数量不符")
    for record in [*bundles, source]:
        deliver.confirm_asset(assets[record["file"]], record)
    if file_record(directory / deliver.SOURCES_ZIP) != {k: source[k] for k in ("sha256", "bytes")}:
        raise ValueError("下载的制作源稿包与正式附件不符")
    return manifest, head, release["published_at"]


def released_manuscripts(manifest, source_path, roster):
    entries = manifest["videos"]
    source = manifest["production_sources"]
    records = source["files"]
    if (
        manifest["count"] != 28
        or tuple(r["id"] for r in entries) != IDS
        or source["manuscripts"] != 28
        or source["quality_reports"] != 84
        or len({r["sha256"] for r in entries}) != 28
    ):
        raise ValueError("正式视频收据缺少可区分的28篇")
    by_name = {r["file"]: r for r in records}
    used = set()
    timelines = 0
    with ZipFile(source_path) as bundle:
        if (
            len(bundle.namelist()) != len(by_name)
            or len(records) != len(by_name)
            or set(bundle.namelist()) != set(by_name)
        ):
            raise ValueError("源稿包目录与正式收据不符")
        for row in entries:
            pid = row["id"]
            paper, title = roster[pid]
            base = Path(row["file"]).stem
            if (
                row["paper"] != paper
                or row["title"] not in ({title, "雪夜被困"} if pid == "x01" else {title})
                or row["file"] != deliver.video_name(pid, paper, row["title"])
                or row["frames"] <= 48
                or row["bytes"] <= 0
            ):
                raise ValueError(f"{pid} 的成片身份与原题不符")
            manuscript = "manuscript.md" if pid == "x01" else "lesson.json"
            required = [manuscript, "video-checked.json", "pronunciation-checked.json"]
            if pid != "x01":
                required.append("pacing-checked.json")
            if pid == "x20":
                required.append("x20-pronunciation.json")
            if base + "/timeline.json" in by_name:
                required.append("timeline.json")
                timelines += 1
            with tempfile.TemporaryDirectory() as tmp:
                stage = Path(tmp)
                for name in required:
                    member = base + "/" + name
                    rec = by_name[member]
                    data = bundle.read(member)
                    if rec["id"] != pid or sha256(data).hexdigest() != rec["sha256"]:
                        raise ValueError(f"{pid} 源稿文件与正式校验不符：{name}")
                    (stage / name).write_bytes(data)
                    used.add(member)
                report = deliver.read_json(stage / "video-checked.json")
                for key in (
                    "id",
                    "paper",
                    "title",
                    "manuscript_sha256",
                    "pronunciation_sha256",
                    "bytes",
                    "sha256",
                    "frames",
                ):
                    if report[key] != row[key]:
                        raise ValueError(f"{pid} 源稿与视频报告不匹配：{key}")
                if (
                    report["series_edition"] != deliver.EDITION
                    or report["held_frames"] != 48
                    or report["hold_seconds"] != 2
                    or not 0 <= report["silent_tail_peak"] < 0.001
                    or deliver.sha256(stage / manuscript) != row["manuscript_sha256"]
                ):
                    raise ValueError(f"{pid} 视频收据或最终录制稿的校验不符")
                if report.get("timeline_sha256") and (
                    not (stage / "timeline.json").is_file()
                    or deliver.sha256(stage / "timeline.json") != report["timeline_sha256"]
                ):
                    raise ValueError(f"{pid} 计时轨与成片不符")
                deliver.check_current_script(pid, stage)
                deliver.check_readings(pid, stage, report)
                if pid != "x01":
                    if any(row[k] != report[k] for k in ("pacing_sha256", "timeline_sha256")):
                        raise ValueError(f"{pid} 的停顿或计时轨摘要与正式成片不符")
                    deliver.check_pacing(pid, stage, report)
                if pid == "x20":
                    deliver.check_peter(
                        stage / "x20-pronunciation.json", row, manifest["video_artifact_ids"][pid]
                    )
                body = (stage / manuscript).read_text(encoding="utf-8")
            yield row, body
    if used != set(by_name) or timelines != source["timelines"]:
        raise ValueError("制作源包夹带未校对的文件或缺少计时轨")


def verify_bundle(output, receipt, videos):
    rows = receipt["handouts"]
    archive = output / BUNDLE
    if (
        file_record(archive) != receipt["bundle"]
        or receipt["count"] != 28
        or tuple(r["id"] for r in rows) != IDS
        or receipt["video_tag"] != deliver.TAG
        or receipt["handout_tag"] != TAG
        or receipt["video_manifest_sha256"] != videos
    ):
        raise ValueError("讲义包的数量、版本或视频绑定不符")
    with ZipFile(archive) as pack:
        if pack.namelist() != [r["file"] for r in rows] or len(set(pack.namelist())) != 28:
            raise ValueError("讲义包内不是28个对应的 Word 文档")
        for r in rows:
            data = pack.read(r["file"])
            if len(data) != r["bytes"] or sha256(data).hexdigest() != r["sha256"]:
                raise ValueError("讲义回读失败：" + r["id"])
            with ZipFile(BytesIO(data)) as doc:
                if (
                    not {"[Content_Types].xml", "word/document.xml", "word/styles.xml"} <= set(doc.namelist())
                    or doc.testzip()
                ):
                    raise ValueError("无效的 Word 文档：" + r["id"])


def pack(output, manifest, source_path, video_manifest_hash, stamp):
    papers = deliver.read_json(deliver.ROOT / "高考续写/续写题汇总.json")["续写题"]
    books = {
        p["id"]: p for p in deliver.read_json(deliver.ROOT / "高考续写/精读/data/vocab.json")["passages"]
    }
    output.mkdir(parents=True, exist_ok=True)
    rows = []
    roster = deliver.papers()
    with ZipFile(output / BUNDLE, "x", compression=ZIP_DEFLATED) as bundled:
        for meta, manuscript in released_manuscripts(manifest, source_path, roster):
            pid = meta["id"]
            q = paper_content(pid, papers[int(pid[1:]) - 1], books[pid])
            content = snow_content(manuscript) if pid == "x01" else lesson_content(json.loads(manuscript))
            data = write_document(pid, meta["title"], meta["paper"], q, content, stamp)
            name = Path(meta["file"]).stem + " · 配套讲义.docx"
            info = ZipInfo(name, date_time=(2000, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            bundled.writestr(info, data)
            rows.append(
                dict(
                    id=pid,
                    paper=meta["paper"],
                    title=meta["title"],
                    file=name,
                    bytes=len(data),
                    sha256=sha256(data).hexdigest(),
                    video_sha256=meta["sha256"],
                    manuscript_sha256=meta["manuscript_sha256"],
                    source_paragraphs=len(q["paragraphs"]),
                    sentence_count=len(content["rows"]),
                )
            )
    receipt = dict(
        handout_tag=TAG,
        video_tag=deliver.TAG,
        commit=manifest["commit"],
        video_manifest_sha256=video_manifest_hash,
        production_sources_sha256=manifest["production_sources"]["sha256"],
        count=len(rows),
        bundle=file_record(output / BUNDLE),
        handouts=rows,
    )
    verify_bundle(output, receipt, video_manifest_hash)
    (output / "handouts.json").write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video-tag", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--publish-existing", action="store_true")
    args = parser.parse_args()
    repo = os.environ["GITHUB_REPOSITORY"]
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        manifest, head, published = published_inputs(repo, args.video_tag, directory)
        sha = deliver.sha256(directory / "videos.json")
        stamp = datetime.fromisoformat(published.replace("Z", "+00:00"))
        if not args.publish_existing:
            pack(args.output, manifest, directory / deliver.SOURCES_ZIP, sha, stamp)
            return
        receipt = deliver.read_json(args.output / "handouts.json")
        verify_bundle(args.output, receipt, sha)
        if (
            receipt["commit"] != head
            or receipt["production_sources_sha256"] != manifest["production_sources"]["sha256"]
        ):
            raise ValueError("待发讲义不符合当前已发布的视频收据")
        for handout, video in zip(receipt["handouts"], manifest["videos"], strict=True):
            if (
                handout["id"] != video["id"]
                or handout["video_sha256"] != video["sha256"]
                or handout["manuscript_sha256"] != video["manuscript_sha256"]
            ):
                raise ValueError("待发布讲义与指定的成片、录制稿不符")
        notes = (
            "下载 ZIP 即可获得全部28篇可编辑的 Word 讲义。每篇含原题英文与中文译文、剧情和写作难点、完整续写、随视频逐句解析及收笔自查。\n\n配套视频见 https://github.com/"
            + repo
            + "/releases/tag/"
            + args.video_tag
            + " 。"
        )
        deliver.publish_assets(
            repo,
            TAG,
            "高考英语读后续写 · 28篇可编辑 Word 讲义",
            notes,
            args.output,
            {BUNDLE: receipt["bundle"], "handouts.json": file_record(args.output / "handouts.json")},
            28,
        )


if __name__ == "__main__":
    main()
