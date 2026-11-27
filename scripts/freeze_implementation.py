"""
STEP 15.1 — Implementation Freeze and Backup
Freezes the current Step 14/14C implementation, generates SHA-256 integrity
manifests, records environment snapshots, and creates a verified portable
backup outside the active project directory.
"""
import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
FINAL_VAL_DIR = ROOT_DIR / "final_validation"
BACKUP_DIR = ROOT_DIR.parent / "CASGS_RV_Backups"

EXCLUDED_DIRS = {
    ".venv",
    ".venv_validation",
    ".git",
    "__pycache__",
    "scratch",
    ".pytest_cache",
    ".mypy_cache",
    "CASGS_RV_Backups",
    "final_validation",
    "validation",
}

EXCLUDED_EXTENSIONS = {".pyc", ".pyd", ".pyo", ".zip", ".log"}
EXCLUDED_FILES = {"freeze_implementation.py"}


def compute_sha256(file_path: Path) -> str:
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def collect_project_files(root: Path) -> list[Path]:
    files = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in EXCLUDED_DIRS and not d.startswith(".venv")
        )
        for fname in sorted(filenames):
            fpath = Path(dirpath) / fname
            if fpath.suffix.lower() in EXCLUDED_EXTENSIONS:
                continue
            if fpath.name in EXCLUDED_FILES and fpath.parent == root:
                continue
            files.append(fpath)
    return files


def get_installed_packages() -> str:
    try:
        res = subprocess.run(
            [sys.executable, "-m", "pip", "freeze"],
            capture_output=True,
            text=True,
            check=True,
        )
        return res.stdout.strip()
    except Exception as exc:
        return f"ERROR capturing pip freeze: {exc}"


def main():
    parser = argparse.ArgumentParser(description="Freeze CASGS-RV Step 14 implementation")
    parser.add_argument("--force", action="store_true", help="Force new backup even if one exists")
    args = parser.parse_args()

    FINAL_VAL_DIR.mkdir(parents=True, exist_ok=True)
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)

    manifest_path = FINAL_VAL_DIR / "implementation_manifest.json"
    env_path = FINAL_VAL_DIR / "environment_snapshot.txt"

    existing_backups = sorted(BACKUP_DIR.glob("CASGS_RV_Step14_Frozen_*.zip"))
    if existing_backups and manifest_path.exists() and not args.force:
        print(f"Existing frozen backup found: {existing_backups[-1]}")
        print("Verifying existing backup integrity...")
        with zipfile.ZipFile(existing_backups[-1], "r") as zf:
            bad = zf.testzip()
            if bad is None:
                print("Existing frozen backup verified OK. Reusing baseline.")
                return
            else:
                print(f"Existing backup corrupted at {bad}; creating new backup.")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    iso_now = datetime.now(timezone.utc).isoformat()
    backup_zip_path = BACKUP_DIR / f"CASGS_RV_Step14_Frozen_{timestamp}.zip"

    files = collect_project_files(ROOT_DIR)
    file_records = {}
    total_bytes = 0

    for fpath in files:
        rel = fpath.relative_to(ROOT_DIR).as_posix()
        size = fpath.stat().st_size
        sha = compute_sha256(fpath)
        file_records[rel] = {
            "size_bytes": size,
            "sha256": sha,
        }
        total_bytes += size

    packages_text = get_installed_packages()
    pkg_lines = [line for line in packages_text.splitlines() if line.strip()]

    env_snapshot = (
        f"CASGS-RV Environment Snapshot\n"
        f"Timestamp (UTC): {iso_now}\n"
        f"Python Version: {sys.version}\n"
        f"Executable: {sys.executable}\n"
        f"OS Platform: {platform.platform()}\n"
        f"OS System/Release: {platform.system()} {platform.release()}\n"
        f"Machine: {platform.machine()}\n"
        f"\nInstalled Packages ({len(pkg_lines)}):\n"
        f"{packages_text}\n"
    )
    env_path.write_text(env_snapshot, encoding="utf-8")

    print(f"Creating frozen backup archive: {backup_zip_path}")
    with zipfile.ZipFile(backup_zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for fpath in files:
            rel = fpath.relative_to(ROOT_DIR).as_posix()
            zf.write(fpath, arcname=rel)

    print("Verifying ZIP archive integrity and SHA-256 hashes...")
    with zipfile.ZipFile(backup_zip_path, "r") as zf:
        bad_file = zf.testzip()
        if bad_file is not None:
            raise RuntimeError(f"ZIP integrity test failed on: {bad_file}")

        archived_names = set(zf.namelist())
        expected_names = set(file_records.keys())
        if archived_names != expected_names:
            missing = expected_names - archived_names
            extra = archived_names - expected_names
            raise RuntimeError(f"Archive mismatch! Missing: {missing}, Extra: {extra}")

        for rel, meta in file_records.items():
            data = zf.read(rel)
            archived_sha = hashlib.sha256(data).hexdigest()
            if archived_sha != meta["sha256"]:
                raise RuntimeError(f"Hash mismatch in archive for {rel}")

    zip_sha256 = compute_sha256(backup_zip_path)
    zip_size = backup_zip_path.stat().st_size

    manifest = {
        "freeze_stage": "Step 14C Baseline (Pre-Step 15 Validation)",
        "timestamp_utc": iso_now,
        "python_version": platform.python_version(),
        "os": platform.platform(),
        "total_files": len(file_records),
        "total_uncompressed_bytes": total_bytes,
        "backup_archive": {
            "path": str(backup_zip_path),
            "filename": backup_zip_path.name,
            "size_bytes": zip_size,
            "sha256": zip_sha256,
            "verified": True,
        },
        "files": file_records,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print(f"Freeze complete: {len(file_records)} files ({total_bytes / (1024*1024):.2f} MB uncompressed).")
    print(f"Archive: {backup_zip_path} ({zip_size / (1024*1024):.2f} MB, SHA-256: {zip_sha256[:16]}...)")
    print(f"Manifest: {manifest_path}")
    print(f"Environment snapshot: {env_path}")


if __name__ == "__main__":
    main()
