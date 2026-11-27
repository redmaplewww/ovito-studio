"""Zip a staged release folder and write a SHA-256 sidecar.

Used by ``deploy.cmd``. Keeps archive entry names UTF-8 (the stage contains a
Chinese quick-start file) and works without any third-party dependency.

    python packaging/make_release.py --stage build\\release\\Foo --zip dist\\Foo.zip
"""
from __future__ import annotations

import argparse
import hashlib
import os
import zipfile


def sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True, help="folder to archive")
    ap.add_argument("--zip", required=True, dest="zip_path", help="output .zip")
    ap.add_argument("--name", help="top-level folder name inside the archive (default: stage basename)")
    args = ap.parse_args()

    stage = os.path.abspath(args.stage)
    if not os.path.isdir(stage):
        raise SystemExit(f"stage folder not found: {stage}")

    name = args.name or os.path.basename(stage)
    zip_path = os.path.abspath(args.zip_path)
    os.makedirs(os.path.dirname(zip_path), exist_ok=True)
    if os.path.exists(zip_path):
        os.remove(zip_path)

    count = 0
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for dirpath, _, files in os.walk(stage):
            for filename in sorted(files):
                full = os.path.join(dirpath, filename)
                rel = os.path.relpath(full, stage).replace(os.sep, "/")
                zf.write(full, f"{name}/{rel}")
                count += 1

    size = os.path.getsize(zip_path)
    digest = sha256(zip_path)
    with open(zip_path + ".sha256", "w", encoding="ascii", newline="\n") as fh:
        fh.write(f"{digest}  {os.path.basename(zip_path)}\n")

    with zipfile.ZipFile(zip_path) as zf:
        bad = zf.testzip()
    if bad is not None:
        raise SystemExit(f"archive integrity check failed at {bad}")

    print(f"packed {count} file(s) -> {zip_path}")
    print(f"size: {size / 1048576:.1f} MB")
    print(f"sha256: {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
