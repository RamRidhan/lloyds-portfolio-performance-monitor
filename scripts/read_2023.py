"""Read the class of business tables printed (but not tagged) in the 2024 accounts.

Run after read_accounts.py and make_table.py:
    python read_2023.py
Makes:  classes_all.csv   by syndicate, report, year and class. The 2024 report gives 2023 and 2024,
                          the 2025 report gives 2024 and 2025. Compare years within one report only.
        checks_2023.csv   what was found, and anything that did not add up

A table is only accepted if its classes add up to the tagged total premium for that year.
"""
import re
from pathlib import Path

import pandas as pd
from lxml import etree, html

HERE = Path(__file__).parent
MONEY = ["written", "earned", "claims", "expenses", "reinsurance", "result"]
SMALL = 1_000_000
RENAME = {4711: {"MotorOtherClasses": "Energy"}}      # tagged as motor, but the printed accounts say Energy
BLOCKS = {"div", "p", "td", "th", "tr", "table", "li", "br", "h1", "h2", "h3", "h4", "section"}
NUMBER = re.compile(r"\(?-?\d{1,3}(?:,\d{3})+\)?|\(?-?\d{1,3}\)?|-")
RUN = r"[\s*:]*((?:[\d,()\-]+\s*)+)"          # the figures printed straight after a label
CLASSES = {
    "AccidentHealth": r"accident (?:and|&) health",
    "MotorThirdPartyLiability": r"motor[ ,\-(]*third.party liability\)?",
    "MotorOtherClasses": r"motor(?![ ,\-(]*third)(?:[ ,\-(]*other(?: classes)?\)?)?",
    "MarineAviationTransport": r"marine,?(?: energy,?)? aviation,? (?:and|&) transport",
    "FireOtherDamageToProperty": r"fire,? (?:and|&) other damage (?:to|of) property",
    "ThirdPartyLiability": r"(?<!motor )(?<!motor \()(?<!motor - )(?<!motor, )third.party liability",
    "CreditSuretyship": r"credit (?:and|&) surety(?:ship)?",
    "LegalExpenses": r"legal expenses",
    "Assistance": r"assistance",
    "Miscellaneous": r"(?:miscellaneous|pecuniary loss)",
    "Energy": r"energy",
    "Life": r"(?<![a-z\-])life",
    "ReinsuranceAcceptances": r"(?:total )?reinsurance(?: acceptances| accepted| inwards)?",
}


def words(path):
    """The page's text in reading order, one item per printed cell."""
    tree = html.fromstring(path.read_bytes(), parser=html.HTMLParser(huge_tree=True, encoding="utf-8"))
    out, buf = [], []

    def flush():
        s = " ".join("".join(buf).split())
        if s:
            out.append(s)
        buf.clear()

    for event, el in etree.iterwalk(tree, events=("start", "end")):
        if not isinstance(el.tag, str):
            if event == "end" and el.tail:
                buf.append(el.tail)
            continue
        if el.tag in BLOCKS:
            flush()
        if event == "start":
            if el.text and el.tag not in ("script", "style"):
                buf.append(el.text)
        elif el.tail:
            buf.append(el.tail)
    flush()
    return out


def to_number(s):
    if s == "-":
        return 0.0
    v = float(re.sub(r"[(),\-]", "", s))
    return -v if s.startswith(("(", "-")) else v


def tidy(nums):
    """Drop an extra seventh column and fix signs, so the parts add up to the result. None if they cannot."""
    choices = [nums] if len(nums) == 6 else [[nums[0]] + nums[2:], nums[:6]]
    for n in choices:
        if abs(n[1] + n[2] + n[3] + n[4] - n[5]) <= 3:
            return n
        if abs(n[1] - n[2] - n[3] + n[4] - n[5]) <= 3:      # claims and expenses printed without brackets
            return [n[0], n[1], -n[2], -n[3], n[4], n[5]]
    return None


def groupings(pieces, n):
    """Every way to join neighbouring pieces into n proper numbers."""
    if n == 0:
        if not pieces:
            yield []
        return
    joined = ""
    for k in range(1, min(8, len(pieces) - n + 1) + 1):
        joined += pieces[k - 1]
        if NUMBER.fullmatch(joined):
            for rest in groupings(pieces[k:], n - 1):
                yield [to_number(joined)] + rest


def six_numbers(run):
    """Read written, earned, claims, expenses, reinsurance, result from the printed figures."""
    pieces = run.split()
    whole = all(NUMBER.fullmatch(p) for p in pieces)
    if whole and len(pieces) in (6, 7, 12, 14):      # 12 or 14 means an unlabelled subtotal follows the row
        n = len(pieces) if len(pieces) < 12 else len(pieces) // 2
        nums = [to_number(p) for p in pieces[:n]]
        good = tidy(nums)
        if good or n == 6:
            return good or nums
    pieces = pieces[:22]
    for n in (6, 7):                                 # numbers broken into pieces: rejoin them
        for nums in groupings(pieces, n):
            good = tidy(nums)
            if good and any(good):
                return good
    joined = NUMBER.findall("".join(pieces))         # last resort, reported as "parts do not add up"
    return [to_number(j) for j in joined] if len(joined) == 6 else None


def tables_of(cells, skip=()):
    """Groups of class rows printed close together, with no class repeated."""
    text = " ".join(cells)
    text = re.sub("[\u2010-\u2015\u2212]", "-", text).replace("\u2019", "'")
    hits = []
    for name, pattern in CLASSES.items():
        if name in skip:
            continue
        for m in re.finditer(pattern + RUN, text, re.I):
            nums = six_numbers(m.group(1))
            if nums:
                hits.append((m.start(), m.end(), name, nums))
    hits.sort()
    table, last = [], None
    for start, end, name, nums in hits:
        if table and (start - last > 900 or name in [t[0] for t in table]):
            yield table
            table = []
        table.append((name, nums))
        last = end
    if table:
        yield table


def main():
    facts = pd.read_csv(HERE / "facts.csv", low_memory=False)
    head = facts[(facts["tag"] == "GrossPremiumsWritten") & facts["labels"].isna()]
    old = pd.read_csv(HERE / "classes.csv")
    found, log = [], []

    for path in sorted((HERE / "accounts").glob("*_2024.html")):
        syndicate = int(path.name.split("_")[0])
        mine = head[head["file"] == path.name]
        unit = mine["unit"].iloc[0] if len(mine) else None
        target = {int(e[:4]): v for e, v in zip(mine["end"], mine["value"])}
        done = set()
        cells = words(path)                               # "Energy" is usually only an extra note, so try without it first
        tables = list(tables_of(cells, skip=("Energy",))) + list(tables_of(cells))
        for table in tables:
            printed = sum(nums[0] for _, nums in table)
            for year, premium in target.items():
                if year in done or not premium or not printed:
                    continue
                scale = next((s for s in (1_000, 1, 1_000_000) if abs(printed * s / premium - 1) < 0.001), None)
                if scale is None:
                    continue
                t = pd.DataFrame([[n] + [v * scale for v in nums] for n, nums in table], columns=["class"] + MONEY)
                room = abs(premium) * 0.001 + 5_000              # rounding in the printed table
                parts = (t["earned"] + t["claims"] + t["expenses"] + t["reinsurance"] - t["result"]).abs()
                note = []
                if (parts > room).any():
                    note.append("parts do not add up: " + ", ".join(t.loc[parts > room, "class"]))
                if year == 2024:                                  # compare with the tagged 2025 report
                    b = old[(old["syndicate"] == syndicate) & (old["year"] == 2024)].set_index("class")
                    if syndicate in RENAME:
                        b = b.rename(index=RENAME[syndicate])
                    if len(b) and b["unit"].iloc[0] == unit:
                        a = t.set_index("class")
                        d = (a[MONEY].reindex(a.index.union(b.index)).fillna(0)
                             - b[MONEY].reindex(a.index.union(b.index)).fillna(0)).abs()
                        if (d > room).any().any():
                            note.append("2025 report changed: " + ", ".join(d.columns[(d > room).any()])
                                        + " in " + ", ".join(d.index[(d > room).any(axis=1)]))
                    elif len(b):
                        note.append("2025 report uses another currency, not compared")
                t.insert(0, "year", year)
                t.insert(0, "syndicate", syndicate)
                t["unit"] = unit
                found.append(t)
                done.add(year)
                log.append({"syndicate": syndicate, "year": year, "status": "check" if note else "ok", "note": "; ".join(note)})
                break
        for year in sorted(set(target) - done):
            log.append({"syndicate": syndicate, "year": year, "status": "NOT FOUND", "note": "type this one in by hand"})

    log = pd.DataFrame(log)
    log.to_csv(HERE / "checks_2023.csv", index=False)
    print(log.to_string(index=False))
    if not found:
        return
    new = pd.concat(found)
    new["report"] = 2024
    for syndicate, names in RENAME.items():
        mine = old["syndicate"] == syndicate
        old.loc[mine, "class"] = old.loc[mine, "class"].replace(names)
    keep = ["syndicate", "report", "year", "unit", "class"] + MONEY
    both = pd.concat([new[keep], old[keep]], ignore_index=True)
    ok = both["earned"] >= SMALL
    both["gross_loss_ratio"] = (-both["claims"] / both["earned"]).where(ok)
    both["share_of_book"] = both["earned"] / both.groupby(["syndicate", "report", "year"])["earned"].transform("sum")
    both.sort_values(["syndicate", "report", "year", "class"]).to_csv(HERE / "classes_all.csv", index=False)
    print(f"\n2023 class tables found for {(new['year'] == 2023).groupby(new['syndicate']).any().sum()} syndicates. "
          "Saved classes_all.csv")


if __name__ == "__main__":
    main()
