"""Download the two OpenDOSM datasets this project needs, as plain CSV.

  hies_district         household income, spending, poverty and inequality by district (HIES survey)
  population_district   population by district, sex, age group and ethnicity

Source: OpenDOSM / data.gov.my, Department of Statistics Malaysia, licence CC BY 4.0.
The parquet file is one quick download; the JSON API is the slower fallback.
"""
import sys, time
from pathlib import Path
import pandas as pd
import requests

API = "https://api.data.gov.my/data-catalogue"
SOURCES = {
    "hies_district": "https://storage.dosm.gov.my/hies/hies_district.parquet",
    "population_district": "https://storage.dosm.gov.my/population/population_district.parquet",
}
RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
PAGE = 5000


def via_parquet(name):
    return pd.read_parquet(SOURCES[name])


def via_api(name):
    rows, offset = [], 0
    while True:
        for _ in range(4):                       # retry only when the API says "too many requests"
            r = requests.get(API, params={"id": name, "limit": PAGE, "offset": offset}, timeout=60)
            if r.status_code != 429:
                break
            print("  rate limited, waiting 20s ...")
            time.sleep(20)
        r.raise_for_status()
        chunk = r.json()
        if not isinstance(chunk, list):
            raise ValueError(f"unexpected API response for {name}: {str(chunk)[:200]}")
        rows += chunk
        if len(chunk) < PAGE:
            break
        offset += PAGE
        time.sleep(4)
    return pd.DataFrame(rows)


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    for name in SOURCES:
        try:
            df, how = via_parquet(name), "parquet"
        except Exception as e:
            print(f"  parquet failed for {name} ({e}); trying the slower API ...")
            df, how = via_api(name), "api"
        if df.empty:
            sys.exit(f"{name}: empty result")
        df.to_csv(RAW / f"{name}.csv", index=False)
        print(f"{name:22s} {len(df):7d} rows via {how}  cols={list(df.columns)}")
    print("done -> data/raw/*.csv")


if __name__ == "__main__":
    main()
