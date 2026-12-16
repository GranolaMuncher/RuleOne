from ruleone.rulers import price_flags


def test_price_flags_stale_price_and_double_update():
    # METHOD.md proposal 2026-12-13 (seven of twelve dossiers quoted a stale price)
    txt = ("## R · Radar\nThe price ($231) sits near. Price is $227.77. Revenue $5.2B, a $300 level.\n"
           "- **Update 2026-11-07:** a\n- **Update 2026-11-14:** b\n## Changelog\n- price $230 then\n")
    f = price_flags(txt, 227.77)
    assert len(f) == 2 and "$231.00" in f[0] and "2 dated Update" in f[1]
    assert price_flags("## E · Event\nNo price here.", None) == []
    assert price_flags("## E · Event\nStreet mean target $232.", 227.77) == []
