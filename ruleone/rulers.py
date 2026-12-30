"""RULERS analyst: weekly living dossiers (Radar, Understand, Love, Event, Reduce basis, Story).

    python -m ruleone.rulers prepare [--tickers A,B]   # pick names + fact packs -> .work/rulers/inputs.json
    (Claude writes/updates research/rulers/<TICKER>.md per agents/rulers/PROMPT.md)
    python -m ruleone.rulers record                     # rebuild research/rulers/index.json from the dossiers

Python does the arithmetic (fresh screen numbers, ten-year history, a default tranche ladder) so the
analyst spends its effort on judgement: understanding, moat, management, event and story.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from .analysts import load as load_analysts
from .companyfacts import load_company
from .http import Fetcher
from .knowledge import lookup as invested_mentions
from .metrics import MARKER_LABELS, bvps, fcf, normalize_splits, owner_earnings, roic, wonderful_markers
from .normalize import normalize
from .screener import analyze
from .universe import load_universe

ROOT = Path(__file__).resolve().parent.parent
LISTS = ROOT / "lists" / "latest"
OUT = ROOT / "research" / "rulers"
WORK = ROOT / ".work" / "rulers"
RADAR = ROOT / "research" / "radar"
WATCHLIST = ROOT / "research" / "watchlist.txt"
MAX_NAMES = 12
VERDICTS = ("BUY", "ACCUMULATE", "WATCH", "AVOID", "TOO HARD")


# ---------------------------------------------------------------- tranche ladder
def tranche_plan(price: float | None, mos: float | None, payback: float | None, ten_cap: float | None,
                 sticker: float | None) -> dict | None:
    """Default Reduce-basis ladder: three equal dollar tranches set in advance (InvestED 199, 266, 352).

    Tranche 1 sits at the highest of the three Rule #1 buy prices (never above Sticker), the others step
    down through the remaining prices, keeping dry powder for a further fall (InvestED 314, 390).
    Tranche buying only: RuleOne excludes options."""
    levels = sorted({round(min(v, sticker) if sticker else v, 2) for v in (ten_cap, payback, mos) if v and v > 0},
                    reverse=True)
    if not levels:
        return None
    top = levels[0]
    if len(levels) >= 3:
        steps = levels[:3]
    elif len(levels) == 2:
        steps = [levels[0], levels[1], round(levels[1] * 0.85, 2)]
    else:
        steps = [top, round(top * 0.85, 2), round(top * 0.7, 2)]
    plan = {"tranches": [{"n": i + 1, "price": p, "size": "1/3 of the intended position (in dollars)"}
                         for i, p in enumerate(steps)],
            "stop_buying_above": top, "trim_above": round(sticker, 2) if sticker else None,
            # Triangulate (InvestED 071, 280): a lowest level under half the highest means the methods disagree.
            "methods_spread": round(levels[-1] / top, 3), "methods_disagree": levels[-1] < 0.5 * top}
    if price is not None:
        plan["price_vs_tranche1"] = round(price / top - 1, 4)
        plan["tranches_triggered"] = sum(1 for p in steps if price <= p)
    return plan


# ---------------------------------------------------------------- scope
def _f(v):
    try:
        return float(v) if v not in (None, "") else None
    except ValueError:
        return None


def read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open() as fh:
        return list(csv.DictReader(fh))


def pick_names(candidates: list[dict], radar_hist: dict, watchlist: list[str], existing: dict[str, str],
               today: date, forced: list[str] | None = None, limit: int = MAX_NAMES) -> list[tuple[str, str]]:
    """[(ticker, reason)]: forced names, your watchlist, buy-range leaders, fresh Radar events, then
    stale dossiers due a refresh. Micro-caps only when tier A (as the scout did)."""
    out: dict[str, str] = {}
    for t in forced or []:
        out.setdefault(t, "requested")
    for t in watchlist:
        out.setdefault(t, "on research/watchlist.txt")
    ranked = sorted((r for r in candidates if r.get("status") in ("BUY", "BUY*")
                     and ("micro-cap" not in (r.get("flags") or "") or r.get("tier") == "A")),
                    key=lambda r: -(_f(r.get("rank_score")) or 0))
    for r in ranked[:10]:
        out.setdefault(r["ticker"], f"buy range ({r['status']}, tier {r['tier']}, rank {r.get('rank_score')})")
    cutoff = (today - timedelta(days=7)).isoformat()
    for t, items in radar_hist.items():
        if any(it.get("verdict") in ("EVENT", "PROBLEM") and (it.get("date") or "") >= cutoff for it in items):
            out.setdefault(t, f"Radar {items[0]['verdict']} {items[0]['date']}")
    for t in sorted(existing, key=lambda t: existing[t]):          # stalest dossier first
        out.setdefault(t, f"existing dossier (updated {existing[t] or 'never'}): refresh")
    return list(out.items())[:limit]


# ---------------------------------------------------------------- fact pack
def history(annual: dict) -> list[dict]:
    rows = []
    for y in sorted(normalize_splits(annual))[-11:]:
        r = annual[y]
        rows.append({"fy": y, "revenue": r.get("revenue"), "net_income": r.get("net_income"), "eps": r.get("eps"),
                     "bvps": bvps(r), "ocf": r.get("ocf"), "fcf": fcf(r), "owner_earnings": owner_earnings(r),
                     "roic": roic(r), "lt_debt": r.get("lt_debt"), "shares": r.get("shares")})
    return rows


def _round(v):
    if isinstance(v, float):
        return round(v, 4) if abs(v) < 1000 else round(v)
    if isinstance(v, dict):
        return {k: _round(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_round(x) for x in v]
    return v


def street_pack(ticker: str) -> dict | None:
    """Analyst consensus from lists/latest/analysts.csv plus the target's path from research/analysts/history.json."""
    row = load_analysts().get(ticker)
    if not row:
        return None
    hp = ROOT / "research" / "analysts" / "history.json"
    hist = json.loads(hp.read_text()).get(ticker, []) if hp.exists() else []
    keep = ("as_of", "target_low", "target_mean", "target_median", "target_high", "n_analysts", "rec_mean", "rec_key",
            "strong_buy", "buy", "hold", "sell", "strong_sell", "eps_growth_cy", "eps_growth_ny", "upside_mean",
            "mean_vs_sticker", "revision_30d", "street_signal", "recent_actions")
    return {**{k: (_f(row[k]) if k not in ("as_of", "rec_key", "street_signal", "recent_actions") else row[k]) for k in keep},
            "target_history": hist[-8:]}


def fact_pack(fetcher: Fetcher, listing, today: date, radar_hist: dict, gurus: dict, snaps: list[dict]) -> dict | None:
    rec = analyze(fetcher, listing, None, today, with_events=True, street=load_analysts())
    if not rec:
        return None
    cf = load_company(fetcher, listing.cik)
    nz = normalize(fetcher, listing, cf, today) if cf else None
    t = listing.ticker
    markers = wonderful_markers(cf["annual"], cf["ttm"], nz["debt"] if nz else None, cf.get("latest")) if cf else {}
    review = json.loads((ROOT / "research" / "reviews" / "latest.json").read_text()) \
        if (ROOT / "research" / "reviews" / "latest.json").exists() else {}
    dossier = OUT / f"{t}.md"
    cfg = ROOT / "reports" / "config" / f"{t}.json"
    model = ROOT / "reports" / "model" / f"{t}.md"
    return _round({
        "ticker": t, "cik": listing.cik,
        "screen": {k: rec.get(k) for k in (
            "name", "exchange", "sector", "status", "tier", "price", "price_date", "market_cap", "sticker", "mos_price",
            "payback_price", "ten_cap_price", "methods_agree", "price_to_sticker", "windage_growth", "future_pe",
            "hist_pe_median", "pe_ttm", "eps_ttm", "fcf_ttm", "owner_earnings_ttm", "net_debt", "cash_conversion",
            "debt", "debt_years_total", "big5_score", "big5_tests", "roic10", "roic5", "roic1", "sales_g10", "sales_g5",
            "eps_g10", "eps_g5", "bvps_g10", "bvps_g5", "ocf_g10", "ocf_g5", "drawdown_52w", "events",
            "next_report_est", "flags", "rank_score", "marker_score")},
        "history_usd": history(nz["annual_usd"]) if nz else [],
        "tranche_plan": tranche_plan(rec["price"], rec.get("mos_price"), rec.get("payback_price"),
                                     rec.get("ten_cap_price"), rec.get("sticker")),
        "markers": {k: {**v, "label": MARKER_LABELS[k]} for k, v in markers.items()},
        "street": street_pack(t),                          # sell-side consensus: a lead and a ceiling, never value
        "invested_episodes": invested_mentions(t, 8),      # what Phil and Danielle said about this company
        "last_review": next((r for r in review.get("reviews", []) if r.get("ticker") == t), None),
        "radar": radar_hist.get(t, [])[:6],
        "gurus": gurus.get("by_ticker", {}).get(t, []),
        "screen_history": snaps,
        "dossier": str(dossier.relative_to(ROOT)), "dossier_exists": dossier.exists(),
        "deepdive_config": str(cfg.relative_to(ROOT)) if cfg.exists() else None,
        "deepdive_model": str(model.relative_to(ROOT)) if model.exists() else None,
        "sec_filings": f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={listing.cik}&type=10-K",
    })


def prepare(fetcher: Fetcher, today: date, forced: list[str] | None = None, limit: int = MAX_NAMES, log=print) -> dict:
    candidates = read_csv(LISTS / "all_candidates.csv")
    radar_hist = json.loads((RADAR / "history.json").read_text()) if (RADAR / "history.json").exists() else {}
    gurus = json.loads((LISTS / "gurus.json").read_text()) if (LISTS / "gurus.json").exists() else {}
    watch = [l.strip().upper() for l in WATCHLIST.read_text().splitlines()
             if l.strip() and not l.startswith("#")] if WATCHLIST.exists() else []
    existing = {p.stem: parse_front(p.read_text()).get("updated", "") for p in OUT.glob("*.md")} if OUT.exists() else {}
    picks = pick_names(candidates, radar_hist, watch, existing, today, forced, limit)
    snapshots = read_csv(ROOT / "lists" / "history.csv")
    uni = load_universe(fetcher)
    by_ticker = {l.ticker: l for l in (uni.values() if isinstance(uni, dict) else uni)}
    packs = []
    for t, why in picks:
        listing = by_ticker.get(t)
        if not listing:
            log(f"[rulers] {t}: not an NYSE/Nasdaq listing, skipped")
            continue
        snaps = [{k: s[k] for k in ("run_date", "status", "price", "sticker", "mos_price")}
                 for s in snapshots if s.get("ticker") == t][-8:]
        pack = fact_pack(fetcher, listing, today, radar_hist, gurus, snaps)
        if pack:
            pack["why_selected"] = why
            packs.append(pack)
            log(f"[rulers] {t}: {why}")
    payload = {"date": today.isoformat(), "names": packs,
               "screen_counts": {s: sum(1 for r in candidates if r.get("status") == s) for s in ("BUY", "BUY*", "ON DECK")}}
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "inputs.json").write_text(json.dumps(payload, indent=1, default=str))
    return payload


# ---------------------------------------------------------------- index
def parse_front(text: str) -> dict:
    m = re.match(r"^---\n(.*?)\n---", text, re.S)
    meta: dict = {}
    if not m:
        return meta
    for line in m.group(1).splitlines():
        kv = re.match(r"^(\w+):\s*(.*)$", line)
        if not kv:
            continue
        v = kv.group(2).strip().strip('"')
        if v.startswith("["):
            meta[kv.group(1)] = [x.strip().strip('"') for x in v[1:-1].split(",") if x.strip()]
        else:
            meta[kv.group(1)] = v
    return meta


def marker_gaps(text: str) -> list[str]:
    """Markers (MARKERS.md keys) with no per-marker line in a dossier: a line with the key (backticked or not)
    and a ✔ / ✘ / ? mark, e.g. "- ✔ roic_consistent: ..."."""
    lines = text.splitlines()
    return [k for k in MARKER_LABELS
            if not any(re.search(rf"[✔✘?]\s*\**`?{re.escape(k)}(?![\w])", ln) for ln in lines)]


def street_growth_values(text: str) -> list[float]:
    """The first percentage after "EPS growth" on each line that mentions it (the this-year figure)."""
    out = []
    for ln in text.splitlines():
        m = re.search(r"EPS growth[^0-9+\-−\n]{0,30}([+\-−]?\d+(?:\.\d+)?)\s*%", ln, re.I)
        if m:
            out.append(float(m.group(1).replace("−", "-")))
    return out


def tranche_flags(text: str, entry: list[float], screen: dict | None) -> list[str]:
    """METHOD.md proposal 2026-11-21: flag a tranche 1 above the rule Sticker (the screen Sticker is the lower of
    history and Street EPS growth) when fewer than two cash methods sit at or above it, and Street EPS growth
    figures that differ between sections of one dossier."""
    flags = []
    scr = screen or {}
    t1, sticker = (entry[0] if entry else None), _f(scr.get("sticker"))
    if t1 and sticker and t1 > sticker + 0.005:
        methods = [_f(scr.get(k + "_sbc")) or _f(scr.get(k)) for k in ("payback_price", "ten_cap_price")]
        n = sum(1 for m in methods if m is not None and m >= t1)
        if n < 2:
            flags.append(f"tranche 1 ${t1:,.2f} is above the rule Sticker ${sticker:,.2f} with {n} of 2 cash methods at or above it")
    g = street_growth_values(text)
    if g and max(g) - min(g) > 0.5:
        flags.append("Street EPS growth differs between sections: " + ", ".join(f"{x:+g}%" for x in g))
    return flags


PRICE_SECTIONS = ("radar", "street", "event", "reduce")


def price_flags(text: str, price: float | None) -> list[str]:
    """METHOD.md proposal 2026-12-13: flag a `$` figure within 15% of the current price that is not the current price
    (quoted in the Radar, Street, Event or Reduce sections, never the Changelog), and more than one dated Update block
    in Radar. Scaled figures (M, B, K, %, x) and figures after the word "target" are not prices of the stock."""
    flags, seen, updates, sec = [], set(), 0, ""
    for ln in text.splitlines():
        if ln.startswith("## "):
            sec = ln[3:].lower()
            continue
        if not any(k in sec for k in PRICE_SECTIONS):
            continue
        if "radar" in sec and re.match(r"\s*[-*]\s*\**Update \d{4}-\d{2}-\d{2}", ln):
            updates += 1
        if not price:
            continue
        for m in re.finditer(r"\$\s?(\d[\d,]*(?:\.\d+)?)(?![\d.]*\s?(?:[MBKTmbkt]\b|%|x\b|million|billion))", ln):
            v = float(m.group(1).replace(",", ""))
            if abs(v - price) <= 0.005 * price or abs(v - price) > 0.15 * price or v in seen:
                continue
            if re.search(r"target[^$]{0,30}$", ln[:m.start()], re.I):
                continue
            seen.add(v)
            flags.append(f"{sec[:12].strip()} section quotes ${v:,.2f}, within 15% of the current price ${price:,.2f}")
    if updates > 1:
        flags.append(f"Radar has {updates} dated Update blocks")
    return flags


_NUM = r"(\d+(?:\.\d+)?)"
_T1 = r"(?:my\s+|the\s+)?(?:first\s+tranche|tranche\s*1)"


def derived_flags(text: str, price: float | None, entry: list[float], screen: dict | None) -> list[str]:
    """METHOD.md proposal 2026-12-26: recompute the ratios a dossier states from `price_at_update` and flag any that
    differ by more than 1 point (0.02x for multiples, 2% for market cap): "N% above/below tranche 1", "x tranche 1",
    "N% off the high" (high from the screen's price and 52-week drawdown) and "market cap $X B"."""
    if not price:
        return []
    flags, scr = [], screen or {}

    def check(label: str, claimed: float, actual: float, tol: float, unit: str = "%") -> None:
        if abs(claimed - actual) > tol:
            flags.append(f'"{label}" says {claimed:g}{unit}, but price_at_update gives {actual:.1f}{unit}')

    t1 = entry[0] if entry else None
    s_price, dd, cap = _f(scr.get("price")), _f(scr.get("drawdown_52w")), _f(scr.get("market_cap"))
    high = s_price / (1 + dd) if s_price and dd is not None and dd > -1 else None
    for ln in text.splitlines():
        if ln.startswith("- 20") or ln.startswith("## Changelog"):
            continue  # changelog entries describe an earlier price
        if t1:
            for m in re.finditer(_NUM + r"\s*%\s*(above|below)\s+" + _T1, ln, re.I):
                a = (price / t1 - 1) * 100
                check(m.group(0), float(m.group(1)) * (1 if m.group(2).lower() == "above" else -1), a, 1.0)
            for m in re.finditer(_NUM + r"\s*[x×]\s*" + _T1, ln, re.I):
                check(m.group(0), float(m.group(1)), price / t1, 0.02, "x")
        if high:
            for m in re.finditer(_NUM + r"\s*%\s*(?:off|below)\s+(?:the\s+|its\s+)?(?:52-week\s+|\d+-week\s+)?high", ln, re.I):
                check(m.group(0), float(m.group(1)), (1 - price / high) * 100, 1.0)
        if cap and s_price:
            for m in re.finditer(r"market cap[^$\n]{0,25}\$" + _NUM + r"\s?B|\$" + _NUM + r"\s?B\s+market cap", ln, re.I):
                want = cap * price / s_price / 1e9
                if abs(float(m.group(1) or m.group(2)) - want) > 0.02 * want:
                    flags.append(f'"{m.group(0)}" differs from ${want:.1f}B at price_at_update')
    return list(dict.fromkeys(flags))


def record() -> int:
    """Index every dossier's front matter (the site and Holdings read research/rulers/index.json)."""
    rows = []
    csv_path = LISTS / "all_candidates.csv"
    screen = {r["ticker"]: r for r in read_csv(csv_path)} if csv_path.exists() else {}
    for p in sorted(OUT.glob("*.md")) if OUT.exists() else []:
        meta = parse_front(p.read_text())
        if not meta.get("ticker"):
            continue
        num = lambda v: _f(v) if isinstance(v, str) else None
        rows.append({"ticker": meta["ticker"], "name": meta.get("name", ""),
                     "verdict": meta.get("verdict", "").upper(), "confidence": num(meta.get("confidence")),
                     "entry": [x for x in (num(e) for e in meta.get("entry", [])) if x is not None],
                     "trim": num(meta.get("trim")), "updated": meta.get("updated", ""),
                     "price_at_update": num(meta.get("price_at_update")), "summary": meta.get("summary", ""),
                     "markers_missing": marker_gaps(p.read_text()),
                     "tranche_flags": tranche_flags(p.read_text(), [x for x in (num(e) for e in meta.get("entry", [])) if x is not None],
                                                    screen.get(meta["ticker"]))
                     + price_flags(p.read_text(), num(meta.get("price_at_update")))
                     + derived_flags(p.read_text(), num(meta.get("price_at_update")),
                                     [x for x in (num(e) for e in meta.get("entry", [])) if x is not None],
                                     screen.get(meta["ticker"]))})
    rows.sort(key=lambda r: (VERDICTS.index(r["verdict"]) if r["verdict"] in VERDICTS else 9, r["ticker"]))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "index.json").write_text(json.dumps(rows, indent=1) + "\n")
    return len(rows)


# ---------------------------------------------------------------- shards and memo
SHARD_SIZE = 3


def split(size: int = SHARD_SIZE) -> list[str]:
    """Split .work/rulers/inputs.json into shards of `size` names (one Claude job each, run in parallel)."""
    plan = json.loads((WORK / "inputs.json").read_text())
    names = plan["names"]
    chunks = [names[i:i + size] for i in range(0, len(names), size)]
    out = WORK / "shards"
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.json"):
        old.unlink()
    ids = []
    for i, chunk in enumerate(chunks):
        sid = f"s{i:02d}"
        (out / f"{sid}.json").write_text(json.dumps({**plan, "names": chunk, "shard": sid, "shards": len(chunks)},
                                                    indent=1, default=str))
        ids.append(sid)
    return ids


def memo(today: date) -> Path:
    """Assemble reports/weekly/<date>_rulers.md from the index and each shard's notes (.work/rulers/memos/*.md)."""
    plan = json.loads((WORK / "inputs.json").read_text()) if (WORK / "inputs.json").exists() else {"names": []}
    idx = {d["ticker"]: d for d in json.loads((OUT / "index.json").read_text())} if (OUT / "index.json").exists() else {}
    packs = {p["ticker"]: p for p in plan["names"]}
    done = [t for t in packs if idx.get(t, {}).get("updated") == today.isoformat()]
    missed = [t for t in packs if t not in done]
    money = lambda v: f"${v:,.2f}" if isinstance(v, (int, float)) else "–"
    conf = lambda v: f"{v:g}" if isinstance(v, (int, float)) else "–"
    lines = [f"# RULERS weekly memo · {today.isoformat()}", "",
             "Research for one investor's own use. **Not investment advice.**", "",
             f"## Scope this run",
             f"{len(packs)} names queued, {len(done)} dossiers updated"
             + (f"; not updated (first in line next run): {', '.join(missed)}." if missed else "."), "",
             "## Verdicts", "| Ticker | Verdict | Conf. | Price | Tranche 1 | Methods agree | Bottom line |", "|---|---|---|---|---|---|---|"]
    for t in done:
        d, sc = idx[t], packs[t].get("screen", {})
        lines.append(f"| [{t}](../../research/rulers/{t}.md) | {d['verdict']} | {conf(d.get('confidence'))}/5 | "
                     f"{money(d.get('price_at_update'))} | {money((d.get('entry') or [None])[0])} | "
                     f"{sc.get('methods_agree', '–')} | {d.get('summary', '')} |")
    gaps = {t: idx[t].get("markers_missing") for t in done if idx[t].get("markers_missing")}
    if gaps:
        lines += ["", "## Dossiers missing per-marker lines (METHOD: one line per marker)"]
        lines += [f"- {t}: {', '.join(g)}" for t, g in gaps.items()]
    notes = sorted((WORK / "memos").glob("*.md")) if (WORK / "memos").exists() else []
    if notes:
        lines += ["", "## Notes by name"]
        for n in notes:
            lines += ["", n.read_text().strip()]
    path = ROOT / "reports" / "weekly" / f"{today.isoformat()}_rulers.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n")
    return path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["prepare", "split", "record", "memo"])
    ap.add_argument("--size", type=int, default=SHARD_SIZE)
    ap.add_argument("--tickers", default="", help="comma list to analyse first")
    ap.add_argument("--limit", type=int, default=MAX_NAMES)
    args = ap.parse_args()
    today = datetime.now(timezone.utc).date()
    if args.cmd == "prepare":
        forced = [t.strip().upper() for t in args.tickers.split(",") if t.strip()]
        p = prepare(Fetcher(ROOT / ".cache"), today, forced, args.limit)
        print(f"prepared {len(p['names'])} dossier(s)")
    elif args.cmd == "split":
        print(json.dumps(split(args.size)))
    elif args.cmd == "memo":
        print(f"wrote {memo(today).relative_to(ROOT)}")
    else:
        print(f"indexed {record()} dossier(s)")


if __name__ == "__main__":
    main()
