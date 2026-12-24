"""Build the deterministic release ZIP and SHA256SUMS.txt (stdlib only)."""
import hashlib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REL = ROOT / "release"
ZIP = REL / "apify-n8n-automation-templates-v1.0.zip"
SKIP_DIRS = {"release", "__pycache__", ".pytest_cache"}
SKIP_FILES = {"build_release.py", ".DS_Store"}


def members():
    out = []
    for p in ROOT.rglob("*"):
        rel = p.relative_to(ROOT)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if p.is_file() and p.name not in SKIP_FILES and p.suffix != ".pyc":
            out.append(rel.as_posix())
    return sorted(out)


def main():
    REL.mkdir(exist_ok=True)
    if ZIP.exists():
        ZIP.unlink()
    with zipfile.ZipFile(ZIP, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for name in members():
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 25, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, (ROOT / name).read_bytes())
    digest = hashlib.sha256(ZIP.read_bytes()).hexdigest()
    (REL / "SHA256SUMS.txt").write_text(f"{digest}  {ZIP.name}\n", encoding="utf-8")
    print(ZIP, ZIP.stat().st_size, len(members()), digest)


if __name__ == "__main__":
    main()
