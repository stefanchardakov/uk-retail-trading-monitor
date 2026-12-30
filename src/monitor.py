"""UK retail trading monitor built from the ONS Retail Sales Index (DRSI).

Usage:
    python src/monitor.py             download the latest file, fall back to the snapshot
    python src/monitor.py --offline   use the snapshot only
"""
import argparse
import io
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "data" / "drsi_snapshot.csv"
URL = ("https://www.ons.gov.uk/file?uri=/businessindustryandtrade/retailindustry/"
       "datasets/retailsales/current/drsi.csv")
HEADERS = {"User-Agent": "uk-retail-trading-monitor/1.0"}

# ONS series codes (CDIDs), seasonally adjusted: value index, volume index, online share.
SECTORS = {
    "Food stores": ("EAQW", "EAPT", "MS72"),
    "Clothing and footwear": ("EARA", "EAPX", "MS76"),
    "Household goods": ("EARB", "EAPY", "MS77"),
    "Non-specialised stores": ("EAQX", "EAPU", "MS6Z"),
    "Other non-food": ("EAQZ", "EAPW", "MS74"),
    "Cosmetics and toiletries": ("JO2S", "JO5M", None),
}


def parse(text: str) -> pd.DataFrame:
    """Return monthly rows only, one column per CDID, indexed by month."""
    raw = pd.read_csv(io.StringIO(text), header=None, dtype=str, low_memory=False)
    if raw.iat[1, 0] != "CDID":
        raise ValueError("Unexpected file layout: row 2 should start with 'CDID'")
    raw.columns = raw.iloc[1]
    monthly = raw[raw["CDID"].str.fullmatch(r"\d{4} [A-Z]{3}", na=False)].copy()
    monthly.index = pd.to_datetime(monthly.pop("CDID"), format="%Y %b")
    return monthly.apply(pd.to_numeric, errors="coerce").sort_index()


def validate(data: pd.DataFrame) -> None:
    """Stop rather than publish numbers from a broken file."""
    needed = [c for codes in SECTORS.values() for c in codes if c]
    missing = [c for c in needed if c not in data.columns]
    if missing:
        raise ValueError(f"Missing series: {missing}")
    if len(data) < 24:
        raise ValueError("Fewer than 24 months of data")
    if data.index.duplicated().any():
        raise ValueError("Duplicate months")
    if len(data.index) != len(pd.date_range(data.index[0], data.index[-1], freq="MS")):
        raise ValueError("Gap in the monthly series")
    if data[needed].tail(24).isna().any().any():
        raise ValueError("Blank values in the last 24 months")


def load(offline: bool) -> tuple[pd.DataFrame, str]:
    if not offline:
        try:
            response = requests.get(URL, headers=HEADERS, timeout=60)
            response.raise_for_status()
            data = parse(response.text)
            validate(data)
            SNAPSHOT.write_text(response.text, encoding="utf-8")
            return data, "live download"
        except (requests.RequestException, ValueError, IndexError, KeyError) as error:
            print(f"Live data unavailable, using snapshot: {error}", file=sys.stderr)
    data = parse(SNAPSHOT.read_text(encoding="utf-8-sig"))
    validate(data)
    return data, "saved snapshot"


def summarise(data: pd.DataFrame) -> pd.DataFrame:
    """Latest three months compared with the same three months a year earlier.

    Three months are used because single months are volatile.
    """
    rows = []
    for name, (value_code, volume_code, online_code) in SECTORS.items():
        growth = {}
        for label, code in [("value", value_code), ("volume", volume_code)]:
            series = data[code]
            growth[label] = series.iloc[-3:].mean() / series.iloc[-15:-12].mean() - 1
        row = {
            "sector": name,
            "value_growth_pct": growth["value"] * 100,
            "volume_growth_pct": growth["volume"] * 100,
            # Price effect implied by the gap between value and volume.
            "price_effect_pct": ((1 + growth["value"]) / (1 + growth["volume"]) - 1) * 100,
        }
        if online_code:
            online = data[online_code]
            row["online_share_pct"] = online.iloc[-3:].mean()
            row["online_change_points"] = online.iloc[-3:].mean() - online.iloc[-15:-12].mean()
        rows.append(row)
    return pd.DataFrame(rows).round(1)


def charts(data: pd.DataFrame, summary: pd.DataFrame) -> None:
    ax = summary.set_index("sector")[["value_growth_pct", "volume_growth_pct"]].plot.barh(figsize=(9, 5))
    ax.set_title(f"Growth on a year earlier, 3 months to {data.index[-1]:%B %Y}")
    ax.set_xlabel("%")
    ax.set_ylabel("")
    ax.axvline(0, color="black", linewidth=0.8)
    ax.legend(ax.containers, ["Value (cash)", "Volume (quantity)"])
    plt.tight_layout()
    plt.savefig(ROOT / "images" / "growth.png", dpi=150)
    plt.close()

    codes = {codes[2]: name for name, codes in SECTORS.items() if codes[2]}
    ax = data[list(codes)].loc["2019-01-01":].rename(columns=codes).plot(figsize=(9, 5))
    ax.legend(title="")
    ax.set_title("Online share of sales, seasonally adjusted")
    ax.set_ylabel("%")
    ax.set_xlabel("")
    plt.tight_layout()
    plt.savefig(ROOT / "images" / "online_share.png", dpi=150)
    plt.close()


def report(summary: pd.DataFrame, month: pd.Timestamp, source: str) -> str:
    lines = [f"# Retail trading summary: 3 months to {month:%B %Y}", "",
             f"Great Britain, seasonally adjusted, compared with a year earlier. Source used: {source}.", "",
             "| Sector | Value % | Volume % | Implied price effect % | Online share % |",
             "| --- | --- | --- | --- | --- |"]
    for r in summary.itertuples():
        online = "n/a" if pd.isna(r.online_share_pct) else f"{r.online_share_pct:.1f}"
        lines.append(f"| {r.sector} | {r.value_growth_pct:+.1f} | {r.volume_growth_pct:+.1f} "
                     f"| {r.price_effect_pct:+.1f} | {online} |")
    price_only = summary[(summary.value_growth_pct > 0) & (summary.volume_growth_pct <= 0)].sector
    lines += ["", "**Growing in cash but not in quantity:** " + (", ".join(price_only) or "none") + ".",
              "", "Caution: cosmetics and toiletries is a small series that stepped up sharply in January 2026. "
              "Check ONS notes before treating its growth as a trend.",
              "", "Contains public sector information licensed under the Open Government Licence v3.0."]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true")
    data, source = load(parser.parse_args().offline)
    summary = summarise(data)
    summary.to_csv(ROOT / "outputs" / "sector_summary.csv", index=False)
    charts(data, summary)
    text = report(summary, data.index[-1], source)
    (ROOT / "outputs" / "latest_report.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
