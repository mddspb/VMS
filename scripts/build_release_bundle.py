import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import zipfile

REQUIRED_DOCS = [
    "docs/ADDRESS_GRAMMAR_ANALYSIS.md",
    "docs/address_syntax_graph.json",
    "docs/BOOK_CIPHER_INVARIANTS.md",
    "docs/CODEC_GENERATION_BENCHMARK.md",
    "docs/GRAMMAR_FRAME_R1_R5_R8.md",
    "docs/last_experiment.txt",
    "docs/NOMENCLATOR_LEXICON.md",
    "docs/SECTOR_R2_VESSELS_SUBSTRATES.md",
    "docs/SECTOR_R3_VERBS.md",
    "docs/SECTOR_R4_MEASURES.md",
    "docs/SECTOR_R6_ZODIAC_PATHOLOGIES.md",
    "docs/STATISTICAL_VALIDATION.md",
    "docs/STOPPER_PERIOD_ANALYSIS.md",
    "docs/voynich_botany_index.json",
    "docs/voynich_decoded_corpus.jsonl",
    "docs/voynich_decoded_corpus.txt",
    "docs/voynich_latin_chrestomathy.md",
    "docs/voynich_latin_reconstructed.txt",
    "docs/voynich_nomenclator_lexicon.json",
]


REQUIRED_DIRS = [
    "analysis",
    "docs",
]

EXCLUDED_DIRS = {
    ".git",
    ".github",
    "tests",
    "test",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".venv",
    "venv",
    "dist",
    "build",
    ".idea",
    ".vscode",
}

EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".pyd", ".DS_Store"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_required_artifacts(root: Path, discovered_py: list[str]) -> None:
    missing = []
    empty = []

    for req_dir in REQUIRED_DIRS:
        d = root / req_dir
        if not d.is_dir():
            missing.append(f"{req_dir}/ (directory)")

    for rel in REQUIRED_DOCS:
        p = root / rel
        if not p.exists():
            missing.append(rel)
        elif p.stat().st_size == 0:
            empty.append(rel)

    if len(discovered_py) == 0:
        print("ERROR: No Python decoding/analysis scripts found in repository.", file=sys.stderr)
        sys.exit(1)

    if missing or empty:
        if missing:
            print("ERROR: Missing required release artifacts:", file=sys.stderr)
            for m in missing:
                print(f"  - {m}", file=sys.stderr)
        if empty:
            print("ERROR: Empty release artifacts:", file=sys.stderr)
            for e in empty:
                print(f"  - {e}", file=sys.stderr)
        sys.exit(1)

    print(f"Verified all {len(REQUIRED_DOCS)} artifacts in docs/, analysis/ directory, and {len(discovered_py)} Python scripts.")


def should_include(rel_path: Path) -> bool:
    for part in rel_path.parts:
        if part in EXCLUDED_DIRS:
            return False
    if rel_path.suffix in EXCLUDED_SUFFIXES:
        return False
    return True


def classify_file(rel_posix: str) -> str:
    if rel_posix.startswith("analysis/"):
        return "analysis_scripts"
    if rel_posix.endswith(".py"):
        return "decoders_and_pipeline"
    if rel_posix.startswith("docs/"):
        return "generated_docs"
    return "project_and_data"


def build_bundle(root: Path, version: str) -> None:
    all_files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted([d for d in dirnames if d not in EXCLUDED_DIRS])
        for fname in sorted(filenames):
            full_path = Path(dirpath) / fname
            rel_path = full_path.relative_to(root)
            if should_include(rel_path):
                all_files.append(rel_path)

    discovered_py = [p.as_posix() for p in all_files if p.suffix == ".py"]
    analysis_files = [p.as_posix() for p in all_files if p.as_posix().startswith("analysis/")]
    verify_required_artifacts(root, discovered_py)

    dist_dir = root / "dist"
    dist_dir.mkdir(parents=True, exist_ok=True)

    bundle_name = f"voynich-volvelle-nomenclator-{version}.zip"
    bundle_path = dist_dir / bundle_name
    checksum_path = dist_dir / "SHA256SUMS.txt"
    manifest_path = dist_dir / "RELEASE_MANIFEST.json"

    manifest_entries = {
        "version": version,
        "summary": {
            "total_files": len(all_files),
            "decoders_and_pipeline_count": sum(1 for p in all_files if p.suffix == ".py" and not p.as_posix().startswith("analysis/")),
            "analysis_files_count": len(analysis_files),
            "docs_count": sum(1 for p in all_files if p.as_posix().startswith("docs/")),
        },
        "decoders_and_analysis_scripts": discovered_py,
        "files": [],
    }

    with zipfile.ZipFile(bundle_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for rel_path in all_files:
            full_path = root / rel_path
            rel_posix = rel_path.as_posix()
            arcname = f"voynich-volvelle-nomenclator-{version}/{rel_posix}"
            zf.write(full_path, arcname)

            manifest_entries["files"].append({
                "path": rel_posix,
                "category": classify_file(rel_posix),
                "size_bytes": full_path.stat().st_size,
                "sha256": sha256_file(full_path),
            })

        manifest_json = json.dumps(manifest_entries, indent=2, ensure_ascii=False)
        manifest_path.write_text(manifest_json, encoding="utf-8")
        zf.writestr(f"voynich-volvelle-nomenclator-{version}/RELEASE_MANIFEST.json", manifest_json)

    digest = sha256_file(bundle_path)
    checksum_path.write_text(f"{digest}  {bundle_name}\n", encoding="utf-8")

    size_mb = bundle_path.stat().st_size / (1024 * 1024)
    print(f"Created {bundle_path} ({len(all_files)} files, {size_mb:.2f} MB)")
    print(f"Included {len(discovered_py)} decoder/analysis scripts (analysis/ + pipeline) and docs/ (tests/ excluded)")
    print(f"Manifest written to {manifest_path}")
    print(f"SHA256: {digest}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build verified release bundle with decoders, analysis/, and docs/.")
    parser.add_argument("--version", default="v1.0.0", help="Release tag version (e.g., v1.0.0)")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    build_bundle(repo_root, args.version)


if __name__ == "__main__":
    main()
