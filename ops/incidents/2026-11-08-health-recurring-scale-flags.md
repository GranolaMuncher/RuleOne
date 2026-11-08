---
date: 2026-11-08
mode: health
status: no-action
workflow: weekly.yml
branch: -
---
# Health 2026-11-08: ATHS, CHR and LX flags are structural rows, all tier C, no code fix

**What happened.** The report lists `share_scale_suspect` (ATHS, CHR recurring; WHLR new) and `ten_cap_over_20x_price` (LX recurring; NXTT new). `actionlint` is clean, every site page returns 200, the build uses 32% of Cloudflare's file limit, and all workflows succeeded.

**Root cause.** No code bug. I checked each row in `lists/latest/universe.csv`:
- ATHS: price $23.35 but market cap $4.76 M against revenue $25.7 B and positive net income. This ticker looks like a depositary share of Athene preferred stock, not the common stock (my inference from the price and the market cap, not confirmed), so the share count does not describe the business. The row is `NO STICKER`, tier C. It escapes the loss-maker suppression because net income is positive.
- CHR: market cap $1.28 M against $148.8 M revenue, price down 87% over the year, micro-cap, `NO STICKER`, tier C.
- LX: price $0.66, down 85% over the year, Ten Cap $20.26 (OCF per share against a collapsed price), tier C, `BELOW MOS`. I could not check the price feed offline. If the price looks wrong to the owner, that is a data-source issue.
- WHLR (new): a x15 reverse split is already flagged and adjusted, price down 100%, `NO STICKER`.
- NXTT (new): micro-cap, price down 99.7%, `non-US filer` flag already shown, tier C.

None can reach BUY.

**Fix.** None, and no branch. No code changed, so pytest and the site build were not rerun.

**Open item.** Several `engineer/*` branches are still unmerged, including `engineer/2026-10-18-sane-shares-ni-scale`.

**Owner action.** Merge the pending `engineer/*` branches if you agree with them. Optionally say if you want `share_scale_suspect` and `ten_cap_over_20x_price` suppressed for tier C rows.
