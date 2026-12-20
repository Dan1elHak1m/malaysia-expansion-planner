"""Turn the two raw DOSM tables into one row per district, plus the scoring rules.

Business question: where should a retail or F&B chain open its next outlet?
A district scores well when it has many people in the target age group AND those
people can afford to spend. The same scoring rules are re-implemented in the page's
JavaScript so visitors can change the weights; tests/test_analysis.py keeps both in step.
"""
import os, re, json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = Path(os.environ.get("RAW_DIR", ROOT / "data" / "raw"))

BANDS = {"0-14": (0, 14), "15-24": (15, 24), "25-39": (25, 39), "40-59": (40, 59), "60+": (60, 200)}

# metric -> (column, higher_is_better)
METRICS = {
    "pop": ("target_pop", True),
    "income": ("income_median", True),
    "spend": ("expenditure_mean", True),
    "poverty": ("poverty", False),
    "gini": ("gini", False),
}
DEFAULT_WEIGHTS = {"pop": 40, "income": 30, "spend": 15, "poverty": 10, "gini": 5}
DEFAULT_BANDS = ["15-24", "25-39"]
MIN_POP = 20000


def norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def band_of(age_label):
    m = re.match(r"\s*(\d+)", str(age_label))
    if not m:
        return None
    start = int(m.group(1))
    for name, (lo, hi) in BANDS.items():
        if lo <= start <= hi:
            return name
    return None


def _lower(df):
    df = df.copy()
    df.columns = [c.strip().lower() for c in df.columns]
    return df


def load_population(df):
    df = _lower(df)
    need = {"district", "date", "age", "population"}
    if not need <= set(df.columns):
        raise ValueError(f"population table is missing columns {need - set(df.columns)}; has {list(df.columns)}")
    if "sex" in df.columns:
        df = df[df["sex"].astype(str).str.lower() == "both"]
    if "ethnicity" in df.columns:
        df = df[df["ethnicity"].astype(str).str.lower() == "overall"]
    df = df.assign(band=df["age"].map(band_of)).dropna(subset=["band"])
    df["date"] = pd.to_datetime(df["date"])
    latest = df["date"].max()
    df = df[df["date"] == latest]
    df["people"] = pd.to_numeric(df["population"], errors="coerce") * 1000     # source is in thousands
    keys = ["state", "district"] if "state" in df.columns else ["district"]
    wide = df.pivot_table(index=keys, columns="band", values="people", aggfunc="sum").reset_index()
    for b in BANDS:
        if b not in wide.columns:
            wide[b] = 0.0
    wide["pop_total"] = wide[list(BANDS)].sum(axis=1)
    return wide, int(latest.year)


def load_income(df):
    df = _lower(df)
    if not {"district", "date", "income_median"} <= set(df.columns):
        raise ValueError(f"income table has unexpected columns: {list(df.columns)}")
    df["date"] = pd.to_datetime(df["date"])
    df = df[df["date"] == df["date"].max()].copy()
    year = int(df["date"].max().year)
    for c in ["income_mean", "income_median", "expenditure_mean", "gini", "poverty"]:
        if c not in df.columns:
            df[c] = np.nan
        df[c] = pd.to_numeric(df[c], errors="coerce")
    if df["poverty"].max() > 1.5:                      # percent -> proportion
        df["poverty"] = df["poverty"] / 100
    keep = [c for c in ["state", "district", "income_mean", "income_median", "expenditure_mean", "gini", "poverty"] if c in df.columns]
    return df[keep], year


def merge_tables(pop, inc):
    pop = pop.assign(_d=pop["district"].map(norm))
    inc = inc.assign(_d=inc["district"].map(norm))
    if "state" in pop.columns and "state" in inc.columns:
        pop["_s"], inc["_s"] = pop["state"].map(norm), inc["state"].map(norm)
        m = pop.merge(inc.drop(columns=["district", "state"]), on=["_s", "_d"], how="left", suffixes=("", "_i"))
        miss = m["income_median"].isna()
        if miss.any():                                  # retry on district name alone when unique
            uniq = inc[~inc["_d"].duplicated(keep=False)].set_index("_d")
            for i in m.index[miss]:
                d = m.at[i, "_d"]
                if d in uniq.index:
                    for c in ["income_mean", "income_median", "expenditure_mean", "gini", "poverty"]:
                        m.at[i, c] = uniq.at[d, c]
    else:
        m = pop.merge(inc.drop(columns=["district"]), on="_d", how="left")
    rate = m["income_median"].notna().mean()
    if rate < 0.85:
        raise ValueError(f"only {rate:.0%} of districts matched between the two tables; check district names")
    m = m.drop(columns=[c for c in m.columns if c.startswith("_")])
    if "state" not in m.columns:
        m["state"] = ""
    return m, rate


def pct_rank(values):
    a = np.asarray(values, dtype=float)
    out = np.full(len(a), 50.0)
    ok = ~np.isnan(a)
    b = a[ok]
    if len(b):
        out[ok] = [(np.sum(b < v) + 0.5 * np.sum(b == v)) / len(b) * 100 for v in b]
    return out


def score(df, bands=None, weights=None, min_pop=MIN_POP):
    """Return df with target_pop, score (0-100) and rank. Same rules as the page's JavaScript."""
    bands = bands or DEFAULT_BANDS
    weights = {**DEFAULT_WEIGHTS, **(weights or {})}
    d = df.copy()
    d["target_pop"] = d[bands].sum(axis=1)
    d = d[d["target_pop"] >= min_pop].copy()
    total = sum(weights.values()) or 1
    s = np.zeros(len(d))
    for key, (col, high) in METRICS.items():
        p = pct_rank(d[col].values)
        s += weights[key] * (p if high else 100 - p)
    d["score"] = s / total
    d = d.sort_values("score", ascending=False).reset_index(drop=True)
    d["rank"] = d.index + 1
    return d


def findings(df, pop_year, inc_year):
    out = []
    top = score(df).head(10)
    nat = df["pop_total"].sum()
    big = df.sort_values("pop_total", ascending=False)
    share = big.head(10)["pop_total"].sum() / nat * 100
    out.append(f"The 10 biggest districts hold {share:.0f}% of Malaysia's {nat/1e6:.1f} million people ({pop_year} estimate).")
    top20_pop = set(big.head(20)["district"])
    top20_inc = set(df.sort_values("income_median", ascending=False).head(20)["district"])
    out.append(f"Big is not the same as rich: only {len(top20_pop & top20_inc)} of the 20 most populous districts are also in the top 20 for median household income.")
    hi, lo = df.loc[df["income_median"].idxmax()], df.loc[df["income_median"].idxmin()]
    out.append(f"Median household income ranges from RM{lo['income_median']:,.0f} in {lo['district']} to RM{hi['income_median']:,.0f} in {hi['district']}, about {hi['income_median']/lo['income_median']:.1f} times higher ({inc_year} survey).")
    names = ", ".join(top["district"].head(5))
    out.append(f"For a young-adult (ages 15 to 39) retail or F&B brand with default weights, the five best-scoring districts are {names}.")
    return out


def build_payload():
    pop, pop_year = load_population(pd.read_csv(RAW / "population_district.csv"))
    inc, inc_year = load_income(pd.read_csv(RAW / "hies_district.csv"))
    df, rate = merge_tables(pop, inc)
    rows = []
    for _, r in df.iterrows():
        row = {"district": r["district"], "state": r["state"], "pop": int(round(r["pop_total"])),
               "bands": {b: int(round(r[b])) for b in BANDS}}
        for k in ["income_mean", "income_median", "expenditure_mean", "gini", "poverty"]:
            v = r[k]
            row[k] = None if pd.isna(v) else round(float(v), 4 if k in ("gini", "poverty") else 0)
        rows.append(row)
    meta = {"pop_year": pop_year, "income_year": inc_year, "districts": len(rows), "match_rate": round(rate, 3),
            "bands": list(BANDS), "default_bands": DEFAULT_BANDS, "default_weights": DEFAULT_WEIGHTS, "min_pop": MIN_POP}
    return {"meta": meta, "districts": rows, "findings": findings(df, pop_year, inc_year)}


if __name__ == "__main__":
    p = build_payload()
    print(json.dumps(p["findings"], indent=2))
