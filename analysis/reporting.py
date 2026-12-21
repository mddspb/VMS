import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DOCS_DIR = ROOT / "docs"
README_PATH = ROOT / "README.md"


def write_docs_report(filename: str, report: str) -> None:
    DOCS_DIR.mkdir(exist_ok=True)
    (DOCS_DIR / filename).write_text(report.rstrip() + "\n", encoding="utf-8")


def publish_report(marker: str, report: str, filename: str) -> None:
    start = f"<!-- {marker}:START -->"
    end = f"<!-- {marker}:END -->"
    readme = README_PATH.read_text(encoding="utf-8")
    pattern = re.compile(f"{re.escape(start)}.*?{re.escape(end)}", re.DOTALL)
    if len(pattern.findall(readme)) != 1:
        raise ValueError(f"README.md must contain exactly one {marker} report block")

    replacement = f"{start}\n{report.rstrip()}\n{end}"
    README_PATH.write_text(pattern.sub(lambda _: replacement, readme), encoding="utf-8")

    write_docs_report(filename, report)
