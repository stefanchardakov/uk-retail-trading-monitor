# Decisions

| Choice | Why | Rejected |
| --- | --- | --- |
| ONS DRSI CSV file | Official, one file, stable address | A third-party copy of the data |
| Seasonally adjusted series | Comparable across months | Unadjusted (dominated by Christmas) |
| Latest 3 months against the same 3 a year earlier | Smooths volatile months | Single-month growth |
| Snapshot fallback | The report still runs when the site is down | Failing with no output |
| Validate before saving | A bad download must not overwrite a good snapshot | Saving first |
| No weather analysis yet | The weather data has not been collected | Claiming a link without data |
