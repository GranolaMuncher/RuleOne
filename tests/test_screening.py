"""Known-answer tests for the code that decides which companies reach the lists: the stage-1
screen, quality tiers, the historical P/E behind every Sticker Price, events and the
last-fiscal-year valuation used for the whole-market table."""
import math
from datetime import date

from ruleone.events import _form4_purchases, event_score, event_summary, load_events
from ruleone.marketwide import fy_valuation
from ruleone.metrics import big_five, bvps, fcf
from ruleone.prices import beta, price_near
from ruleone.screener import quality_tier, rank_score, stage1_pass
from ruleone.valuation import (DCFInputs, dcf, dcf_sensitivity, gordon, historical_pe, payback_price,
                               sticker_price, h_model)

TODAY = date(2026, 10, 13)


class FakeFetcher:
    def __init__(self, json=None, text=None):
        self.json, self.text, self.urls = json, text, []

    def get_json(self, url, ttl_hours=24.0):
        self.urls.append(url)
        return self.json

    def get_text_cached(self, url):
        self.urls.append(url)
        if isinstance(self.text, Exception):
            raise self.text
        return self.text


# ---------------------------------------------------------------- screener
def _b5(**kw):
    b = {"tests_total": 15, "tests_passed": 12, "big5_score": 0.8, "revenue": 100e6, "net_income": 10e6,
         "eps": 1.0, "fy_end": "2025-12-31", "roic10": 0.12, "roic5": 0.11, "roic1": 0.13,
         "debt_payoff_years": 2.0}
    return {**b, **kw}


def test_stage1_pass_thresholds():
    ok = lambda **kw: stage1_pass(_b5(**kw), 0.6, 50e6, TODAY)
    assert ok()
    assert ok(big5_score=0.6) and not ok(big5_score=0.59)        # score is >= min_score
    assert not stage1_pass({}, 0.6, 50e6, TODAY)
    assert not ok(tests_total=7)                                 # too little data to judge
    assert not ok(revenue=49e6)
    assert not ok(net_income=0) and not ok(eps=-0.5)             # must be profitable
    assert ok(fy_end="2025-05-01") and not ok(fy_end="2024-12-31")   # 530 vs 651 days: over 550 is stale
    # needs a 10y or 5y ROIC of at least 10%; the 1y ROIC alone is not enough
    assert ok(roic10=None, roic5=0.10)
    assert not ok(roic10=0.09, roic5=None, roic1=0.30)


def test_quality_tiers():
    assert quality_tier(_b5(debt_payoff_years=3.0)) == "A"       # boundary: 3 years is allowed
    assert quality_tier(_b5(debt_payoff_years=3.1)) == "B"
    assert quality_tier(_b5(debt_payoff_years=None)) == "B"      # unknown debt payoff is not A
    assert quality_tier(_b5(roic1=None)) == "A"                  # a missing ROIC window is skipped
    assert quality_tier(_b5(roic1=0.09, big5_score=0.95)) == "C"  # any ROIC window under 10% drops to C
    assert quality_tier(_b5(big5_score=0.79)) == "B"
    assert quality_tier(_b5(big5_score=0.67)) == "B" and quality_tier(_b5(big5_score=0.66)) == "C"



def test_rank_score():
    # 2 x 0.8 quality + 2 x 50% discount + 1.0 for tier A
    assert rank_score(0.8, 0.5, "A", 0.0, 0, None) == 3.6
    # no Sticker counts as the worst discount (-100%), and a price far above Sticker is clamped to it
    assert rank_score(0.8, None, "C", 0.0, 0, None) == -0.4
    assert rank_score(0.8, 3.0, "C", 0.0, 0, None) == rank_score(0.8, None, "C", 0.0, 0, None)
    # at Sticker: 2 + 0 + 0.5 (B) + 0.25 x 2 events + 0.25 x 3 methods + 0.5 markers
    assert rank_score(1.0, 1.0, "B", 2.0, 3, 0.5) == 4.25
    assert rank_score(0.8, 0.6, "B", 0.0, 1, None) > rank_score(0.8, 0.9, "B", 0.0, 1, None)   # cheaper ranks higher


# ---------------------------------------------------------------- valuation
def test_historical_pe_uses_last_ten_years_and_drops_bad_points():
    eps = {f"{y}-12-31": 1.0 for y in range(2014, 2026)}
    eps["2020-12-31"] = -1.0                                     # loss year: skipped
    prices = {"2014-12-31": 5, "2015-12-31": 5,                  # older than the last 10 years
              "2016-12-31": 10, "2017-12-31": 12, "2018-12-31": 14, "2019-12-31": None,
              "2020-12-31": 30, "2021-12-31": 250,               # P/E of 250 is an outlier: skipped
              "2022-12-31": 16, "2023-12-31": 18, "2024-12-31": 20, "2025-12-31": 22}
    h = historical_pe(eps, prices.get)
    assert h["n"] == 7 and h["low"] == 10 and h["high"] == 22
    assert h["median"] == 16 and math.isclose(h["avg"], 16)
    assert historical_pe({}, prices.get) == {"avg": None, "median": None, "low": None, "high": None, "n": 0}


def test_sticker_future_pe_takes_lower_of_history_and_cap():
    assert sticker_price(1.0, 0.15, 16)["future_pe"] == 16       # history below 2 x 15 = 30
    assert math.isclose(sticker_price(1.0, 0.15, None)["future_pe"], 30)   # no history: 2 x growth
    assert sticker_price(1.0, 0.30, 80)["future_pe"] == 50       # capped at 50
    assert sticker_price(1.0, 0.0, 16) is None


def test_h_model_and_dcf_sensitivity():
    # H-model: 1.04/0.05 + 5 x 0.06/0.05 = 20.8 + 6.0
    assert math.isclose(h_model(1.0, 0.10, 0.04, 5, 0.09), 26.8)
    assert math.isclose(h_model(1.0, 0.04, 0.04, 5, 0.09), gordon(1.0, 0.04, 0.09))
    n = 5
    inp = DCFInputs(revenue0=1000, growth=[0.0] * n, ebit_margin=[0.2] * n, tax_rate=0.25, da_pct=[0.05] * n,
                    capex_pct=[0.05] * n, nwc_pct_of_delta_rev=0.0, wacc=0.10, terminal_growth=0.0,
                    exit_multiple=6.0, net_debt=0, shares=1, mid_year=False)
    grid = dcf_sensitivity(inp, [0.08, 0.10, 0.12], [0.0, 0.02])
    # flat FCF of 150 with no growth is worth 150 / WACC
    assert all(math.isclose(row[0], 150 / w) for row, w in zip(grid, (0.08, 0.10, 0.12)))
    assert all(row[1] > row[0] for row in grid)                  # more terminal growth, more value
    assert math.isclose(grid[1][1], dcf(DCFInputs(**{**inp.__dict__, "terminal_growth": 0.02})).per_share_perpetuity)
    assert inp.wacc == 0.10 and inp.terminal_growth == 0.0       # the input is not changed


# ---------------------------------------------------------------- metrics
def test_bvps_and_fcf():
    assert bvps({"equity": 500, "shares": 100}) == 5
    assert bvps({"equity": 500, "shares": 0}) is None and bvps({"shares": 100}) is None
    assert fcf({"ocf": 100, "capex": -30}) == 70 and fcf({"ocf": 100, "capex": 30}) == 70   # either sign
    assert fcf({"ocf": 100}) == 100 and fcf({"capex": 30}) is None


# ---------------------------------------------------------------- events
FORM4 = """<ownershipDocument>
<nonDerivativeTransaction>
  <transactionCoding><transactionCode>P</transactionCode></transactionCoding>
  <transactionAmounts>
    <transactionShares>
      <value>100</value>
    </transactionShares>
    <transactionPricePerShare><value>50.50</value></transactionPricePerShare>
  </transactionAmounts>
</nonDerivativeTransaction>
<nonDerivativeTransaction>
  <transactionCoding><transactionCode>S</transactionCode></transactionCoding>
  <transactionAmounts><transactionShares><value>200</value></transactionShares>
  <transactionPricePerShare><value>60</value></transactionPricePerShare></transactionAmounts>
</nonDerivativeTransaction>
<nonDerivativeTransaction>
  <transactionCoding><transactionCode>P</transactionCode></transactionCoding>
  <transactionAmounts><transactionShares><value>10</value></transactionShares></transactionAmounts>
</nonDerivativeTransaction>
</ownershipDocument>"""


def test_form4_counts_only_open_market_purchases():
    f = {"accessionNumber": "0000320193-26-000001", "primaryDocument": "xslF345X05/form4.xml"}
    fx = FakeFetcher(text=FORM4)
    assert _form4_purchases(fx, 320193, f) == (5050.0, 110)     # the sale is ignored; no price adds no dollars
    assert fx.urls == ["https://www.sec.gov/Archives/edgar/data/320193/000032019326000001/form4.xml"]
    assert _form4_purchases(FakeFetcher(text=OSError("down")), 320193, f) == (0.0, 0)


def test_event_score():
    assert event_score({}) == 0.0
    assert event_score({"drawdown_52w": -0.10}) == 0.0           # first 10% of a drawdown counts for nothing
    assert math.isclose(event_score({"drawdown_52w": -0.30}), 0.8)
    assert event_score({"drawdown_52w": -0.90}) == 2.0           # capped at +2
    assert event_score({"insider_buys": 2, "insider_buy_usd": 2.5e6}) == 1.5
    assert event_score({"insider_buys": 1, "insider_buy_usd": 50e6}) == 2.0
    assert event_score({"activist_13d": ["x"], "negative_8k": ["y"]}) == 1.0


def test_load_events_from_submissions():
    cik = 320193
    filings = [  # EDGAR lists the newest first
        ("8-K", "2026-10-01", "0000320193-26-000009", "a.htm", "2.05,9.01"),
        ("4", "2026-09-01", "0000320193-26-000008", "xslF345X05/form4.xml", ""),
        ("10-Q", "2026-08-01", "0000320193-26-000007", "q.htm", ""),
        ("SC 13D", "2026-07-01", "0000999999-26-000001", "d.htm", ""),     # an outside activist
        ("SC 13D", "2026-07-01", "0000320193-26-000006", "e.htm", ""),     # filed by the company itself
        ("8-K", "2026-06-01", "0000320193-26-000005", "b.htm", "2.06"),    # older than 60 days
    ]
    keys = ["form", "filingDate", "accessionNumber", "primaryDocument", "items"]
    sub = {"sicDescription": "Electronic Computers",
           "filings": {"recent": {k: [f[i] for f in filings] for i, k in enumerate(keys)}}}
    ev = load_events(FakeFetcher(json=sub, text=FORM4), cik, {"price": 70, "high52": 100}, TODAY)
    assert ev["8k"] == ["2026-10-01: 2.05 Restructuring/exit costs"]       # exhibits item 9.01 left out
    assert ev["negative_8k"] == ["2026-10-01: Restructuring/exit costs"]
    assert ev["insider_buys"] == 1 and ev["insider_buy_usd"] == 5050.0
    assert ev["activist_13d"] == ["SC 13D 2026-07-01"]
    assert ev["last_periodic"] == "10-Q 2026-08-01" and ev["next_earnings_est"] == "2026-10-31"
    assert math.isclose(ev["drawdown_52w"], -0.30) and ev["sic"] == "Electronic Computers"
    assert math.isclose(event_score(ev), 2.8)
    s = event_summary(ev)
    assert "-30% off 52w high" in s and "neg 8-K" in s and "13D" in s


# ---------------------------------------------------------------- prices
def test_price_near():
    series = [("2025-01-31", 10.0, 10.0), ("2025-02-28", 11.0, 11.0), ("2025-06-30", 12.0, 12.0)]
    assert price_near(series, "2025-02-20") == 11.0
    assert price_near(series, "2025-04-30") is None             # nearest bar is over 45 days away
    assert price_near([], "2025-02-20") is None


def test_beta_is_ols_slope_of_monthly_returns():
    dates = [f"{2021 + i // 12}-{i % 12 + 1:02d}-01" for i in range(37)]
    rm = [0.01 * ((i % 5) - 2) for i in range(36)]
    market, stock = [100.0], [50.0]
    for r in rm:
        market.append(market[-1] * (1 + r))
        stock.append(stock[-1] * (1 + 0.005 + 1.5 * r))         # alpha does not change beta
    ms = [(d, p, p) for d, p in zip(dates, market)]
    ss = [(d, p, p) for d, p in zip(dates, stock)]
    assert math.isclose(beta(ss, ms), 1.5, rel_tol=1e-9)
    assert beta(ss[:20], ms[:20]) is None                       # under 24 months of overlap
    flat = [(d, 100.0, 100.0) for d in dates]
    assert beta(ss, flat) is None                               # market never moves


# ---------------------------------------------------------------- whole-market table
def test_fy_valuation_restates_a_split_after_the_last_10k():
    years = {}
    for i, y in enumerate(range(2015, 2026)):
        k = 1.12 ** i
        years[y] = {"end": f"{y}-12-31", "revenue": 100e6 * k, "eps": 1 * k, "shares": 10e6,
                    "equity": 50e6 * k, "ocf": 20e6 * k, "capex": 5e6 * k, "op_income": 30e6 * k,
                    "pretax": 30e6 * k, "tax": 6e6 * k, "net_income": 10e6 * k, "lt_debt": 10e6}
    b5 = big_five(years)
    # a 10:1 split after the last 10-K; history traded at 15x (split-adjusted) earnings
    monthly = [(f"{y}-12-31", 15 * years[y]["eps"] / 10, 0) for y in years]
    out = fy_valuation(years, b5, 10.0, monthly, 100e6)
    k = 1.12 ** 10
    eps = k / 10
    assert out["split_after_fy"] == 10.0 and math.isclose(out["eps"], eps)
    assert out["market_cap"] == 10.0 * 100e6 and math.isclose(out["pe"], 10.0 / eps)
    assert math.isclose(out["hist_pe_median"], 15) and math.isclose(out["windage_growth"], 0.12)
    assert math.isclose(out["sticker"], eps * 1.12 ** 10 * 15 / 1.15 ** 10)
    # Ten Cap: owner earnings = OCF 20 - half of capex 5 + tax 6 = 23.5 (x k), less gross long-term debt
    assert math.isclose(out["ten_cap_price"], (10 * 23.5e6 * k - 10e6) / 100e6)
    assert math.isclose(out["payback_price"], payback_price(15e6 * k, 100e6, 0.12))
    assert math.isclose(out["fcf_yield"], 15e6 * k / (10.0 * 100e6))
    empty = fy_valuation({}, {}, 10.0, [], None)
    assert empty["sticker"] is None and empty["split_after_fy"] == 1.0


def test_lenders_get_no_payback_or_ten_cap():
    # METHOD.md proposal 2026-10-10: OPFI (ROIC 2.7%, $66 Payback) and QFIN were BUY on operating cash flow
    from types import SimpleNamespace
    from ruleone.marketwide import build_universe
    from ruleone.valuation import LENDER_FLAG, is_lender, methods_agree
    assert is_lender("OPFI", "Finance Services") and is_lender("XYZ", "Personal Credit Institutions")
    assert not is_lender("MSFT", "Services-Prepackaged Software")
    lend = SimpleNamespace(ticker="OPFI", name="OppFi", exchange="NYSE", cik="1")
    other = SimpleNamespace(ticker="MSFT", name="Microsoft", exchange="Nasdaq", cik="2")
    sectors = {"1": {"sic": "6199", "industry": "Finance Services", "sector": "Financials"},
               "2": {"sic": "7372", "industry": "Software", "sector": "Technology"}}
    rows = {r["ticker"]: r for r in build_universe({"1": lend, "2": other}, {}, [], {}, {}, {}, set(), lambda b: "C", sectors)}
    assert rows["OPFI"]["payback_price"] is None and rows["OPFI"]["ten_cap_price"] is None
    assert LENDER_FLAG in rows["OPFI"]["flags"] and LENDER_FLAG not in rows["MSFT"]["flags"]
    assert methods_agree(10, 20, None, None) == 1       # n/a prices drop out of "methods agree"


def test_negative_street_eps_growth_caps_windage():
    # METHOD.md proposal 2026-10-10: BRBR 15% windage against Street EPS of -52%, QFIN 14.1% vs -63%, OPFI 13.7% vs -11%
    from ruleone.screener import _street_eps_growth
    from ruleone.valuation import street_capped_growth, sticker_price
    for hist, street in ((0.15, -0.52), (0.141, -0.63), (0.137, -0.11)):
        g, flag = street_capped_growth(hist, street)
        assert g == street and "rebase needed" in flag
        assert sticker_price(5.0, g, 20.0) is None           # no Sticker until rebased
    assert street_capped_growth(0.12, 0.08) == (0.12, "")      # positive Street growth leaves the history rate alone
    assert street_capped_growth(0.12, None) == (0.12, "")
    assert street_capped_growth(None, -0.2) == (None, "")
    assert _street_eps_growth({"BRBR": {"eps_growth_cy": "-0.52"}}, "BRBR") == -0.52
    assert _street_eps_growth({"BRBR": {"eps_growth_cy": ""}}, "BRBR") is None and _street_eps_growth(None, "X") is None


def test_screener_imports_everything_analyze_uses():
    # The 2026-10-23 windage branch called street_capped_growth() in analyze() without importing it;
    # no test reached analyze(), so the screen would have crashed on every name.
    import ruleone.screener as s
    for name in ("street_capped_growth", "is_lender", "LENDER_FLAG", "load_analysts", "sbc_flag", "sbc_share", "peak_test", "peak_rebase"):
        assert hasattr(s, name), name


def test_sbc_share_flag_and_after_sbc_prices():
    # METHOD.md proposal 2026-10-24: TTD, ADBE and INTU look cheap because OCF adds stock compensation back
    from ruleone.valuation import payback_price, sbc_flag, sbc_share, ten_cap_price
    assert sbc_share(30, 100) == 0.3 and sbc_share(None, 100) is None and sbc_share(5, -1) is None
    assert "30%" in sbc_flag(0.3) and sbc_flag(0.10) == "" and sbc_flag(None) == ""
    fcf_, sbc, sh = 800e6, 500e6, 100e6
    assert payback_price(fcf_ - sbc, sh, 0.1) < 0.4 * payback_price(fcf_, sh, 0.1)
    assert ten_cap_price(1000e6 - sbc, sh) == 50.0 and ten_cap_price(1000e6, sh) == 100.0


def test_sbc_concept_is_fetched():
    from ruleone.concepts import FLOW
    assert "ShareBasedCompensation" in FLOW["sbc"][1]


def test_total_debt_counts_convertibles_revolvers_and_funding_debt():
    # METHOD.md proposal 2026-10-24: SMCI showed $134M against $8.7B in the 10-K, OPFI $50M against $276.5M
    from ruleone.concepts import INSTANT
    from ruleone.metrics import total_debt, wonderful_markers
    assert "ConvertibleNotesPayableNoncurrent" in INSTANT["debt_convertible"][1]
    assert "SecuredDebt" in INSTANT["debt_secured"][1] and "LongTermLineOfCredit" in INSTANT["debt_revolver"][1]
    assert total_debt({"lt_debt": 134e6, "debt_convertible": 2.0e9, "debt_secured": 6.5e9}) == 8.5e9   # pieces beat the stub
    assert total_debt({"lt_debt": 50e6, "debt_revolver": 276.5e6}) == 276.5e6
    assert total_debt({"lt_debt": 100e6, "debt_current": 20e6}) == 120e6                              # unchanged for plain filers
    assert total_debt({"lt_debt": 100e6, "debt_current": 20e6, "debt_combined": 120e6, "debt_secured": 100e6}) == 120e6  # no double count
    assert total_debt({"equity": 5}) is None and total_debt({}) is None
    rows = {y: {"revenue": 1e9 + y, "ocf": 100e6, "capex": 0, "net_income": 50e6, "equity": 1e9, "lt_debt": 50e6,
                "debt_revolver": 600e6, "shares": 1e8, "op_income": 80e6} for y in range(2015, 2026)}
    ttm = {"revenue": 1e9, "ocf": 100e6, "capex": 0, "net_income": 50e6}
    assert wonderful_markers(rows, ttm, None, rows[2025])["low_debt"]["pass"] is False             # 6 years of FCF


def test_peak_earnings_rebases_sticker_on_average_eps():
    # METHOD.md proposal 2026-10-24: PGR TTM EPS $19.9 is 2.1x its five-year average, KNSL 1.7x; both were grown at 15%
    from ruleone.valuation import peak_earnings, peak_rebase, sticker_price
    hist = [6.0, 8.0, 9.5, 11.0, 12.3]                      # average 9.36
    ratio, avg = peak_earnings(19.9, hist)
    assert math.isclose(avg, 9.36) and 2.1 <= ratio <= 2.2
    g, eps, flag = peak_rebase(0.15, 19.9, ratio, avg)
    assert g == 0.10 and eps == avg and "peak earnings" in flag
    assert sticker_price(eps, g, 20.0)["sticker"] < 0.5 * sticker_price(19.9, 0.15, 20.0)["sticker"]
    assert peak_rebase(0.15, 11.0, 1.2, 9.36) == (0.15, 11.0, "")      # ordinary growth is left alone
    assert peak_rebase(0.15, 19.9, 1.5, avg)[2] == ""                  # exactly 1.5x is not "above"
    assert peak_earnings(5.0, [1.0, 2.0, 3.0]) == (None, None)         # under four years of history
    assert peak_earnings(-1.0, hist) == (None, None) and peak_earnings(5.0, [None, 1.0, 1.2, 1.1, 1.0])[0] is not None


def test_peak_rule_spares_steady_compounders_but_catches_spikes_and_insurers():
    # Real EPS histories (SEC, fiscal years to 2025/26) and TTM EPS, October 2026
    from ruleone.valuation import peak_test, trend_ratio
    msft = (19.15, [2.56, 3.25, 2.13, 5.06, 5.76, 8.05, 9.65, 9.68, 11.8, 13.64, 17.95])
    cost = (20.76, [5.33, 6.08, 7.09, 8.26, 9.02, 11.27, 13.14, 14.16, 16.56, 18.21, 20.76])
    smci = (3.26, [0.14, 0.13, 0.09, 0.14, 0.16, 0.21, 0.53, 1.14, 1.92, 1.68, 3.26])
    pgr = (19.93, [2.15, 1.76, 2.72, 4.42, 6.72, 9.66, 5.66, 1.18, 6.58, 14.4, 19.23])
    knsl = (22.95, [None, None, 1.16, 1.56, 2.86, 3.87, 6.62, 6.88, 13.22, 17.78, 21.65])
    assert peak_test(*msft)[0] > 1.5 and peak_test(*msft)[2] is False          # 1.5x the average is normal at 15% a year
    assert peak_test(*cost)[2] is False
    assert peak_test(*smci)[2] is True and trend_ratio(*smci) > 1.3            # an AI-server spike
    assert peak_test(*pgr, insurer=True)[2] is True and peak_test(*knsl, insurer=True)[2] is True
    assert peak_test(*knsl, insurer=False)[2] is False                         # not a spike by trend alone
    assert trend_ratio(5.0, [1.0, 2.0, 3.0]) is None                           # too little history
    nvda = (7.91, [0.033, -0.001, -0.003, 0.011, 0.024, 0.022, 0.018, 0.028, 0.027, 0.064, 0.121, 0.166, 0.113,
                   0.173, 0.385, 0.17, 1.19, 2.94, 4.9])                       # history back to 2007
    assert peak_test(*nvda)[2] is True                                         # only the last eleven years count


def test_float_financials_are_lenders_and_capped_at_street():
    """InvestED METHOD proposal 2026-10-31: ACGL/PGR/KNSL/AX show Payback and Ten Cap on float or deposits."""
    from ruleone.valuation import is_lender, street_cap_float
    assert is_lender("ACGL", "Fire, Marine & Casualty Insurance") and is_lender("PGR", "Surplus Lines Insurance")
    assert is_lender("JPM", "National Commercial Banks") and is_lender("AX", "Finance Services")
    assert not is_lender("AJG", "Insurance Agents, Brokers & Service")
    g, flag = street_cap_float(0.15, 0.039, "Fire, Marine & Casualty Insurance")
    assert g == 0.039 and "Street" in flag
    assert street_cap_float(0.03, 0.039, "Fire, Marine & Casualty Insurance") == (0.03, "")
    assert street_cap_float(0.15, 0.039, "Services-Prepackaged Software") == (0.15, "")
    assert street_cap_float(0.15, None, "Life Insurance") == (0.15, "")


def test_insurer_earnings_methods_and_agreement():
    """InvestED METHOD proposal 2026-11-28: earnings Ten Cap and Payback beside the n/a cash-flow ones."""
    from ruleone.valuation import earnings_methods, methods_agree
    em = earnings_methods(500e6, 10e6, 100e6, 0.04)          # NI $500M, 10M shares, $100M debt
    assert em["ten_cap_earnings"] == (5e9 - 100e6) / 10e6
    assert em["payback_earnings_flat"] == 8 * 50.0
    assert em["payback_earnings_rule"] > em["payback_earnings_flat"]
    assert earnings_methods(-1.0, 10e6, 0, 0.04)["ten_cap_earnings"] is None
    assert earnings_methods(500e6, 10e6, 0, None)["payback_earnings_rule"] is None
    assert methods_agree(300, 100, None, None, em["ten_cap_earnings"], em["payback_earnings_rule"]) == 2
    assert methods_agree(300, 100, None, None) == 0
