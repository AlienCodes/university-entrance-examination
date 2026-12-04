"""Build the selected bilingual edition from its final, reviewed lesson records."""
import argparse
import json
from pathlib import Path
from runpy import run_path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--edition", choices=["21-14", "13-10"], default="21-14")
    edition = parser.parse_args().edition
    base = Path(__file__).resolve().parent.parent
    reviewed = base / "双语修订"
    first, last = map(int, edition.split("-"))
    records = []
    for book in range(first, last - 1, -1):
        records.extend(json.loads((reviewed / "审校数据" / f"{book}.json").read_text()))
    render = run_path(str(reviewed / "编排讲义.py"))
    render["model_editions"](records, base / edition)


if __name__ == "__main__":
    main()
