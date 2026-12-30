# UK retail trading monitor

[![Tests](https://github.com/stefanchardakov/uk-retail-trading-monitor/actions/workflows/tests.yml/badge.svg)](https://github.com/stefanchardakov/uk-retail-trading-monitor/actions/workflows/tests.yml)

**Question:** which parts of British retail are really growing, and which are only charging more?

**Answer (three months to November 2026, against a year earlier):**

- Food store sales rose 2.7% in cash but only 0.3% in volume, so most of the growth is price.
- Non-specialised stores (such as department stores) took 1.5% more cash for 0.4% less volume.
- Clothing and footwear fell in both cash (0.8%) and volume (1.5%).
- Household goods grew 2.0% in volume, and their online share rose 3.9 points to 29.5%.

![Growth by sector](images/growth.png)

These bullets describe the release of 18 December 2026. The chart above and the [latest table](outputs/latest_report.md) refresh with each monthly run.

## What a retailer could do with it
1. Compare your own sales growth with your sector's volume figure, not just the cash figure.
2. In food, plan stock on flat volume even though takings are up.
3. Where the online share is moving quickly (household goods), review how much space and stock sit in store.

## How it works
`src/monitor.py` downloads the ONS Retail Sales Index file, checks it, calculates three-month growth, draws charts and writes the summary.
If the download or the checks fail, it uses the last good snapshot and says so.
A GitHub Actions workflow is set to run it monthly and commit any change.

```
pip install -r requirements.txt
python src/monitor.py            # live
python src/monitor.py --offline  # snapshot
python -m pytest
```

Tests cover a known-answer calculation, rejection of a broken file, the fallback, and a comparison with growth rates that ONS publishes.

## Method and limits
- Seasonally adjusted data, so that months can be compared.
- Three-month averages, because single months are volatile.
- "Price effect" is (1 + value growth) / (1 + volume growth) - 1. It is implied by the index, not an official inflation rate.
- Great Britain only, and ONS revises past months.
- Cosmetics and toiletries is a small series with a sharp step in January 2026; its growth needs checking before use.
- The live download depends on the ONS address staying the same.

## Data and licence
[ONS Retail Sales Index time series](https://www.ons.gov.uk/businessindustryandtrade/retailindustry/datasets/retailsales/current), release of 18 December 2026.
Contains public sector information licensed under the Open Government Licence v3.0. The MIT licence covers the code.
