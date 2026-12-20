"""Unit tests. The numbers below are tiny made-up fixtures used only to test the code;
they are never shown on the website, which is built only from real DOSM downloads."""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import analysis as A


def pop_table():
    rows = []
    for d, st, base in [("Alpha", "Johor", 100), ("Beta", "Johor", 50), ("Gamma", "Kedah", 10)]:
        for age, n in [("0-4", 1), ("15-19", 2), ("20-24", 2), ("30-34", 3), ("45-49", 2), ("60-64", 1), ("85+", 1), ("overall", 12)]:
            for sex in ("both", "male"):
                for eth in ("overall", "citizen"):
                    rows.append(dict(state=st, district=d, date="2026-01-01", sex=sex, age=age, ethnicity=eth, population=base * n / 12))
    return pd.DataFrame(rows)


def inc_table():
    return pd.DataFrame([
        dict(state="Johor", district="Alpha", date="2022-01-01", income_mean=9000, income_median=7000, expenditure_mean=5000, gini=0.35, poverty=0.02),
        dict(state="Johor", district="Beta", date="2022-01-01", income_mean=6000, income_median=5000, expenditure_mean=4000, gini=0.40, poverty=0.08),
        dict(state="Kedah", district="Gamma", date="2022-01-01", income_mean=4000, income_median=3000, expenditure_mean=3000, gini=0.42, poverty=0.15),
        dict(state="Johor", district="Alpha", date="2019-01-01", income_mean=1, income_median=1, expenditure_mean=1, gini=0.1, poverty=0.5),
    ])


def test_band_of():
    assert A.band_of("0-4") == "0-14" and A.band_of("15-19") == "15-24" and A.band_of("35-39") == "25-39"
    assert A.band_of("60-64") == "60+" and A.band_of("85+") == "60+" and A.band_of("overall") is None


def test_population_uses_both_sexes_overall_ethnicity_and_thousands():
    wide, year = A.load_population(pop_table())
    a = wide[wide.district == "Alpha"].iloc[0]
    assert year == 2026
    assert a["15-24"] == pytest.approx(100 * 4 / 12 * 1000)       # 15-19 + 20-24, source is in '000
    assert a["pop_total"] == pytest.approx(100 * 12 / 12 * 1000)  # the "overall" row (also 12) is excluded, not double counted


def test_income_takes_latest_year_only():
    inc, year = A.load_income(inc_table())
    assert year == 2022 and len(inc) == 3
    assert inc.loc[inc.district == "Alpha", "income_median"].iloc[0] == 7000


def test_poverty_percent_is_converted():
    t = inc_table(); t["poverty"] = t["poverty"] * 100
    inc, _ = A.load_income(t)
    assert inc["poverty"].max() < 1


def test_merge_and_match_rate_guard():
    pop, _ = A.load_population(pop_table()); inc, _ = A.load_income(inc_table())
    m, rate = A.merge_tables(pop, inc)
    assert rate == 1 and len(m) == 3
    bad = inc.assign(district=["x1", "x2", "x3"])
    with pytest.raises(ValueError):
        A.merge_tables(pop, bad)


def test_merge_tolerates_punctuation_and_state_spelling():
    pop, _ = A.load_population(pop_table()); inc, _ = A.load_income(inc_table())
    inc = inc.assign(state=inc["state"].replace({"Johor": "JOHOR"}), district=inc["district"].str.upper() + ".")
    m, rate = A.merge_tables(pop, inc)
    assert rate == 1


def test_pct_rank_handles_ties_and_missing():
    assert list(A.pct_rank([1, 2, 3])) == pytest.approx([100 / 6, 50, 500 / 6])
    assert A.pct_rank([5, 5])[0] == 50
    assert A.pct_rank([1, np.nan, 3])[1] == 50


def test_score_orders_sensibly_and_min_pop_filters():
    pop, _ = A.load_population(pop_table()); inc, _ = A.load_income(inc_table())
    m, _ = A.merge_tables(pop, inc)
    s = A.score(m, min_pop=0)
    assert list(s["district"]) == ["Alpha", "Beta", "Gamma"]
    assert s["score"].between(0, 100).all()
    assert list(A.score(m, min_pop=20000)["district"]) == ["Alpha", "Beta"]     # Gamma too small


def test_weights_change_the_winner():
    df = pd.DataFrame(dict(district=list("ABC"), state="S", **{"15-24": [90000, 50000, 30000], "25-39": [0, 0, 0],
        "income_median": [3000, 6000, 9000], "expenditure_mean": [2000, 4000, 6000], "poverty": [.1, .1, .1], "gini": [.4, .4, .4]}))
    big = A.score(df, ["15-24"], {"pop": 100, "income": 0, "spend": 0, "poverty": 0, "gini": 0}, 0)
    rich = A.score(df, ["15-24"], {"pop": 0, "income": 100, "spend": 0, "poverty": 0, "gini": 0}, 0)
    assert big.iloc[0]["district"] == "A" and rich.iloc[0]["district"] == "C"


def test_payload_shape(tmp_path, monkeypatch):
    pop_table().to_csv(tmp_path / "population_district.csv", index=False)
    inc_table().to_csv(tmp_path / "hies_district.csv", index=False)
    monkeypatch.setattr(A, "RAW", tmp_path)
    p = A.build_payload()
    assert p["meta"]["districts"] == 3 and len(p["findings"]) == 4
    assert set(p["districts"][0]["bands"]) == set(A.BANDS)
