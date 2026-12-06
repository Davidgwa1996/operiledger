"""Reject unsupported Testing Library role options before Docker builds."""
import re
from pathlib import Path

root = Path(__file__).resolve().parents[1]
pattern = re.compile(r"\b(?:get|query|find)(?:All)?ByRole\s*\([^;\n]*?\bexact\s*:")
failures = []
for path in sorted((root / "frontend" / "tests").rglob("*")):
    if path.suffix not in {".ts", ".tsx"}:
        continue
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if pattern.search(line):
            failures.append(f"{path.relative_to(root)}:{number}: Testing Library ByRole does not support exact")
if failures:
    raise SystemExit("\n".join(failures))
print("Source preflight passed: no unsupported single-line Testing Library role options.")
