"""Check the accounts folder. Files should be named like 4472_2025.html
Run:  python check_files.py
"""
import re
from collections import defaultdict
from pathlib import Path

YEARS = {"2024", "2025"}
folder = Path(__file__).parent / "accounts"
years, bad_name, no_tags = defaultdict(set), [], []

for f in sorted(folder.iterdir()):
    if f.name.startswith("."):
        continue                                   # hidden Mac files
    m = re.fullmatch(r"(\d{2,4})_(\d{4})\.html", f.name)
    if not m or m.group(2) not in YEARS:
        bad_name.append(f.name)
        continue
    years[m.group(1)].add(m.group(2))
    if b"nonfraction" not in f.read_bytes().lower():
        no_tags.append(f.name)

both = [s for s, y in years.items() if y == YEARS]
print(f"Syndicates: {len(years)}   With both years: {len(both)}")
for s, y in sorted(years.items(), key=lambda x: int(x[0])):
    if y != YEARS:
        print(f"  {s}: missing {', '.join(sorted(YEARS - y))}")
print("Wrong file name:", ", ".join(bad_name) or "none")
print("No tags inside:", ", ".join(no_tags) or "none")
