"""Check that every numbered section and acceptance case points at its source line."""
import re
from pathlib import Path

root = Path(__file__).resolve().parents[1]
source = (root / "OPERILEDGER_MASTER_PROMPT.md").read_text(encoding="utf-8").splitlines()
matrix = (root / "docs" / "REQUIREMENTS_MATRIX.md").read_text(encoding="utf-8")
sections = cases = 0
for line_number, line in enumerate(source, 1):
    section = re.match(r"## (\d+)\. ", line)
    case = re.match(r"Test ([A-Z]) — (.+?):", line)
    if section:
        sections += 1
        label = "S" + section[1].zfill(2)
    elif case:
        cases += 1
        label = case[1] + " · " + case[2]
    else:
        continue
    if f"[{label}](../OPERILEDGER_MASTER_PROMPT.md#L{line_number})" not in matrix:
        raise SystemExit(f"Trace missing for {label}, specification line {line_number}")
if (sections, cases) != (47, 26):
    raise SystemExit(f"Source baseline changed: {sections} sections, {cases} cases")
print(f"Verified {sections} source sections and {cases} financial acceptance links.")
