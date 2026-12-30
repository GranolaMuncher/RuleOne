from ruleone.rulers import price_flags


def test_price_flags_stale_price_and_double_update():
    # METHOD.md proposal 2026-12-13 (seven of twelve dossiers quoted a stale price)
    txt = ("## R · Radar\nThe price ($231) sits near. Price is $227.77. Revenue $5.2B, a $300 level.\n"
           "- **Update 2026-11-07:** a\n- **Update 2026-11-14:** b\n## Changelog\n- price $230 then\n")
    f = price_flags(txt, 227.77)
    assert len(f) == 2 and "$231.00" in f[0] and "2 dated Update" in f[1]
    assert price_flags("## E · Event\nNo price here.", None) == []
    assert price_flags("## E · Event\nStreet mean target $232.", 227.77) == []


def test_derived_flags_recompute_from_price():
    # METHOD.md proposal 2026-12-26 (DECK "15% above tranche 1" was 9%; "% off the high" and market cap went stale)
    from ruleone.rulers import derived_flags
    scr = dict(price="86.71", drawdown_52w="-0.2909", market_cap="11872593330")
    txt = ("Price is 15% above my first tranche. Drawdown 33% off the 52-week high. At an $11.2B market cap.\n"
           "- 2026-11-07: price 30% above tranche 1\n")
    f = derived_flags(txt, 86.71, [73, 60, 38], scr)
    assert len(f) == 3 and "15% above" in f[0] and "33% off" in f[1] and "$11.9B" in f[2]
    ok = "Price is 18.8% above tranche 1, 29% off the high, market cap $11.9B, 1.19x tranche 1."
    assert derived_flags(ok, 86.71, [73], scr) == []
    assert derived_flags(txt, None, [73], scr) == []
