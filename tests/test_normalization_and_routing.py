"""Regression tests for cross-statement XBRL scale validation, hard quarantine, and sector routing."""
from datetime import date
from pathlib import Path
from types import SimpleNamespace

from ruleone.health import coverage
from ruleone.marketwide import build_universe
from ruleone.normalize import validate_scale
from ruleone.screener import analyze, write_outputs
from ruleone.sectors import FINANCIAL_FLAG, FUND_BDC_FLAG, REIT_FLAG, sector_profile
from ruleone.valuation import LENDER_FLAG


# ---------------------------------------------------------------- sector routing
def test_sector_profile_routes_special_cohorts_up_front():
    lender = sector_profile("OPFI", sic="6199", industry="Finance Services")
    assert lender.cohort == "lender" and lender.is_lender and lender.is_financial
    assert not lender.allow_payback and not lender.allow_ten_cap
    assert LENDER_FLAG in lender.flags and FINANCIAL_FLAG in lender.flags

    insurer = sector_profile("PGR", sic="6331", industry="Fire, Marine & Casualty Insurance")
    assert insurer.cohort == "insurer" and insurer.peak_insurer_rule and insurer.is_financial
    assert insurer.allow_payback and insurer.allow_ten_cap

    bank = sector_profile("JPM", sic="6021", industry="National Commercial Banks")
    assert bank.cohort == "bank" and bank.is_bank and bank.is_financial and not bank.is_lender

    reit = sector_profile("O", sic="6798", industry="Real Estate Investment Trusts")
    assert reit.cohort == "reit" and reit.is_reit and REIT_FLAG in reit.flags

    fund = sector_profile("UTF", sic="", industry="Closed-end fund / BDC (no SIC code)", sector="Funds & BDCs")
    assert fund.cohort == "fund_bdc" and not fund.allow_payback and not fund.allow_ten_cap
    assert FUND_BDC_FLAG in fund.flags

    foreign = sector_profile("BABA", sic="5961", industry="Retail", currency="CNY", loc="CN")
    assert foreign.cohort == "standard" and foreign.is_foreign

    std = sector_profile("MSFT", sic="7372", industry="Services-Prepackaged Software")
    assert std.cohort == "standard" and not std.is_financial and std.allow_payback and std.flags == ()


# ---------------------------------------------------------------- XBRL scale validation
def test_validate_scale_catches_real_incident_classes():
    # Clean business passes
    ok = validate_scale(
        price=100.0, shares=100e6, eps=5.0, revenue=5e9, net_income=500e6, ocf=650e6,
        market_shares=101e6, ten_cap=65.0, payback=55.0, status="ON DECK",
    )
    assert ok["ok"] and ok["reasons"] == [] and ok["flag"] == ""

    # ATEX/AVAH class: net_income tagged in thousands while cover shares & EPS are normal
    atex = validate_scale(
        price=80.48, shares=19_498_473, eps=4.83, revenue=200e6, net_income=90_635, ocf=80e6,
        market_shares=19_500_000, ten_cap=40.0, payback=35.0, status="BUY",
    )
    assert not atex["ok"]
    assert any("EPS x shares" in r for r in atex["reasons"])
    assert any("mixed XBRL units" in r for r in atex["reasons"])

    # AIT class: BOTH shares AND net_income tagged in thousands, while revenue & OCF are in full USD
    ait = validate_scale(
        price=220.0, shares=38_500, eps=9.5, revenue=4.5e9, net_income=365_000, ocf=420e6,
        market_shares=38_500_000, ten_cap=105_000.0, payback=85_000.0, status="BUY*",
    )
    assert not ait["ok"]
    assert any("market share count" in r for r in ait["reasons"])
    assert any("OCF" in r for r in ait["reasons"])
    assert any("Ten Cap" in r for r in ait["reasons"])

    # AIT class even WITHOUT Yahoo market_shares fallback: OCF/NI + mcap/revenue + OCF/mcap still catch it!
    ait_no_yf = validate_scale(
        price=220.0, shares=38_500, eps=9.5, revenue=4.5e9, net_income=365_000, ocf=420e6,
        market_shares=None, ten_cap=105_000.0, payback=85_000.0, status="BUY*",
    )
    assert not ait_no_yf["ok"]
    assert any("market cap < 2% of revenue" in r for r in ait_no_yf["reasons"])
    assert any("OCF" in r for r in ait_no_yf["reasons"])

    # Distressed loss-maker (ALTO/ATHS/WHLR): NOT falsely flagged on mcap/revenue or cash ratios
    distressed = validate_scale(
        price=2.0, shares=5e6, eps=-4.0, revenue=900e6, net_income=-400e6, ocf=60e6,
        market_shares=5e6, ten_cap=50.0, payback=40.0, status="NO STICKER",
    )
    assert distressed["ok"]


# ---------------------------------------------------------------- hard quarantine end-to-end
def test_analyze_and_write_outputs_hard_quarantine_scale_suspect_ticker(monkeypatch, tmp_path: Path):
    import ruleone.screener as sc

    years = {}
    for i, y in enumerate(range(2015, 2026)):
        k = 1.12 ** i
        years[y] = {
            "end": f"{y}-12-31", "revenue": 1e9 * k, "eps": 2.0 * k, "shares": 100e6,
            "equity": 500e6 * k, "ocf": 250e6 * k, "capex": -30e6 * k, "da": 20e6 * k,
            "op_income": 300e6 * k, "pretax": 300e6 * k, "tax": 60e6 * k,
            "net_income": 200e6 * k, "lt_debt": 50e6,
        }

    # Simulate an AIT-class TTM where shares and net_income are in thousands, creating a fake BUY* signal
    bad_cf = {
        "name": "Bad Scale Corp",
        "currency": "USD",
        "annual": years,
        "ttm": {
            "_end": "2026-06-30", "revenue": 3.5e9, "eps": 6.0, "net_income": 600_000,
            "ocf": 700e6, "capex": -50e6, "da": 30e6, "tax": 100e6, "sbc": 10e6,
        },
        "latest": {"diluted_shares": 100_000, "diluted_shares_date": "2026-06-30", "lt_debt": 50e6, "cash": 10e6},
    }
    monkeypatch.setattr(sc, "load_company", lambda f, cik: bad_cf)
    monkeypatch.setattr(sc, "load_prices", lambda f, t: {
        "price": 100.0, "currency": "USD", "as_of": "2026-11-21",
        "series": [(f"{y}-12-31", 15.0 * years[y]["eps"], 15.0 * years[y]["eps"]) for y in years],
    })
    monkeypatch.setattr(sc, "normalize", lambda f, l, cf, today: {
        "currency": "USD", "fx": 1.0, "share_factor": 1.0, "shares": 100_000, "eps": 6.0,
        "eps_source": "xbrl", "market_shares": 100_000_000, "ttm": cf["ttm"], "latest": cf["latest"],
        "annual_usd": years, "eps_by_end": {r["end"]: r["eps"] for r in years.values()},
        "debt": 50e6, "cash": 10e6, "notes": [],
    })
    monkeypatch.setattr(sc, "load_events", lambda f, cik, px, today: {"sic": "Industrial Machinery", "drawdown_52w": -0.25})

    rec = analyze(None, SimpleNamespace(ticker="BADS", name="Bad Scale Corp", exchange="NYSE", cik=1), None, date(2026, 11, 26))
    assert rec is not None
    assert rec["status"] == "QUARANTINED"
    assert rec["buy_signals"] == ""
    assert rec["methods_agree"] == 0
    assert "scale_suspect:" in rec["flags"]

    meta = {"run_date": "2026-11-26", "universe": 5800, "with_data": 4600, "stage1": 250, "price_date": "2026-11-21"}
    lists = write_outputs([rec], tmp_path, meta)
    assert lists["buy_range"] == []
    assert lists["buy_range_alt_methods"] == []
    assert lists["on_deck"] == []
    assert lists["wonderful_companies"] == []
    assert len(lists["quarantined"]) == 1 and lists["quarantined"][0]["ticker"] == "BADS"
    assert (tmp_path / "latest" / "quarantined.csv").exists()
    assert (tmp_path / "archive" / "2026-11-26" / "quarantined.csv").exists()
    assert "Quarantined" in (tmp_path / "latest" / "README.md").read_text()
    assert meta["quarantined"] == 1


def test_build_universe_quarantines_fy_scale_anomalies_and_health_counts_them():
    years = {}
    for i, y in enumerate(range(2015, 2026)):
        k = 1.12 ** i
        years[y] = {
            "end": f"{y}-12-31", "revenue": 1e9 * k, "eps": 5.0 * k, "shares": 100_000,
            "equity": 500e6 * k, "ocf": 250e6 * k, "capex": -30e6 * k,
            "op_income": 300e6 * k, "pretax": 300e6 * k, "tax": 60e6 * k,
            "net_income": 500_000 * k, "lt_debt": 10e6,
        }
    listing = SimpleNamespace(ticker="AITX", name="Bad FY Scale", exchange="NYSE", cik=99)
    weekly = {"AITX": {"meta": {"regularMarketPrice": 100.0, "currency": "USD"}, "series": []}}
    monthly = {"AITX": {"series": [(f"{y}-12-31", 15.0 * years[y]["eps"], 0) for y in years]}}
    sectors = {99: {"sic": "5085", "industry": "Industrial Supplies", "sector": "Industrials"}}
    rows = build_universe(
        {99: listing}, {99: years}, [], weekly, monthly, {99: {"shares": 100_000, "loc": "US"}},
        {99}, lambda b: "A", sectors,
    )
    assert rows[0]["status"] == "QUARANTINED"
    assert rows[0]["methods_agree"] == 0
    assert "scale_suspect:" in rows[0]["flags"]
    assert coverage(rows)["quarantined"] == 1
