# Multi-agent workflow audit (2026-12-04)

Scope: `CLAUDE.md`, `.claude/agents/{data-scout,modeler,market-analyst,auditor}.md`, `PROJECT_PROGRESS.md`,
`reports/final_model_recommendation.md`, the CLV code they describe.

Production model logic, `MODEL_WEIGHT`, `MIN_EV`, `audit/gates.py`, staking and every dataset are unchanged.

## 1. Contradictions (CLAUDE.md vs agent briefs vs code)

| # | Where | Contradiction | Resolution |
|---|---|---|---|
| C1 | CLAUDE rule 9; data-scout; market-analyst | "Use / default to `ODDS_API_MODE=cache`", but a cached /odds response has no expiry, so a re-run prices stale odds as current | Rule 9 now requires the snapshot age on every output and forbids pricing a snapshot > 15 min old as current; the collector keeps live mode + 240 s TTL |
| C2 | CLAUDE workflow step 4; auditor §3; CLAUDE "Reading" | CLV tracked with `markets/clv.py` on `bets_log.csv`, whose close can be the bet's own snapshot (CLV = 0, not independent). Superseded by `markets/prospective.py` | Prospective is canonical; `clv.py` is labelled legacy and does not count toward the evidence thresholds |
| C3 | auditor §2 | "Closing line = last sharp snapshot strictly before start" omits "strictly after the decision" | Replaced by the CLAUDE.md CLV definition (5 conditions) |
| C4 | auditor §3; CLAUDE known gaps | Cadence "T−24h, T−3h, T−30m" vs `config/collection.json` (Odds API T-360/T-5; ESPN T-360/60/30/15/5) | Both now cite the config; a test checks they match |
| C5 | auditor ("≥ 200 bets is the bar before raising stakes or MODEL_WEIGHT") vs final recommendation ("≥ 1,000–2,000 settled bets before trusting ROI") | Two different bars for the same decision | One claim ladder: 50 / 200 / 1,000; nothing is automatic and only the user approves deployment |
| C6 | modeler ("NBA: no historical odds, not trainable") vs CLAUDE ("trainable but NOT deployed") | Factual conflict | Modeler corrected (ESPN close odds, `HIST-untimed`; market beats it) |
| C7 | auditor baselines | "tennis rank-only" baseline, but 2026 ESPN rows and all WTA rows have no ranks | Restricted to rows that have ranks |
| C8 | auditor verdict "SHIP / SHIP WITH WARNINGS"; market-analyst "plays", "$"; CLAUDE intro "+EV mispricings"; rule 5 "edge is published" | Deployment language, although no strategy is approved | Verdicts are now LOG AS PAPER / LOG WITH WARNINGS / BLOCK; outputs say "candidates — paper only, unvalidated"; rule 5 says "logged (paper)" |
| C9 | auditor ("A model that cannot approach the close should carry a low MODEL_WEIGHT"), market-analyst ("raise w only with CLV evidence"), modeler | Three agents imply they may tune a frozen parameter | `MODEL_WEIGHT` / `MIN_EV` / gates / staking are frozen; a change is a dated proposal judged on later data only |
| C10 | CLAUDE SofaScore row ("no data collected") vs user report (local archive, 8 snapshots, 2 NBA events) | Inconsistent fact | Recorded as `USER-REPORTED` (it is not in the cloud container, so it could not be verified) |
| C11 | auditor "best quote > 10 min old" vs collector "snapshot > 15 min old" | Two staleness rules that read alike but measure different clocks | Both kept; the auditor brief now says which is which |

## 2. Overlaps and unclear hand-offs

| # | Issue | Resolution (CLAUDE.md "Agent workflow" table) |
|---|---|---|
| H1 | Three possible `/odds` callers (market-analyst scans, data-scout "odds snapshots", the collector) share 500 credits/month with no owner | The collector owns the scheduled budget; manual scans check remaining credits and never go below `reserve_credits`; one `/odds` caller per slate; re-price archived snapshots where possible |
| H2 | No agent owned the collector, the archive or the weekly report | data-scout: collection health (fetch_log, slot completion, coverage). auditor: CLV, the weekly report and the evidence label. market-analyst: no CLV/ROI claims |
| H3 | Leakage checked by both data-scout and auditor with no split | data-scout enforces at ingest; auditor verifies independently; neither edits models |
| H4 | The auditor had no write tool and no output file, although hand-offs must be files | `Write` added; the auditor owns `reports/audit/latest.md` (findings only) |
| H5 | Two paper ledgers (`bets_log.csv`, `predictions` table) with no stated precedence | `predictions` is canonical; `bets_log.csv` is legacy and kept |
| H6 | One output file with several writers | One owner per file, listed in the workflow table |

## 3. Evidence types

Before this audit no brief separated historical, live, assumed and synthetic evidence. Rule 6 covered synthetic data
only. There are now six classes (`HIST-timed`, `HIST-untimed`, `LIVE`, `ASSUMPTION`, `SYNTHETIC`, `USER-REPORTED`):

- Every agent must tag the numbers it reports with their class.
- A metric may not mix classes.
- Only `LIVE` evidence can support CLV or ROI claims.
- The roster/injury engine, tennis fitness, settlement rules, the inferred surface and ESPN's untimed "open" are
  tagged `ASSUMPTION`.

## 4. Signals vs edges

The claim ladder runs Signal → INSUFFICIENT (< 50) → EXPLORATORY (50–199) → PRELIMINARY (≥ 200) → CONFIRMED.

- CONFIRMED requires all of: at least 1,000 bets, a rule frozen before collection began, a CI90 of mean
  `clv_logodds` above 0, an ROI CI90 not below 0, and the same sign in two non-overlapping periods.
- Even then, only the user can approve deployment.
- "+EV" always means "model-implied, unvalidated".
- The auditor can veto wording that claims more than the evidence supports.
- Current level: **INSUFFICIENT**, with 0 paper decisions.

## 5. CLV definition

Canonical definition (CLAUDE.md and `markets/prospective.py`). The closing snapshot must be:

1. a different, strictly later fetch than the decision snapshot;
2. pre-match;
3. the last such snapshot that carries a sharp quote (Pinnacle > Betfair AU > Betfair EU, Shin devig, exchange
   commission removed);
4. read only after the event has started;
5. reported with its lead time.

It is never in-play, never ESPN's untimed open, and never filled in from the decision price. The headline uses
**near closes** (≤ 30 min before the start).

Code fixes in `markets/prospective.py`. These are evaluation-only; decision logic is unchanged.

| Fix | Before | After |
|---|---|---|
| Provisional close | `evaluate()` could treat a pre-start snapshot as "the close" for an event that had not started | No close until the event has started |
| Sharp-less last snapshot | A later snapshot without a sharp quote erased the fair close | The fair close is the last later snapshot that has a sharp quote |
| Pooled decisions | Two decision snapshots on one event could be devigged together | One devig per decision |
| Near-close flag | none | `near_close` column; the weekly report's evidence label now counts near closes only |

Tests: three new tests in `tests/test_prospective.py`, and `tests/test_agent_briefs.py` (16 tests). The latter
checks briefs ↔ code (weights, `MIN_EV`, gate thresholds, staleness and near-close constants, the collection
schedule, the ladder thresholds) and fails if a superseded rule comes back. It fails 14 of 16 checks against the old
briefs. The suite has 50 tests in total, all passing.

## Not done / open

- Manual `find_edges` calls are not written to `fetch_log`, so the collector's daily cap cannot see them. Its
  remaining-credit check does refresh from the `/sports` headers each pass. Logging them needs a code change in
  the scan path, which is out of scope here.
- `markets/clv.py` is left as is (legacy).

## Post-implementation verification and fixes (2026-12-04)

A code-level verification of `bf6a33b` (with probes on scratch databases) found defects and some inaccurate
statements above. All are fixed in the follow-up commit.

**Corrections to this report**

| Earlier statement | What was actually true | Fix |
|---|---|---|
| §5 "fair close = last later snapshot that has a sharp quote" | It took the last snapshot with any sharp row, valid or not. A later one-sided or out-of-range quote erased the close. | `closing_benchmarks` now takes the latest snapshot whose sharp quote survives the devig |
| §5 "Pooled decisions … devigged together" | The old code duplicated rows, so the devig *skipped* the market. CLV went missing; prices were not mixed. | Unchanged; one devig per decision and per fetch |
| C1 resolved: "every output shows snapshot age" | Docs only; `find_edges` printed neither the snapshot time nor its age | The scan report now shows `snapshot_utc`, age and a STALE banner (> 15 min) |
| C5 resolved: "one ladder" | `final_model_recommendation.md` and `docs/COLLECTOR_SETUP.md` still gave other thresholds | Both updated; the consistency test now scans them |
| H6 resolved: "one owner per file" | Both modeler and auditor wrote `reports/<sport>/latest.md`; the weekly report had up to three writers | `run_backtest --out`; the auditor writes only `reports/audit/`; the scheduled job alone writes the weekly report |
| H4 framed as an improvement | Adding `Write` widened what the auditor can change, and the restriction was instruction-only | `config/frozen_manifest.json` plus `tests/test_frozen.py`: any edit to frozen production files fails the suite |

**CLV defects fixed** (`markets/prospective.py`)

| Defect | Fix |
|---|---|
| Betfair fallback differed: the decision averaged all Betfair exchanges; the close used AU, then EU | `sharp_fair` uses the decision rule (Pinnacle, else the Betfair mean). Books come from `config/collection.json` (now including `betfair_ex_uk`). Tests check both sides return the same probability and that the config lists every exchange. |
| Lead was measured from the start recorded at decision; a negative lead counted as a near close | Lead is measured from the **latest known start** (commence on the latest fetch); near close needs 0 < lead ≤ 30 min; "started" and "pre-match" use the same start |
| Void bets counted toward the ladder | `ladder_n` excludes VOID |
| A cached `/sports` call could log a quota up to 4 min old | `/sports` (free) is fetched fresh every pass |
| Manual `find_edges` calls were missing from `fetch_log` | Fresh paid calls are logged as `manual`. They lower remaining credits (reserve) but do not count toward the collector's daily cap. |

Generated reports now carry evidence banners (`shared/evidence.py`). The banner was also added to the committed
backtest, market and scan reports, whose content is otherwise unchanged.

**Not fixable here.** Tennis start times are Odds API estimates. Real start times would need ESPN match-start
matching. Datasets are gitignored, so the frozen manifest cannot cover them; the archive is append-only by design.
