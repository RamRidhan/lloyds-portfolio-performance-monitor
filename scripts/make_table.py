"""Turn facts.csv into a clean table of loss ratios, and check the numbers add up.

Run after read_accounts.py:
    python make_table.py
Makes:  classes.csv   one row per syndicate, year and class
        totals.csv    one row per syndicate and year
        checks.csv    every check that did not add up
"""
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
CLASS = "AnalysisUnderwritingResultsDirectOrReinsuranceDimension"
COLUMN = "LineBusinessDimension"
NAMES = {
    "GrossPremiumsWrittenLoB": "written",
    "GrossPremiumsEarnedLoB": "earned",
    "GrossClaimsIncurredLoB": "claims",
    "GrossOperatingExpensesLoB": "expenses",
    "ReinsuranceBalanceLoB": "reinsurance",
    "UnderwritingResult": "result",
}
MONEY = list(NAMES.values())
SMALL = 1_000_000          # below this earned premium, a loss ratio means nothing
TOLERANCE = 5_000          # allows for rounding to the nearest 1,000


def label(series, name):
    return series.fillna("").str.extract(rf"{name}=([^;]*)")[0].str.strip()


def main():
    facts = pd.read_csv(HERE / "facts.csv", low_memory=False)
    named = facts["file"].str.match(r"\d+_\d{4}\.")
    if not named.all():
        print("Skipped, rename these like 4472_2025.html:", ", ".join(facts.loc[~named, "file"].unique()))
        facts = facts[named].copy()
    facts[["syndicate", "report"]] = facts["file"].str.extract(r"0*(\d+)_(\d{4})").astype(int)
    facts["year"] = facts["end"].str[:4].astype("Int64")

    # 1. The class of business table (note: analysis of underwriting result)
    t = facts[facts["tag"] == "AnalysisUnderwritingResult"].copy()
    t["class"] = label(t["labels"], CLASS).fillna("Total")
    t["column"] = label(t["labels"], COLUMN).map(NAMES)
    keys = ["syndicate", "report", "year", "unit"]
    wide = t.pivot_table(index=keys + ["class"], columns="column", values="value", aggfunc="first").reset_index()
    for c in MONEY:
        if c not in wide:
            wide[c] = pd.NA
    unread = t[t["value"].isna()]
    for f, n in unread["file"].value_counts().items():
        print(f"WARNING: {n} numbers in {f} could not be read. Do not trust this syndicate yet.")
    wide[MONEY] = wide[MONEY].fillna(0)        # a class with no figure in a column really is zero

    # 2. Checks
    problems = []

    def check(row, what, a, b):
        if abs(a - b) > TOLERANCE:
            problems.append({"syndicate": row[0], "report": row[1], "year": row[2],
                             "check": what, "first": a, "second": b, "difference": a - b})

    headline = facts[(facts["tag"] == "GrossPremiumsWritten") & facts["labels"].isna()]
    headline = headline.set_index(["syndicate", "report", "year"])["value"].to_dict()
    for key, g in wide.groupby(["syndicate", "report", "year"]):
        rows = g.set_index("class")
        if "Total" not in rows.index:
            problems.append({"syndicate": key[0], "report": key[1], "year": key[2], "check": "no total row"})
            continue
        total = rows.loc["Total"]
        single = rows.drop(["Total", "DirectInsuranceSubtotal"], errors="ignore")
        for c in MONEY:
            check(key, f"classes add up to total: {c}", single[c].sum(), total[c])
        for name, r in rows.iterrows():
            parts = r["earned"] + r["claims"] + r["expenses"] + r["reinsurance"]
            check(key, f"parts add up to result: {name}", parts, r["result"])
        if key in headline:
            check(key, "table premium matches profit or loss statement", total["written"], headline[key])

    # 3. Ratios. Claims and expenses are stored as minus numbers, so flip the sign
    ok = wide["earned"] >= SMALL
    wide["gross_loss_ratio"] = (-wide["claims"] / wide["earned"]).where(ok)
    wide["gross_expense_ratio"] = (-wide["expenses"] / wide["earned"]).where(ok)

    # 4. Premium in pounds, using the average exchange rate printed in each set of accounts
    fx = facts[facts["labels"].fillna("").str.contains("ForeignExchangeRateTypeDimension=AverageRate")].copy()
    fx["ccy"] = label(fx["labels"], "ForeignExchangeRateCurrenciesInterestDimension")
    fx = fx.pivot_table(index=["syndicate", "report", "year"], columns="ccy", values="value", aggfunc="first")

    def to_pounds(r):
        if r["unit"] == "GBP":
            return r["written"]
        try:
            rates = fx.loc[(r["syndicate"], r["report"], r["year"])]
            usd_per_gbp = rates["USDollar"] / rates["PoundSterling"]
        except KeyError:
            return None
        if r["unit"] != "USD" or not 1.0 < usd_per_gbp < 1.7:
            return None                    # unusual: look at this one yourself
        return r["written"] / usd_per_gbp

    wide["written_gbp"] = wide.apply(to_pounds, axis=1)

    totals = wide[wide["class"] == "Total"].drop(columns="class")
    net = facts[facts["labels"].isna() & facts["tag"].isin(["EarnedPremiumNetReinsurance", "ClaimsIncurredNetReinsurance"])]
    net = net.pivot_table(index=["syndicate", "report", "year"], columns="tag", values="value", aggfunc="first").reset_index()
    net["net_loss_ratio"] = (-net["ClaimsIncurredNetReinsurance"] / net["EarnedPremiumNetReinsurance"]).where(
        net["EarnedPremiumNetReinsurance"] >= SMALL)
    totals = totals.merge(net[["syndicate", "report", "year", "net_loss_ratio"]], how="left")

    classes = wide[~wide["class"].isin(["Total", "DirectInsuranceSubtotal"])]
    classes.to_csv(HERE / "classes.csv", index=False)
    totals.to_csv(HERE / "totals.csv", index=False)
    pd.DataFrame(problems, columns=["syndicate", "report", "year", "check", "first", "second", "difference"]
                 ).to_csv(HERE / "checks.csv", index=False)

    show = totals[["syndicate", "report", "year", "unit", "written", "written_gbp", "gross_loss_ratio", "net_loss_ratio"]].copy()
    for c in ["written", "written_gbp"]:
        show[c] = (show[c] / 1e6).round(1)
    for c in ["gross_loss_ratio", "net_loss_ratio"]:
        show[c] = (show[c] * 100).round(1)
    print(show.to_string(index=False))
    print(f"\nWritten premium in millions, ratios in %. Checks that did not add up: {len(problems)} (see checks.csv)")
    units = set(totals["unit"]) - {"GBP", "USD"}
    if units:
        print("Currency not recognised:", ", ".join(sorted(map(str, units))), "- run the new read_accounts.py first")


if __name__ == "__main__":
    main()
