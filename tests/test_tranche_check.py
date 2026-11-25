from datetime import date

from ruleone.editor import conflicts
from ruleone.rulers import tranche_flags


def test_tranche_flags_above_rule_sticker_and_street_growth_mismatch():
    # METHOD.md proposal 2026-11-21 (PGR $110 vs $95, NMIH $24 vs $19.8)
    scr = {"sticker": "95", "payback_price": "343", "ten_cap_price": "80", "ten_cap_price_sbc": "75"}
    f = tranche_flags("", [110.0, 95.0], scr)
    assert len(f) == 1 and "above the rule Sticker" in f[0] and "1 of 2" in f[0]
    assert tranche_flags("", [90.0], scr) == []
    assert tranche_flags("", [110.0], dict(scr, ten_cap_price_sbc="150")) == []
    assert tranche_flags("", [], scr) == [] and tranche_flags("", [110.0], None) == []
    txt = "Street: EPS growth +7.4% this year, +3.9% next.\nStreet EPS growth of 4.0% this year."
    assert "differs" in tranche_flags(txt, [], None)[0]
    assert tranche_flags("EPS growth +7.4% this year\nEPS growth +7.4%", [], None) == []


def test_editor_surfaces_dossier_tranche_flags():
    d = [dict(ticker="PGR", verdict="WATCH", entry=[110], updated="2026-10-09", tranche_flags=["tranche 1 above Sticker"])]
    out = conflicts(d, {}, {}, date(2026, 10, 10))
    assert [(c["kind"], c["detail"]) for c in out] == [("dossier tranche check", "tranche 1 above Sticker")]
