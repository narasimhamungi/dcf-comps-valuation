# DCF, trading comps and precedents for Johnson & Johnson

[![CI](https://github.com/narasimhamungi/dcf-comps-valuation/actions/workflows/ci.yml/badge.svg)](https://github.com/narasimhamungi/dcf-comps-valuation/actions/workflows/ci.yml)

Runs a DCF, trading comparables, precedent transactions and a segment sum-of-the-parts on Johnson & Johnson from the same SEC-derived financials, then tests each method for whether it is fit to anchor a conclusion instead of averaging them into one number. On the committed FY2025 data none of the three is: the DCF is 82% terminal value, the pharma peers span 3.0x on EV/EBITDA, and the two sourced precedents sit 2.6x apart. The MedTech segment, valued against its own peers, is the one part that holds up.

Financial statements and the five-year forecast come from [sec-three-statement-model](https://github.com/narasimhamungi/sec-three-statement-model) (SEC EDGAR XBRL), installed as a package. The Python package here is `valuationlab`.

[![One-page overview](docs/overview.png)](docs/overview.pdf)

## What it found

**A single peer set cannot value Johnson & Johnson.** Measured on identical methodology
against the same subject company, both sets at four peers:

| Peer set | EV/Revenue spread | EV/EBITDA spread |
|---|---|---|
| Pharma (PFE, MRK, ABBV, BMY) | 2.5x | 3.0x |
| MedTech (MDT, BDX, SYK, BSX) | **1.5x** | 1.4x |

With equal sample sizes, pharma multiples are too dispersed for a median to value a
segment and MedTech's are not. The sum-of-the-parts module therefore reports fitness per
segment instead of one blended number.

### Does adding peers settle it?

Adding Eli Lilly and Amgen widens the pharma spread from 2.5x to 4.7x, but that comparison
cannot tell economic dispersion from small-sample noise. **A min/max spread is monotonic in
sample size**, the minimum can only fall and the maximum can only rise, so it widens
whatever you add, including draws from a single tight distribution. Simulated from one
lognormal with no change in the underlying distribution, mean min/max spread runs about
1.7x at four peers, 1.9x at six and 2.2x at ten. A wider spread at six peers is consistent
with heterogeneity and equally consistent with its opposite.

Re-measured on scale-free statistics that can move in either direction, the result is
inconclusive and rests on one company. Adding **LLY alone** raises the coefficient of
variation from 0.460 to 0.701; adding **AMGN alone** *lowers* it to 0.394. Across both, the
CV rises while the interquartile range over median falls, the signature of a single
extreme observation rather than broad heterogeneity.

So the supported claim is narrower and names the company: **Eli Lilly trades at 16.1x
revenue against a 3.4x–8.6x range for Pfizer, Merck, AbbVie and Bristol-Myers.** The pharma
peer set is one company away from usable, and that claim is checkable.

A second consequence: the 2.0x disqualification threshold is not scale-free either. At four
peers with the observed dispersion, pure sampling exceeds it roughly 68% of the time. The
fitness verdicts above still stand, both sets have four peers, so the monotonicity cancels
,  but the threshold should not be quoted as a clean test in isolation.

Measured and reproducible in
[jnj-initiation-report](https://github.com/narasimhamungi/jnj-initiation-report):
`python scripts/check_dispersion.py --live`.

**The MedTech segment clears every structural test on its own.**
J&J's MedTech segment ($33.8B FY2025 revenue) values at **$104.6-159.9B enterprise value**
against its own peer group. The Innovative Medicine segment
does not clear the bar, and the tool says so explicitly rather than blending the two into
one company-wide figure that would hide which half is trustworthy.

**Two real, sourced, same-tier pharma precedent deals price 2.6x apart** (J&J/Actelion at
~12.3x EV/Revenue vs. BMS/Celgene at ~4.8x), so there is no single "pharma precedent
multiple". A test enforces this, so a future third deal cannot average the gap away.

**Pharma and medtech filers exercise six cases in Trellis that consumer/tech filers never
reach.** Each is handled upstream in Trellis with a regression test, not worked around here:

1. `operating_income`'s gap-fill derivation must subtract R&D; without it J&J's margin is
   overstated by 15.5 points (42.7% against 27.2%), and comparably for Merck, Pfizer and BMS.
2. The forecast engine needs the same rule **independently**: the DCF consumes only the
   forecast, not the historical table, so a fix in one place leaves the DCF unchanged.
3. `depreciation_amortization` must include acquired-intangible amortization; for AbbVie
   it is $762M reported against a true ~$8.1B, which would inflate EV/EBITDA to 32x.
4. `long_term_debt` needs a third, lease-inclusive fallback for filers that tag neither
   standard form (Medtronic, Boston Scientific).
5-6. Stryker's accounts payable and Boston Scientific's accounts receivable use
   non-standard tags; the receivables tag was confirmed as a true alias (not a broader
   scope) by reconciling it against the filer's own gross-receivable and allowance
   figures.

## What is in it

Six modules:

| Module | Responsibility |
|---|---|
| `dcf.py` | CAPM WACC, unlevered FCF off Trellis's forecast, Gordon terminal value, sensitivity grid |
| `comps.py` | Peer EV/Revenue and EV/EBITDA multiples with exclusion transparency |
| `precedent.py` | Sourced M&A deals with tier discipline; every figure traceable to a filing |
| `marketdata.py` | Live-or-snapshot market data with provenance and staleness enforcement |
| `triangulate.py` | Football field, divergence classification, and a **derived anchor recommendation** that disqualifies methods on measured thresholds rather than defaulting to whichever the analyst names |
| `segments.py` | Segment-weighted sum-of-the-parts for diversified filers, with per-leg fitness tracking |

Plus a cross-module consistency diagnostic, an end-to-end runner with live and offline
modes, and a CI job that checks out Trellis at HEAD and runs the real cross-repo
integration rather than a mock.

## Data & tools

- **Fundamentals**, SEC EDGAR company-facts XBRL, via Trellis. Subject company and all
  peers go through the identical pipeline.
- **Market data**, share price and share count from a provider at run time, or from a
  committed dated snapshot. Both paths return the same type; `source` always reports
  which you got.
- **Deal data**, acquirer 8-K/10-K filings and target results releases, read and
  computed manually. Deal multiples aren't in XBRL and aren't available free via API; the
  alternative is a paid database or fabrication.
- **Segment data**, hardcoded from the 10-K with a citation, the same discipline
  `precedent.py` applies to deal data, since segment revenue isn't in the consolidated
  XBRL facts Trellis ingests. Checked against the consolidated figure on every run, see
  Methodology.
- **Stack**, Python 3.10+, stdlib only for the core. `yfinance` is an optional extra;
  the offline path needs no market-data dependency at all.

## How it works

**DCF.** Unlevered FCF = NOPAT + D&A − capex − ΔNWC, every input read from Trellis's
forecast. WACC from CAPM, with cost of debt taken from Trellis's own `interest_rate`
driver, the company's embedded borrowing cost, never an assumed credit spread. Beta,
risk-free rate, and ERP are supplied by the caller with a required citation string; the
module refuses to fetch them, because a provider's beta is a black box and fetching it
would launder a judgment call into something that looks measured.

**Trading comps.** EV/EBITDA and EV/Revenue across SEC-filing peers. Multiples are
computed on last reported fiscal year, not LTM, a disclosed limitation, not a hidden one
(see Known limitations). Median is the headline over mean, and every excluded peer is
recorded with a reason.

**Precedent transactions.** Deals are tiered, not pooled, `MATURE_REVENUE` targets have
a large profitable revenue base, `PLATFORM_PIPELINE` targets are valued on pipeline
optionality where multiples on current financials are close to meaningless. The tiers are
never averaged together.

**Sum-of-the-parts.** For a filer diversified enough that a single peer set can't value
it, each reportable segment is valued against its own dedicated peer group instead of
being forced into one blended multiple. Segment revenue is hardcoded from the 10-K and
checked against Trellis's consolidated figure on every run, a relative tolerance, not an
absolute one, so a millions-vs-raw-dollars mismatch is caught at any scale. **Revenue multiples only**, segment EBITDA isn't cleanly disclosed (see Known
limitations). Every leg tracks its own fitness independently: a leg whose peer group is
too dispersed to trust is flagged, and the total states plainly what fraction of revenue
rests on a sound peer group rather than blending a good leg and a bad one into one number.

**Triangulation.** Three ranges are kept separate, each with its own provenance and
caveat. Divergence is classified by midpoint gap first, with range overlap as secondary
evidence, overlap between two ranges that each span more than 60% of their own midpoint
carries no information and is never read as agreement. The anchor is **derived**, not
asserted: each method is checked against measured, numeric disqualifying conditions
(terminal value share, peer dispersion, deal spread, own-range width), and when every
method trips one, the tool reports that no method is fit to anchor rather than picking the
least-bad option. A caller-supplied anchor still wins if given, the analyst's judgment is
never overruled, but a contradiction between what's stated and what the numbers support
is surfaced loudly, not silently absorbed.

## Run it

```bash
pip install -e ".[dev]"
PYTHONPATH=src pytest tests/ -v
PYTHONPATH=src python scripts/diagnose_consistency.py
python scripts/run_valuation.py --offline     # full run on the committed snapshots, no network
python scripts/build_overview.py              # rebuild docs/overview.pdf
```

Full setup, live-run instructions, and verification steps: **[RUNNING.md](RUNNING.md)**.

## Known limitations

- **CAPM's equity risk premium is dated.** Beta and the risk-free rate are current;
  the ERP is Damodaran's implied estimate as of January 2026, the last one with a fixed,
  citable source (his updates after that live only as a rolling, non-datestamped figure
  on his site). Paired with a September risk-free rate, this is a real ~8-month mismatch,
  disclosed in the CAPM basis string rather than silently absorbed.
- **Comps are annual, not LTM.** Standard practice is LTM; that needs quarterly XBRL
  ingestion Trellis does not currently produce.
- **SOTP uses revenue multiples only, not EBITDA.** J&J's segment income before tax
  excludes unallocated corporate expense and there's no segment D&A disclosure that maps
  to the EBITDA proxy `comps.py` builds from consolidated lines, producing a segment
  EBITDA would mean inventing a D&A allocation, exactly what this project exists to
  refuse. Revenue multiples ignore margin differences between segments, which is a real
  cost of this choice, not a free simplification.
- **Net debt uses long-term debt only.** Trellis's schema has no separate short-term debt
  line, so short-term borrowings sit inside `total_liabilities` and aren't captured.
- **Share count is basic, not diluted.**
- **Precedent sample is two deals.** Enough to demonstrate the tiering problem, not
  enough to form a stable range.
- **Abbott Laboratories is excluded from both peer sets, on comparability.** It reports
  four segments (Medical Devices, Diagnostics, Nutrition, Established Pharmaceuticals), so
  its multiple is a blend, using it as a pure-play peer for one SOTP leg is the error the
  SOTP exists to expose. (It ingests correctly: Trellis v0.2.0 falls back per tag when
  SEC's `companyconcept` endpoint returns empty for tags `companyfacts` carries.)
- **EBITDA is built from reported lines**, not company-adjusted figures, so litigation
  and IPR&D charges are included, comparable across peers computed the same way, not
  comparable to an externally quoted adjusted EBITDA.
- **The equity bridge ignores minority interest and preferred stock.**

## License

MIT
