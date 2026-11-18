#!/usr/bin/env python3
"""
PlayOrderBot Mirror Synchronization & Verification Tool.

Maintains 100% byte-for-byte SHA-256 mirror parity between:
  - `app/` and `functions/app/`
  - `config.py` and `functions/config.py`

Usage:
    python scripts/sync_functions_mirror.py --check     # Verifies mirror parity (default)
    python scripts/sync_functions_mirror.py --sync      # Synchronizes app/ -> functions/app/
    python scripts/sync_functions_mirror.py --verbose   # Displays all file SHA-256 hashes
"""

import argparse
import hashlib
import os
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Set, Tuple


def compute_sha256(filepath: Path) -> str:
    """Computes SHA-256 hex digest for a file."""
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def scan_directory(base_dir: Path) -> Dict[str, Tuple[Path, str]]:
    """
    Recursively scans a directory for mirrored files, excluding __pycache__ and .pyc.
    Returns mapping: relative_path -> (absolute_path, sha256_hash).
    """
    results: Dict[str, Tuple[Path, str]] = {}
    if not base_dir.is_dir():
        return results

    for root, _, files in os.walk(base_dir):
        if "__pycache__" in root:
            continue
        for file in files:
            if file.endswith(".pyc") or file.endswith(".pyo"):
                continue
            abs_path = Path(root) / file
            rel_path = abs_path.relative_to(base_dir).as_posix()
            results[rel_path] = (abs_path, compute_sha256(abs_path))
    return results


def verify_mirror(
    src_dir: Path,
    dst_dir: Path,
    include_config: bool = True,
    repo_root: Path = Path("."),
) -> Tuple[bool, List[str]]:
    """
    Verifies that dst_dir matches src_dir in file structure and SHA-256 hashes.
    Returns (is_in_parity, list_of_error_messages).
    """
    errors: List[str] = []
    src_files = scan_directory(src_dir)
    dst_files = scan_directory(dst_dir)

    all_keys: Set[str] = sorted(set(src_files.keys()) | set(dst_files.keys()))

    for key in all_keys:
        in_src = key in src_files
        in_dst = key in dst_files

        if in_src and not in_dst:
            errors.append(f"MISSING in {dst_dir}: {key}")
        elif in_dst and not in_src:
            errors.append(f"ORPHAN in {dst_dir}: {key} (not present in {src_dir})")
        else:
            src_hash = src_files[key][1]
            dst_hash = dst_files[key][1]
            if src_hash != dst_hash:
                errors.append(
                    f"HASH MISMATCH on {key}:\n"
                    f"  {src_dir}: {src_hash}\n"
                    f"  {dst_dir}: {dst_hash}"
                )

    if include_config:
        root_cfg = repo_root / "config.py"
        func_cfg = repo_root / "functions/config.py"
        if root_cfg.is_file() and func_cfg.is_file():
            h_root = compute_sha256(root_cfg)
            h_func = compute_sha256(func_cfg)
            if h_root != h_func:
                errors.append(
                    f"HASH MISMATCH on config.py:\n"
                    f"  root config.py:           {h_root}\n"
                    f"  functions/config.py:      {h_func}"
                )
        elif root_cfg.is_file() and not func_cfg.is_file():
            errors.append("MISSING: functions/config.py does not exist")

    return len(errors) == 0, errors


def sync_mirror(
    src_dir: Path,
    dst_dir: Path,
    include_config: bool = True,
    repo_root: Path = Path("."),
) -> Tuple[int, int, List[str]]:
    """
    Synchronizes dst_dir to match src_dir byte-for-byte.
    Returns (copied_count, deleted_count, report_log).
    """
    copied = 0
    deleted = 0
    logs: List[str] = []

    src_files = scan_directory(src_dir)
    dst_files = scan_directory(dst_dir)

    # 1. Remove files in dst that do not exist in src
    for key, (dst_path, _) in dst_files.items():
        if key not in src_files:
            dst_path.unlink()
            deleted += 1
            logs.append(f"DELETED orphan file: {dst_path}")

    # 2. Copy/overwrite files from src to dst where hash differs or missing
    for key, (src_path, src_hash) in src_files.items():
        dst_path = dst_dir / key
        needs_copy = False
        if key not in dst_files:
            needs_copy = True
            action = "COPIED new file"
        elif dst_files[key][1] != src_hash:
            needs_copy = True
            action = "UPDATED mismatched file"

        if needs_copy:
            dst_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_path, dst_path)
            copied += 1
            logs.append(f"{action}: {key} ({src_hash[:12]})")

    # 3. Sync config.py
    if include_config:
        root_cfg = repo_root / "config.py"
        func_cfg = repo_root / "functions/config.py"
        if root_cfg.is_file():
            h_root = compute_sha256(root_cfg)
            h_func = compute_sha256(func_cfg) if func_cfg.is_file() else None
            if h_root != h_func:
                shutil.copy2(root_cfg, func_cfg)
                copied += 1
                logs.append(f"SYNCHRONIZED config.py -> functions/config.py ({h_root[:12]})")

    return copied, deleted, logs


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify or synchronize app/ <==> functions/app/ mirror parity."
    )
    parser.add_argument(
        "--sync",
        action="store_true",
        help="Synchronize app/ -> functions/app/ and config.py -> functions/config.py.",
    )
    parser.add_argument(
        "--check",
        "--verify",
        action="store_true",
        help="Check parity without making changes (default).",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Show detailed file-by-file hash table.",
    )
    parser.add_argument(
        "--repo-root",
        type=str,
        default=".",
        help="Repository root path (defaults to current working directory).",
    )

    args = parser.parse_args()
    repo_root = Path(args.repo_root).resolve()
    src_dir = repo_root / "app"
    dst_dir = repo_root / "functions/app"

    if not src_dir.is_dir() or not dst_dir.is_dir():
        print(f"Error: Mirror directories not found at {repo_root}", file=sys.stderr)
        return 2

    if args.sync:
        print(f"[*] Synchronizing {src_dir} -> {dst_dir} ...")
        copied, deleted, logs = sync_mirror(src_dir, dst_dir, include_config=True, repo_root=repo_root)
        for log in logs:
            print(f"  + {log}")
        print(f"[+] Sync complete: {copied} file(s) updated, {deleted} file(s) deleted.")

    # Always verify after sync or when checking
    print(f"[*] Verifying parity between {src_dir} and {dst_dir} ...")
    is_parity, errors = verify_mirror(src_dir, dst_dir, include_config=True, repo_root=repo_root)

    src_files = scan_directory(src_dir)
    if args.verbose:
        print("\n=== MIRROR PARITY MANIFEST ===")
        for key in sorted(src_files.keys()):
            h = src_files[key][1]
            print(f"  {key:<45} {h[:16]}...")

    if is_parity:
        print(f"[OK] 100% SHA-256 byte-for-byte mirror parity verified ({len(src_files)} files in app/ + config.py).")
        return 0
    else:
        print(f"[FAIL] Mirror parity check failed with {len(errors)} error(s):", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
