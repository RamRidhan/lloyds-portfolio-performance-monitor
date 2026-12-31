"""Early warning test. The rules below were agreed on 31 December 2026, before this was run.

Run after read_2023.py:
    python test_warnings.py
Makes:  warnings.csv   every case, which rules fired, and what happened next
"""
from math import comb
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
LOSS_RATIO_UP = 0.05        # rule A, 2023 to 2024
SHARE_UP = 0.05             # rule B, 2023 to 2024
GROWTH = 0.25               # rule C, 2023 to 2024
GOT_WORSE = 0.05            # outcome, 2024 to 2025
SMALLEST = 10_000_000       # earned premium in every year, own currency
LEFT_OUT = [44, 457, 1301, 3002]


def chance(hits, warned, worse, cases):
    """How often random warnings would do at least this well."""
    return sum(comb(worse, k) * comb(cases - worse, warned - k)
               for k in range(hits, min(worse, warned) + 1)) / comb(cases, warned)


def main():
    c = pd.read_csv(HERE / "classes_all.csv")
    c = c[~c["syndicate"].isin(LEFT_OUT)]
    c["lr"] = -c["claims"] / c["earned"].where(c["earned"] > 0)
    w = c.pivot_table(index=["syndicate", "class"], columns=["report", "year"],
                      values=["earned", "written", "lr", "share_of_book"])
    size = w["earned"][[(2024, 2023), (2024, 2024), (2025, 2024), (2025, 2025)]]
    w = w[(size >= SMALLEST).all(axis=1)]

    t = pd.DataFrame(index=w.index)
    # Warnings: only the 2024 report. Outcome: only the 2025 report
    t["lr_2023"], t["lr_2024"] = w["lr"][(2024, 2023)], w["lr"][(2024, 2024)]
    t["lr_change_before"] = t["lr_2024"] - t["lr_2023"]
    t["share_change"] = w["share_of_book"][(2024, 2024)] - w["share_of_book"][(2024, 2023)]
    t["growth"] = w["written"][(2024, 2024)] / w["written"][(2024, 2023)] - 1
    t["lr_change_after"] = w["lr"][(2025, 2025)] - w["lr"][(2025, 2024)]
    t["A_loss_ratio"] = t["lr_change_before"] >= LOSS_RATIO_UP
    t["B_share"] = t["share_change"] >= SHARE_UP
    t["C_growth"] = t["growth"] > GROWTH
    t["any_rule"] = t[["A_loss_ratio", "B_share", "C_growth"]].any(axis=1)
    t["got_worse"] = t["lr_change_after"] >= GOT_WORSE
    t.to_csv(HERE / "warnings.csv")

    n, bad = len(t), int(t["got_worse"].sum())
    print(f"{n} cases, {t.index.get_level_values(0).nunique()} syndicates. Got worse: {bad} ({bad / n:.0%})\n")
    rows = []
    for rule in ["A_loss_ratio", "B_share", "C_growth", "any_rule"]:
        f = t[rule]
        hit = int((f & t["got_worse"]).sum())
        rows.append({"rule": rule, "warnings": int(f.sum()), "right": hit, "false": int(f.sum()) - hit,
                     "missed": bad - hit, "right_%": round(100 * hit / max(f.sum(), 1)),
                     "caught_%": round(100 * hit / bad),
                     "by_luck": round(chance(hit, int(f.sum()), bad, n), 2),
                     "avg_change_if_warned": round(100 * t.loc[f, "lr_change_after"].mean(), 1),
                     "avg_change_if_not": round(100 * t.loc[~f, "lr_change_after"].mean(), 1)})
    print(pd.DataFrame(rows).to_string(index=False))


if __name__ == "__main__":
    main()
