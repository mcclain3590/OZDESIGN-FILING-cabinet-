#!/usr/bin/env python3
"""OZ Filing Assistant - Phase 1.

Scans the INBOX folder, validates strict filename conventions, and moves files
into the configured destination folders. Invalid files are moved to SCAN_ERROR.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional


BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"
LOG_PATH = BASE_DIR / "logs" / "filing_log.txt"


@dataclass(frozen=True)
class FilingResult:
    original_filename: str
    detected_type: str
    destination_folder: str
    final_filename: str
    status: str
    error_reason: str = ""


def load_config() -> dict:
    with CONFIG_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def resolve_workspace(config: dict) -> Path:
    workspace_root = config.get("workspace_root", ".")
    workspace_path = Path(workspace_root)
    if not workspace_path.is_absolute():
        workspace_path = (BASE_DIR / workspace_path).resolve()
    return workspace_path


def destination_rules(config: dict) -> dict:
    rules = config.get("destinations")
    if rules:
        return rules

    folder_map = config["folders"]
    return {
        prefix: {
            "root": folder,
            "date_parts": ["year", "month"],
        }
        for prefix, folder in folder_map.items()
    }


def ensure_directory(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def timestamp() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def format_month_folder(dt: datetime) -> str:
    return dt.strftime("%m. %B").upper()


def format_day_folder(dt: datetime) -> str:
    return f"{dt.day}. {dt.strftime('%B').upper()}"


def build_date_path(base_folder: Path, dt: datetime, date_parts: list[str]) -> Path:
    path = base_folder
    for part in date_parts:
        if part == "year":
            path /= str(dt.year)
        elif part == "month":
            path /= format_month_folder(dt)
        elif part == "day":
            path /= format_day_folder(dt)
    return path


def write_log(result: FilingResult, log_path: Path) -> None:
    ensure_directory(log_path.parent)
    line = (
        f"{timestamp()} "
        f"Original: {result.original_filename} "
        f"Type: {result.detected_type} "
        f"Destination: {result.destination_folder} "
        f"Final: {result.final_filename} "
        f"Status: {result.status}"
    )
    if result.error_reason:
        line += f" Error: {result.error_reason}"
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def parse_filename(filename: str) -> tuple[Optional[str], Optional[str], Optional[str]]:
    if not filename.lower().endswith(".pdf"):
        return None, None, "Not a PDF"

    stem = filename[:-4]
    parts = stem.split(".")
    prefix = parts[0] if parts else ""

    if prefix not in {"CP", "DR", "ST", "SR"}:
        return None, None, "Invalid Prefix"

    if prefix in {"CP", "DR", "ST"}:
        if len(parts) != 2 or not parts[1]:
            return None, None, "Invalid Filename Format"
        return prefix, parts[1], None

    if len(parts) != 3 or not parts[1] or not parts[2]:
        return None, None, "Invalid Store Run Format"

    return prefix, parts[2], None


def detect_type(prefix: str) -> str:
    return {
        "CP": "Customer Pickup",
        "DR": "Delivery Return",
        "ST": "Stock Transfer",
        "SR": "Store Run",
    }[prefix]


def safe_move(source: Path, destination: Path) -> bool:
    if destination.exists():
        return False
    ensure_directory(destination.parent)
    shutil.move(str(source), str(destination))
    return True


def file_saved_datetime(file_path: Path) -> datetime:
    return datetime.fromtimestamp(file_path.stat().st_mtime)


def handle_file(
    file_path: Path,
    config: dict,
    workspace: Path,
    log_path: Path,
    rules: dict,
) -> tuple[bool, FilingResult]:
    original_filename = file_path.name
    prefix, final_stem, error = parse_filename(original_filename)

    error_folder = workspace / config["error_folder"]
    saved_dt = file_saved_datetime(file_path)

    if error:
        destination_path = error_folder / original_filename
        safe_move(file_path, destination_path)
        result = FilingResult(
            original_filename=original_filename,
            detected_type="ERROR",
            destination_folder=config["error_folder"],
            final_filename=original_filename,
            status="ERROR",
            error_reason=error,
        )
        write_log(result, log_path)
        return False, result

    detected_type = detect_type(prefix)
    if prefix not in rules:
        destination_path = error_folder / original_filename
        safe_move(file_path, destination_path)
        result = FilingResult(
            original_filename=original_filename,
            detected_type=detected_type,
            destination_folder=config["error_folder"],
            final_filename=original_filename,
            status="ERROR",
            error_reason="Unsupported Prefix",
        )
        write_log(result, log_path)
        return False, result

    rule = rules[prefix]
    destination_folder = rule["root"]
    destination_path = build_date_path(
        workspace / destination_folder,
        saved_dt,
        rule.get("date_parts", []),
    )
    destination_path = destination_path / f"{final_stem}.pdf"

    if not safe_move(file_path, destination_path):
        duplicate_destination = error_folder / original_filename
        safe_move(file_path, duplicate_destination)
        result = FilingResult(
            original_filename=original_filename,
            detected_type=detected_type,
            destination_folder=config["error_folder"],
            final_filename=original_filename,
            status="ERROR",
            error_reason="Duplicate Destination",
        )
        write_log(result, log_path)
        return False, result

    result = FilingResult(
        original_filename=original_filename,
        detected_type=detected_type,
        destination_folder=destination_folder,
        final_filename=f"{final_stem}.pdf",
        status="SUCCESS",
    )
    write_log(result, log_path)
    return True, result


def main() -> int:
    config = load_config()
    workspace = resolve_workspace(config)
    rules = destination_rules(config)
    inbox = workspace / config["inbox_folder"]
    error_folder = workspace / config["error_folder"]
    log_path = workspace / "logs" / "filing_log.txt"

    ensure_directory(inbox)
    ensure_directory(error_folder)
    ensure_directory(log_path.parent)
    for rule in rules.values():
        ensure_directory(workspace / rule["root"])

    files = sorted([p for p in inbox.iterdir() if p.is_file()])

    print("OZ Filing Assistant - Phase 1")
    print(f"Found {len(files)} files.")

    moved = 0
    errors = 0
    for file_path in files:
        success, result = handle_file(file_path, config, workspace, log_path, rules)
        if success:
            moved += 1
            print(f"MOVED: {result.original_filename} → {result.destination_folder}/{result.final_filename}")
        else:
            errors += 1
            print(f"ERROR: {result.original_filename} → {result.destination_folder}/{result.final_filename} ({result.error_reason})")

    print("Complete")
    print(f"Moved: {moved} Errors: {errors}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
