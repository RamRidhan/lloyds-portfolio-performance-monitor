"""Read tagged (iXBRL) Lloyd's syndicate accounts into one table.

Put the .html files in a folder called "accounts" next to this script, then run:
    python read_accounts.py                  -> makes facts.csv
    python read_accounts.py find premium     -> lists tags whose name contains "premium"
"""
import html
import sys
from pathlib import Path

import pandas as pd
from lxml import etree

HERE = Path(__file__).parent
IX = "{http://www.xbrl.org/2013/inlineXBRL}"
XBRLI = "{http://www.xbrl.org/2003/instance}"
XBRLDI = "{http://xbrl.org/2006/xbrldi}"


def short(name):
    """'lloyds:GrossPremium' -> 'GrossPremium'"""
    return (name or "").strip().split(":")[-1]


def read_contexts(tree):
    """A context says which period a number covers, and which class it is for."""
    contexts = {}
    for c in tree.iter(XBRLI + "context"):
        def date(tag):
            el = c.find(f".//{XBRLI}{tag}")
            return el.text.strip() if el is not None and el.text else None

        labels = []
        for m in c.iter(XBRLDI + "explicitMember"):
            labels.append(f"{short(m.get('dimension'))}={short(m.text)}")
        for m in c.iter(XBRLDI + "typedMember"):
            text = "".join(m.itertext()).strip()
            labels.append(f"{short(m.get('dimension'))}={text}")
        contexts[c.get("id")] = {
            "start": date("startDate"),
            "end": date("endDate") or date("instant"),
            "labels": "; ".join(sorted(labels)),
        }
    return contexts


def read_units(tree):
    """Files use their own codes for units (such as u1), so look up the real currency."""
    units = {}
    for u in tree.iter(XBRLI + "unit"):
        names = [short(m.text) for m in u.iter(XBRLI + "measure")]
        units[u.get("id")] = "/".join(names)
    return units


def read_number(el):
    """Turn the printed text into a real number, using the tag's scale and sign."""
    text = html.unescape("".join(el.itertext()))     # some files contain "&nbsp;" inside numbers
    text = "".join(text.split())                     # removes every kind of space
    fmt = short(el.get("format")).lower()
    if "zero" in fmt or text in {"-", "\u2013", "\u2014"}:
        return 0.0
    if "comma" in fmt:                     # 1.234,5 style
        text = text.replace(".", "").replace(",", ".")
    text = text.replace(",", "").strip("()")
    try:
        value = float(text) * 10 ** int(el.get("scale") or 0)
    except ValueError:
        return None                        # kept as blank so you can investigate
    return -value if el.get("sign") == "-" else value


def read_file(path):
    parser = etree.XMLParser(huge_tree=True, recover=True, resolve_entities=False, no_network=True)
    tree = etree.parse(str(path), parser)
    contexts = read_contexts(tree)
    units = read_units(tree)
    rows = []
    for el in tree.iter(IX + "nonFraction"):
        ctx = contexts.get(el.get("contextRef"), {})
        rows.append({
            "file": path.name,
            "tag": short(el.get("name")),
            "labels": ctx.get("labels", ""),
            "start": ctx.get("start"),
            "end": ctx.get("end"),
            "unit": units.get(el.get("unitRef"), el.get("unitRef")),
            "printed": "".join(el.itertext()).strip(),
            "value": read_number(el),
        })
    return rows


def main():
    out = HERE / "facts.csv"
    if len(sys.argv) == 3 and sys.argv[1] == "find":
        if not out.exists():
            sys.exit("Run 'python read_accounts.py' first.")
        facts = pd.read_csv(out)
        hits = facts[facts["tag"].str.contains(sys.argv[2], case=False, regex=False)]
        print(hits["tag"].value_counts().to_string() if len(hits) else "No tags found.")
        return

    files = sorted(p for p in (HERE / "accounts").glob("*") if p.suffix.lower() in {".html", ".xhtml", ".htm"})
    if not files:
        sys.exit("No .html files found in the 'accounts' folder.")
    rows = []
    for f in files:
        found = read_file(f)
        print(f"{f.name}: {len(found)} numbers" + ("  <- no tags, check this file" if not found else ""))
        rows += found
    facts = pd.DataFrame(rows)
    if facts.empty:
        sys.exit("No tagged numbers found in any file.")
    before = len(facts)
    facts = facts.drop_duplicates(["file", "tag", "labels", "start", "end", "unit", "value"])
    facts.to_csv(out, index=False)
    print(f"\nSaved {len(facts)} rows to facts.csv ({before - len(facts)} repeats removed, "
          f"{facts['value'].isna().sum()} unreadable)")


if __name__ == "__main__":
    main()
