# Running the prospective odds collector on your own computer

The cloud session that built this is temporary, so the collector has to run on a machine that stays on, such as a
laptop, desktop, home server or small VPS. It stores everything locally in `data/odds_archive.db`, which is gitignored.

## 1. Install (once)

```bash
git clone https://github.com/moklaman/sports-betting-model.git
cd sports-betting-model
git checkout feature/market-edge-upgrade
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` and set `ODDS_API_KEY=` to your key. Use a **new** key, because the old one was pasted into a chat.
Never commit `.env`.

The production models need their training data. Build it once with the backfill commands in `CLAUDE.md`
(`stats_loader`, then `scripts.run_backtest --rebuild`). Paper decisions are skipped until that data exists.
Snapshot collection works without it.

## 2. Check it before scheduling

```bash
.venv/bin/python -m scripts.collect_odds --dry-run
```

A dry run makes free requests only (`/sports`, `/events`, ESPN). It prints what is due now and what it would cost.
Then run one real pass:

```bash
.venv/bin/python -m scripts.collect_odds
```

## 3. Schedule it every 5 minutes

Most passes make no paid call: one is made only when a schedule slot is due for an upcoming event.

**Linux / macOS (cron).** Run `crontab -e` and add the following, replacing the path with your own:

```
*/5 * * * * cd /path/to/sports-betting-model && mkdir -p logs && .venv/bin/python -m scripts.collect_odds >> logs/collect.log 2>&1
15 9 * * 1 cd /path/to/sports-betting-model && .venv/bin/python -m scripts.prospective_report >> logs/report.log 2>&1
```

The second line writes the weekly report on Mondays at 09:15 local time. On macOS, cron needs Full Disk Access if
the repo is under Documents or Desktop. Alternatively, use a `launchd` plist with `StartInterval` 300 that runs the
same command.

**Windows (Task Scheduler).** Create a task triggered "Daily, repeat every 5 minutes for 1 day" with:

- Program: `C:\path\to\sports-betting-model\.venv\Scripts\python.exe`
- Arguments: `-m scripts.collect_odds`
- Start in: `C:\path\to\sports-betting-model`

**Any OS, no scheduler.** Run the loop in a terminal that stays open:

```bash
.venv/bin/python -m scripts.collect_odds --loop 300
```

The computer must be awake at tip-off times. A missed slot is simply missing; it is never back-filled.

## 4. What it spends

Defaults are in `config/collection.json`. The Odds API collects `au,eu × h2h` at 2 credits per call, at two slots:

- one early snapshot (T-360 ± 240 min) per sport key, which is the paper-trading decision price;
- one final snapshot at T-5 per cluster of start times, which is the independent close.

On a normal NBA night this is about 6 calls, roughly 12 credits. The collector's own spend is capped at
`daily_credit_cap` (12) per UTC day, and it never drops remaining credits below `reserve_credits` (150).

- Remaining credits are read fresh from the free `/sports` call on every pass, so they include anything spent
  elsewhere.
- Manual `find_edges` scans are logged in `fetch_log` as `manual`. They lower the remaining balance but do not count
  toward the collector's daily cap.
- At the full cap a month is about 360 credits, but only 350 of the free 500 sit above the reserve. So in a busy month
  the reserve floor stops collection a few days early, and manual scans bring that day forward. Lower
  `daily_credit_cap` (for example to 10) if you want every day covered.

- Add `60` or `30` to `offsets` only if you have credits to spare.

ESPN NBA snapshots (DraftKings) are free and run at T-360/60/30/15/5.

## 5. Weekly report

```bash
.venv/bin/python -m scripts.prospective_report
```

This writes `reports/prospective/weekly_<YYYY-Www>.md`. It covers events monitored, eligible predictions, paper bets,
CLV (average, median, log-odds, % beating the close, by book, market and odds range), ROI with a 90% interval, max
drawdown, fetch failures, slot completion and bookmaker coverage. Every result is labelled INSUFFICIENT (fewer than
50), EXPLORATORY (50–199) or PRELIMINARY (200 or more), counting `ladder_n`: non-void paper bets whose independent
close was observed 0–30 min before the latest known start. Nothing is called profitable, and even PRELIMINARY is not
an approved strategy (CLAUDE.md claim ladder). The scheduled job is the report's only writer.

## 6. Optional: Bet365 via SofaScore

The Odds API does not carry Bet365. If the SofaScore Scraper works from your home connection, run it there using
`data_connectors/sofascore/README.md`, then import with `python -m scripts.sofascore.import_exports --dry-run`
followed by `--go`. If SofaScore returns 403 or a challenge, stop; do not work around it.

## 7. Safety

- Paper only. Nothing places bets.
- Production weights, thresholds and gates are unchanged.
- Synthetic (mock) odds are refused by the archive.
- The archive is append-only. Back up `data/odds_archive.db` now and then; it is the only copy of your timestamped
  prices.
