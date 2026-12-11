#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Normalize machine-specific absolute provenance paths to portable repo-relative POSIX paths.

Usage:
    uv run scripts/normalize_provenance_paths.py \
        --input-dir curation_outputs \
        --repo-root .
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def to_relative_posix(raw_path: str, repo_root: Path) -> str:
    p = Path(raw_path)
    if p.is_absolute():
        try:
            return p.resolve().relative_to(repo_root.resolve()).as_posix()
        except ValueError:
            # Fallback: extract trailing data/downloads/... segment if moved across machines
            parts = p.parts
            for marker in ("data", "pilots", "curation_outputs"):
                if marker in parts:
                    idx = parts.index(marker)
                    return Path(*parts[idx:]).as_posix()
            return raw_path
    return Path(raw_path).as_posix()


def normalize_provenance_obj(prov: Any, repo_root: Path) -> bool:
    changed = False
    if isinstance(prov, list):
        for item in prov:
            if normalize_provenance_obj(item, repo_root):
                changed = True
        return changed
    if not isinstance(prov, dict):
        return False

    fp = prov.get("file_path")
    if isinstance(fp, str) and fp.strip():
        rel = to_relative_posix(fp, repo_root)
        if rel != fp:
            prov["file_path"] = rel
            changed = True

    fields = prov.get("fields")
    if isinstance(fields, dict):
        for entry in fields.values():
            if isinstance(entry, dict) and isinstance(entry.get("file_path"), str):
                rel = to_relative_posix(entry["file_path"], repo_root)
                if rel != entry["file_path"]:
                    entry["file_path"] = rel
                    changed = True

    return changed


def process_json_file(path: Path, repo_root: Path) -> tuple[int, bool]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        records = data
    elif isinstance(data, dict) and isinstance(data.get("answer"), list):
        records = data["answer"]
    else:
        return (0, False)

    changed_any = False
    for rec in records:
        if isinstance(rec, dict) and "provenance" in rec:
            if normalize_provenance_obj(rec["provenance"], repo_root):
                changed_any = True

    if changed_any:
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return (len(records), changed_any)


def main() -> None:
    parser = argparse.ArgumentParser(description="Normalize provenance file_path entries to repo-relative POSIX paths.")
    parser.add_argument("--input-dir", required=True, type=Path, help="Directory of curated JSON files.")
    parser.add_argument("--repo-root", type=Path, default=Path("."), help="Repository root.")
    parser.add_argument("--paper-ids", type=Path, default=None, help="Optional paper_ids.txt to scope files.")
    args = parser.parse_args()

    repo_root = args.repo_root.resolve()
    allowed_ids: set[str] | None = None
    if args.paper_ids is not None:
        allowed_ids = {
            line.strip()
            for line in args.paper_ids.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        }

    files_checked = 0
    files_updated = 0
    for jf in sorted(args.input_dir.glob("*.json")):
        name = jf.name
        if name.endswith(".verification_report.json") or name.endswith(".verification_summary.json"):
            continue
        if allowed_ids is not None and not name.startswith("aidar_bd_") and jf.stem.replace(".raw", "") not in allowed_ids:
            continue
        _, changed = process_json_file(jf, repo_root)
        files_checked += 1
        if changed:
            files_updated += 1

    print(f"Normalized provenance paths across {files_checked} files ({files_updated} updated to repo-relative POSIX paths).")


if __name__ == "__main__":
    main()
