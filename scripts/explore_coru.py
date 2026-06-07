"""Run once to understand CORU dataset structure. Not part of the pipeline."""
import json
import csv
import io
import zipfile
from huggingface_hub import hf_hub_download


REPO = "abdoelsayed/CORU"
REPO_TYPE = "dataset"


def peek_ie_csv(split: str = "train") -> None:
    print(f"\n=== IE/{split}.csv (first 3 rows) ===")
    path = hf_hub_download(repo_id=REPO, filename=f"IE/{split}.csv", repo_type=REPO_TYPE)
    with open(path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = [row for _, row in zip(range(3), reader)]
    if rows:
        print(f"  Columns: {list(rows[0].keys())}")
        for i, row in enumerate(rows):
            print(f"  Row {i}: {row}")
    print(f"  Total rows (sample): counted above")


def peek_receipt_json(split: str = "train") -> None:
    print(f"\n=== Receipt/{split}.json (first 3 entries) ===")
    path = hf_hub_download(repo_id=REPO, filename=f"Receipt/{split}.json", repo_type=REPO_TYPE)
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, list):
        print(f"  Type: list, total entries: {len(data)}")
        for i, entry in enumerate(data[:3]):
            print(f"  Entry {i}: {entry}")
    elif isinstance(data, dict):
        print(f"  Type: dict, keys: {list(data.keys())[:10]}")
        for k, v in list(data.items())[:3]:
            print(f"  {k!r}: {str(v)[:120]}")


def peek_receipt_zip(split: str = "train") -> None:
    print(f"\n=== Receipt/{split}.zip (first 5 filenames) ===")
    path = hf_hub_download(repo_id=REPO, filename=f"Receipt/{split}.zip", repo_type=REPO_TYPE)
    with zipfile.ZipFile(path) as zf:
        names = zf.namelist()
        print(f"  Total files in zip: {len(names)}")
        print(f"  First 5: {names[:5]}")


def main() -> None:
    peek_ie_csv("train")
    peek_receipt_json("train")
    peek_receipt_zip("train")


if __name__ == "__main__":
    main()
