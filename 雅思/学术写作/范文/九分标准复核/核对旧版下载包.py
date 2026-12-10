"""Reconstruct the identity of the manuscripts and charts in the two published ZIPs."""

import argparse
import hashlib
import io
import json
import re
import unicodedata
from pathlib import Path
from zipfile import ZipFile

import fitz
from docx import Document
from docx.oxml.ns import qn

HERE = Path(__file__).resolve().parent
FORMER = HERE.parent / "双语修订"
RELEASES = {
    "video_collection": "https://github.com/AlienCodes/university-entrance-examination/releases/tag/ielts-writing-complete-21-10-v1",
    "bilingual_edition": "https://github.com/AlienCodes/university-entrance-examination/releases/tag/ielts-academic-writing-21-10-bilingual",
}


def pdf_text_key(value):
    return "".join(c for c in unicodedata.normalize("NFKD", value).casefold() if c.isalnum())


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_word(blob):
    book = Document(io.BytesIO(blob))
    records = {}
    current = None
    section = ""
    for p in book.paragraphs:
        value = p.text.strip()
        match = re.match(r"^B(\d+) / Test (\d+) / Task ([12])\s", value)
        if p.style.name == "Heading 1" and match:
            current = {"paragraphs": [], "charts": []}
            records["-".join(match.groups())] = current
            section = ""
        elif current is not None:
            if p.style.name.startswith("Heading"):
                section = value
            elif section == "英文范文" and value and not value.startswith("正文 "):
                current["paragraphs"].append(value)
            for blip in p._p.xpath(".//a:blip"):
                picture = book.part.related_parts[blip.get(qn("r:embed"))].blob
                current["charts"].append(hashlib.sha256(picture).hexdigest())
    return records


def verify(package, books):
    source = {r["id"]: r for p in (FORMER / "审校数据").glob("*.json") for r in json.loads(p.read_text())}
    articles, originals = {}, {}
    with ZipFile(package) as large, ZipFile(books) as small:
        for name in small.namelist():
            data = small.read(name)
            if data != large.read("资料/整册原件/" + name):
                raise ValueError(f"Whole-book files differ between releases: {name}")
            originals[name] = hashlib.sha256(data).hexdigest()
            if name.endswith(".docx"):
                articles.update(read_word(data))

        if len(articles) != 96 or set(articles) != set(source):
            raise ValueError("Incomplete published series")
        with fitz.open(stream=small.read("IELTS-Writing-Assessment.pdf"), filetype="pdf") as grades:
            ratings = "\n".join(p.get_text() for p in grades)
        labelled = len(re.findall(r"教学评分\s*9\s*/\s*9", ratings))
        if labelled != len(articles):
            raise ValueError("Unexpected baseline grading booklet")

        result = {}
        for task, text in articles.items():
            r = source[task]
            location = f"资料/{task} {r['title']}/双语范文.pdf"
            pdf = large.read(location)
            with fitz.open(stream=pdf, filetype="pdf") as doc:
                body = pdf_text_key(
                    " ".join(
                        page.get_text(clip=fitz.Rect(0, 0, page.rect.width, page.rect.height - 45))
                        for page in doc
                    )
                )
            paragraphs = text["paragraphs"]
            digest = hashlib.sha256("\n\n".join(paragraphs).encode()).hexdigest()
            bands = [c["band"] for c in r["final"]["criteria"]]
            if (
                not paragraphs
                or digest != r["final"]["sha256"]
                or any(pdf_text_key(p) not in body for p in paragraphs)
            ):
                raise ValueError(f"Published Word/PDF mismatch: {task}")
            if r["task"] == 1:
                if text["charts"] != [checksum(FORMER / r["chart"])]:
                    raise ValueError(f"Published diagram mismatch: {task}")
            elif text["charts"]:
                raise ValueError(f"Unexpected diagram: {task}")
            if len(bands) != 4:
                raise ValueError(f"Incomplete teaching grades: {task}")
            result[task] = {
                "published_word_english_sha256": digest,
                "individual_pdf_path": location,
                "individual_pdf_sha256": hashlib.sha256(pdf).hexdigest(),
                "all_english_paragraphs_found_in_pdf": True,
                "chart_sha256": text["charts"],
                "previous_teaching_bands": bands,
            }
    return {
        "source_releases": RELEASES,
        "zip_sha256": {"video_collection": checksum(package), "bilingual_edition": checksum(books)},
        "identical_whole_book_files": originals,
        "old_pdf_totals_labelled_teaching_9_of_9": labelled,
        "articles": result,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video_collection", type=Path)
    parser.add_argument("bilingual_edition", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    audit = verify(args.video_collection, args.bilingual_edition)
    args.output.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n")
    print(f"Verified {len(audit['articles'])} individual PDFs against the published Word and source.")
