"""Build the one-page overview (docs/overview.pdf, docs/overview.png).

Re-runs `scripts/run_valuation.py --offline` on the committed snapshots and reads the method
ranges from its output; the DCF grid and peer multiples are recomputed with the same
functions and inputs the runner uses. No network access is needed.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import re
import sys
from pathlib import Path

from _page import BLUE, INK, INK2, M, ORANGE, Page, label_bars

ROOT = Path(__file__).resolve().parents[1]
REPO_URL = "github.com/narasimhamungi/dcf-comps-valuation"


def runner():
    sys.path.insert(0, str(ROOT / "src"))
    spec = importlib.util.spec_from_file_location("run_valuation", ROOT / "scripts" / "run_valuation.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def offline_output(rv) -> str:
    buf = io.StringIO()
    argv, sys.argv = sys.argv, ["run_valuation.py", "--offline"]
    try:
        with contextlib.redirect_stdout(buf):
            rv.main()
    finally:
        sys.argv = argv
    return buf.getvalue()


def main() -> None:
    import os
    os.chdir(ROOT)
    rv = runner()
    out = offline_output(rv)
    from valuationlab.comps import build_peer_multiple
    from valuationlab.dcf import MarketData, sensitivity_grid
    from valuationlab.marketdata import get_market_data

    ranges = {m: tuple(float(v) for v in g) for m, *g in re.findall(
        r"^(DCF|Trading comparables|Precedent transactions): ([\d.]+) - ([\d.]+) \(mid ([\d.]+)\)", out, re.M)}
    tv_share = int(re.search(r"terminal value is (\d+)% of enterprise value", out).group(1))
    disq = len(re.findall(r"^  x ", out, re.M))
    sotp_price = [float(v) for v in re.search(r"Implied price: ([\d.]+) - ([\d.]+) \(mid ([\d.]+)\)", out).groups()]
    fit_share = int(re.search(r"Only (\d+)% of revenue is valued against a fit peer set", out).group(1))
    med = re.search(r"MedTech: revenue ([\d,]+)\n.*\n.*\n\s+implied EV: ([\d,]+) - ([\d,]+)", out)
    med_rev, med_lo, med_hi = (float(v.replace(",", "")) / 1e9 for v in med.groups())

    subj = rv.load_financial_snapshot("JNJ")
    base = subj["table"][subj["base_year"]]
    mkt = get_market_data("JNJ", rv.MARKET_SNAPSHOT, prefer_live=False)
    price = mkt.share_price
    dm = MarketData(share_price=mkt.share_price, shares_outstanding=mkt.shares_outstanding, beta=rv.CAPM.beta,
                    risk_free_rate=rv.CAPM.risk_free_rate, equity_risk_premium=rv.CAPM.equity_risk_premium,
                    as_of=mkt.as_of)
    grid = sensitivity_grid(base, subj["forecast"], dm, base.get("_interest_rate"), base.get("_tax_rate"),
                            rv.WACC_RANGE, rv.GROWTH_RANGE)

    def multiples(peers):
        res = []
        for pe in peers:
            d = rv.load_financial_snapshot(pe["ticker"])
            pm = get_market_data(pe["ticker"], rv.MARKET_SNAPSHOT, prefer_live=False)
            res.append(build_peer_multiple(pe["ticker"], pe["name"], d["base_year"], d["table"][d["base_year"]], pm))
        return res
    pharma, medtech = multiples(rv.PHARMA_PEERS), multiples(rv.MEDTECH_PEERS)

    p = Page("DCF, trading comps and precedents for Johnson & Johnson",
             "Three valuation methods and a segment sum-of-the-parts, all built on the same SEC-derived financials. "
             "Instead of averaging the methods, each is tested for whether it is fit to anchor a conclusion. "
             "For J&J none is, and the page shows why.")
    y = p.flow(["SEC financials\n(9 filers)", "DCF: CAPM WACC,\n5y forecast", "Comps: EV/EBITDA,\n4 pharma peers",
                "Precedents:\n2 sourced deals", "Divergence +\nanchor tests", "Sum-of-the-parts\nby segment"],
               p.y0 + 2)
    y = p.tiles([(f"${price:,.2f}", f"J&J share price,\n{mkt.as_of}"),
                 (f"{3 - disq} of 3", "methods fit to anchor\na conclusion"),
                 (f"{tv_share}%", "of DCF enterprise value\nis terminal value"),
                 (f"{fit_share}%", "of revenue valued against\na peer set that is fit")], y + 5)

    # Football field
    ax = p.chart(M + 30, y + 12, 152, 38, "Implied value per share, $", grid="x")
    rows = [("DCF", "DCF"), ("Trading comps", "Trading comparables"), ("Precedents", "Precedent transactions")]
    rows.append(("SOTP (revenue\nmultiples)", None))
    for i, (lab, key) in enumerate(rows):
        lo, hi, mid = ranges[key] if key else (sotp_price[0], sotp_price[1], sotp_price[2])
        ax.barh(i, hi - lo, left=lo, height=0.5, color=BLUE)
        ax.plot([mid, mid], [i - 0.25, i + 0.25], color=INK, lw=1.4)
        ax.text(lo - 4, i, f"{lo:,.0f}", ha="right", va="center", fontsize=6.2)
        ax.text(hi + 4, i, f"{hi:,.0f}", ha="left", va="center", fontsize=6.2)
    ax.axvline(price, color=ORANGE, lw=1.2)
    ax.text(price + 3, -0.65, f"market price {price:,.2f}", color=ORANGE, ha="left", fontsize=6.2)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows], fontsize=6.5)
    ax.set_ylim(len(rows) - 0.4, -0.9)
    ax.set_xlim(0, max(r[1] for r in ranges.values()) * 1.1)
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)

    # DCF grid
    y2 = y + 12 + 38 + 16
    p.heading("DCF price by WACC and terminal growth, $", M, y2 - 6, size=8)
    gx = p.chart(M + 12, y2, 70, 40, grid=None)
    ws, gs = rv.WACC_RANGE, rv.GROWTH_RANGE
    vals = [[grid[(w, g)] for g in gs] for w in ws]
    gx.imshow(vals, cmap="Blues", aspect="auto", vmin=min(map(min, vals)) * 0.6)
    for i in range(len(ws)):
        for j in range(len(gs)):
            v = vals[i][j]
            gx.text(j, i, f"{v:,.0f}", ha="center", va="center", fontsize=6.3,
                    color="white" if v > sum(map(sum, vals)) / (len(ws) * len(gs)) else INK,
                    weight="bold" if abs(v - price) < 15 else "normal")
    gx.set_xticks(range(len(gs)), [f"g {g:.1%}" for g in gs], fontsize=6.2)
    gx.set_yticks(range(len(ws)), [f"WACC {w:.1%}" for w in ws], fontsize=6.2)
    for sp in gx.spines.values():
        sp.set_visible(False)
    gx.tick_params(length=0)
    gx.text(0, 1.04, f"bold: within $15 of the {price:,.2f} market price", transform=gx.transAxes, fontsize=5.8,
            color=INK2)

    # Peer multiples, pharma vs medtech
    mx = p.chart(M + 122, y2, 60, 40, "EV/Revenue by peer, x", grid="x")
    peers = [(m.ticker, m.ev_revenue, ORANGE) for m in sorted(pharma, key=lambda m: m.ev_revenue)]
    peers += [(m.ticker, m.ev_revenue, BLUE) for m in sorted(medtech, key=lambda m: m.ev_revenue)]
    bars = mx.barh(range(len(peers)), [v for _, v, _ in peers], color=[c for *_, c in peers], height=0.6)
    label_bars(mx, bars, fmt="{:.1f}", horizontal=True, size=6)
    mx.set_yticks(range(len(peers)), [t for t, *_ in peers], fontsize=6.2)
    mx.set_ylim(len(peers) - 0.4, -0.6)
    mx.set_xlim(0, max(v for _, v, _ in peers) * 1.25)
    mx.tick_params(axis="y", length=0)
    for grp, col, lab, yy in ((pharma, ORANGE, "pharma", 1.5), (medtech, BLUE, "medtech", 5.5)):
        xs = [m.ev_revenue for m in grp]
        mx.text(max(v for _, v, _ in peers) * 1.24, yy, f"{lab}\nspread {max(xs) / min(xs):.1f}x",
                ha="right", va="center", fontsize=6, color=col)

    y3 = y2 + 40 + 10
    p.heading("Why each method is disqualified", M, y3)
    reasons = re.findall(r"^  x (.+?): (.+?)\n\s+measured: (.+)$", out, re.M)
    y3 = p.table(M, y3 + 5, [("Method", 0, "l"), ("Measured", 38, "l"), ("Disqualifies above", 112, "l")],
                 [[m, meas.split(" (")[0], meas.split(" (")[1].rstrip(")").replace("threshold ", "") if " (" in meas else ""]
                  for m, _, meas in reasons], row_h=5, size=6.5)
    y3 = p.bullets([
        f"The MedTech segment clears every test on its own: ${med_rev:,.1f}bn of revenue values at "
        f"${med_lo:,.0f}-{med_hi:,.0f}bn EV against four medtech peers. The pharma leg does not, so the "
        "sum-of-the-parts is reported as a span, not a price.",
        "Two sourced pharma deals (Actelion, Celgene) price 2.6x apart on the same J&J financials, so there is "
        "no single precedent multiple; a test stops a third deal from averaging that away.",
    ], y3 + 3, width=128, size=7)
    p.footer(f"Re-run of scripts/run_valuation.py --offline on the committed snapshots (financials from SEC EDGAR "
             f"via Trellis, market data {mkt.as_of}). CAPM inputs as stated in the runner. Built by "
             f"scripts/build_overview.py. {REPO_URL}", y3 + 1)
    p.save(ROOT / "docs")


if __name__ == "__main__":
    main()
