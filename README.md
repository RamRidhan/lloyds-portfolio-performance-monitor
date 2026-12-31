# Lloyd's Portfolio Performance Monitor

**The overall loss ratio improved by three points. Third-party liability got four points worse.**
This monitor shows which class needs attention, and which early warnings to trust before changing appetite.

### [▶ Open the live monitor](https://ramridhan.github.io/lloyds-portfolio-performance-monitor/)

<a href="https://ramridhan.github.io/lloyds-portfolio-performance-monitor/">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/overview-dark.png">
    <img src="images/overview-light.png" alt="Gross loss ratio by class, 2024 to 2025. Third-party liability rose from 58.8% to 63.1%, while the whole pool fell from 54.0% to 50.9%.">
  </picture>
</a>

## What it tells a portfolio team

| Question | What the data shows | Recommendation |
|---|---|---|
| **Where is performance slipping?** | Liability went from 58.8% to **63.1%**, hidden by a better total | Review liability first |
| **Is it claims or business mix?** | Almost all of the pool's movement came from **claims** | Look at claims experience and pricing before class mix |
| **Should one bad year trigger a cut?** | A rising loss ratio was a false alarm **84%** of the time | Find the cause before reducing appetite |
| **Is a very good year safe?** | After a sharp improvement, **48%** got worse, against 27% normally (early sign, not yet proven) | Review before growing the class |

## Test your own trigger

Choose a class, set how far the loss ratio must move, and see how often that warning would have been right.

<a href="https://ramridhan.github.io/lloyds-portfolio-performance-monitor/#try">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/monitor-dark.png">
    <img src="images/monitor-light.png" alt="The trigger tool. A rise of 5 points or more gave 55 warnings, 9 of them right: 16%, against 27% picking at random.">
  </picture>
</a>

## What's behind it

- **Coverage:** published accounts for 24 Lloyd's syndicates, 58% of 2025 market premium. The class view pools 23 of them.
- **Data checks:** 48 sets of accounts, in different formats and currencies, reconciled to published premium.
- **Trigger test:** 104 class results. Warnings used only the 2024 accounts, and the 2025 accounts showed whether they were right.
- **Tools:** Python (pandas, lxml), Power BI, and HTML and JavaScript for the live page.

<details>
<summary><b>Limits to know before relying on it</b></summary>

- It tests one outcome year, 2025, which was fairly kind to insurers.
- The 48% pattern was spotted after the test, so it needs checking on other years.
- The trigger rules were set before the test, but after seeing the 2025 totals.
- The pool is hypothetical, classes are broad, and rate change isn't published.
- The page is a fixed snapshot, not a live data feed.

</details>

<details>
<summary><b>Run it yourself</b></summary>

The accounts aren't included, because Lloyd's terms apply to them. Save them in `scripts/accounts`, named like `1234_2025.html`, then:

```bash
pip install -r requirements.txt
cd scripts
python check_files.py      # are the files complete?
python read_accounts.py    # read the figures
python make_table.py       # build and reconcile the class table
python read_2023.py        # add 2023 from the 2024 accounts
python test_warnings.py    # test the triggers
```

</details>

---

**Ram Ridhan**, London · [LinkedIn](https://www.linkedin.com/in/ramridhan) · [GitHub](https://github.com/RamRidhan)

<sub>Independent, self-directed work using my own calculations. Not endorsed by Lloyd's, and not advice. AI tools helped write the code and page.</sub>
