"""Point-in-time out-of-sample predictions for the historical simulation (NBA, ATP, WTA).

Monthly walk-forward refits on the previous 24 months (shared.recency.WINDOW_DAYS). Features are built in one
chronological pass (read state -> emit -> update), so every row only sees earlier results. Market inputs:

NBA (ESPN core odds, US books, time-unknown open/close lines)
  scenario "open":  decision at the opening line. p_mkt = mean Shin-devigged OPEN prob across books;
                    bettable price = best OPEN price across books; CLV benchmark = consensus CLOSE (later in time).
  scenario "close": decision at the closing line. p_mkt = consensus CLOSE; price = best CLOSE price. No CLV.
Tennis (tennis-data.co.uk, pre-match prices with unknown time)
  scenario "b365":  p_mkt = Shin Pinnacle, else Betfair Exchange net of 5% commission; price = Bet365.
                    All prices are pre-match with unknown time, so CLV is not measurable (reported as n/a).

Models per row (probability that side1 wins):
  p_stats  logistic on the sport's stats FEATURES (C configurable)
  p_resid  market-residual model anchored on p_mkt (markets/residual.py, L2 configurable)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from markets import residual
from markets.devig import devig
from markets.edge import EXCHANGE_COMMISSION, MIN_EXCHANGE_PRICE
from shared import backtest as bt
from shared import leakage
from shared.recency import WINDOW_DAYS
from sim.history_db import load

NBA_START, TENNIS_START = "2024-01-01", "2024-07-01"
MIN_RESID_ROWS = 300


def _shin_side1(p1, p2):
    out = np.full(len(p1), np.nan)
    for i, (a, b) in enumerate(zip(p1, p2)):
        if a == a and b == b and a > 1 and b > 1 and -0.02 <= 1 / a + 1 / b - 1 <= 0.15:
            out[i] = devig([a, b], "shin")[0]
    return out


# ------------------------------------------------------------------ NBA

def nba_market() -> pd.DataFrame:
    o = load("select o.event_id, o.bookmaker, o.side, o.price_type, o.decimal from odds o join events e "
             "using(event_id) where e.sport='nba'")
    w = o.pivot_table(index=["event_id", "bookmaker", "price_type"], columns="side", values="decimal").reset_index()
    w.columns = ["event_id", "bookmaker", "price_type", "p1", "p2"]
    w["fair1"] = _shin_side1(w.p1.values, w.p2.values)
    out = {}
    for pt in ("open", "close"):
        x = w[(w.price_type == pt) & w.fair1.notna()]
        g = x.groupby("event_id")
        b1 = x.loc[x.groupby("event_id").p1.idxmax(), ["event_id", "p1", "bookmaker"]].set_index("event_id")
        b2 = x.loc[x.groupby("event_id").p2.idxmax(), ["event_id", "p2", "bookmaker"]].set_index("event_id")
        out[pt] = pd.DataFrame({f"p_mkt_{pt}": g.fair1.mean(), f"n_books_{pt}": g.bookmaker.nunique(),
                                f"price1_{pt}": b1.p1, f"book1_{pt}": b1.bookmaker,
                                f"price2_{pt}": b2.p2, f"book2_{pt}": b2.bookmaker})
    return out["open"].join(out["close"], how="outer").reset_index()


def nba_frame() -> pd.DataFrame:
    import nba.features as nf
    from nba.data import load_games
    f = nf.build_features(load_games(include_scheduled=False))
    leakage.assert_sorted_by_time(f, ["tip_utc"])
    leakage.assert_no_forbidden_features(nf.FEATURES, nf.POST_GAME)
    f = f[f.y.notna()].copy()
    f["order"] = np.arange(len(f))
    f["model_key"] = pd.to_datetime(f.game_date_et).dt.strftime("%Y-%m-%d") + "|" + f.home + "|" + f.away
    ev = load("select e.event_id, e.model_key, e.competition, e.start_utc, e.date_aedt, r.winner_side "
              "from events e join results r using(event_id) where e.sport='nba'")
    f = f.merge(ev, on="model_key", how="left")
    # ESPN winner must agree with the model table's result (detects mismatched joins)
    k = f.winner_side.notna()
    bad = ((f.loc[k, "winner_side"] == 1) != (f.loc[k, "y"] == 1)).sum()
    if bad:
        raise leakage.LeakageError(f"NBA join: {bad} games where ESPN winner != model-table winner")
    f = f.merge(nba_market(), on="event_id", how="left")
    f["t"] = f.tip_utc
    f["side1"], f["side2"] = f.home, f.away
    return f


# ------------------------------------------------------------------ tennis

def tennis_frame(tour: str) -> pd.DataFrame:
    from tennis.market_backtest import load as tload
    d = tload(tour)   # features + tennis-data odds joined by match_key, sharp anchor computed (Pinnacle > Betfair)
    d["side1"], d["side2"] = d.p1_name, d.p2_name
    d["p_mkt_b365"] = d.p_market
    d["price1_b365"], d["price2_b365"] = d.b365_p1, d.b365_p2
    d["book1_b365"] = d["book2_b365"] = "bet365"
    d["n_books_b365"] = d.anchor.map({"pinnacle": 1, "betfair": 1, "none": 0})
    d["competition"] = d.tourney_name
    d["event_id"] = tour + ":" + d.match_key.astype(str)
    d["order"] = d.order_key
    return d


# ------------------------------------------------------------------ walk-forward

def predict(sport: str, df: pd.DataFrame, features: list[str], scenarios: list[str], start: str,
            C: float, l2: float, completed_col=None) -> pd.DataFrame:
    end = (df.t.max() + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    coefs = {}

    def fp(train, test, cutoff):
        tr = train if completed_col is None else train[train[completed_col] == "completed"]
        leakage.assert_walk_forward(tr.order, test.order, f"{sport} {cutoff:%Y-%m}")
        m = bt.fit_logistic(tr[features].fillna(0), tr.y.astype(int), C=C)
        out = {"p_stats": m.predict_proba(test[features].fillna(0).values)[:, 1]}
        for sc in scenarios:
            col = f"p_mkt_{sc}"
            trm = tr[tr[col].notna()]
            pm = test[col].values
            if len(trm) >= MIN_RESID_ROWS:
                r = residual.fit(trm[features].fillna(0).values, trm[col].values, trm.y.values, features, l2=l2)
                coefs[(sc, cutoff.strftime("%Y-%m"))] = r.b_mkt
                out[f"p_resid_{sc}"] = np.where(np.isnan(pm), np.nan,
                                                r.predict(test[features].fillna(0).values, np.nan_to_num(pm, nan=.5)))
            else:  # not enough market history yet -> residual model = market (documented)
                out[f"p_resid_{sc}"] = pm
        return out

    p = bt.walk_forward_rolling(df, "t", start, end, fp, "MS", WINDOW_DAYS)
    p.attrs["b_mkt"] = coefs
    return p


def build(sport: str, C: float | None = None, l2: float = 30.0, features: list[str] | None = None) -> pd.DataFrame:
    if sport == "nba":
        import nba.features as nf
        df = nba_frame()
        return predict("nba", df, features or nf.FEATURES, ["open", "close"], NBA_START, C or 1.0, l2)
    from tennis.backtest import EVAL_LEVELS
    from tennis.features import FEATURES
    df = tennis_frame(sport)
    df = df[df.tourney_level.astype(str).isin(EVAL_LEVELS)]
    return predict(sport, df, features or FEATURES, ["b365"], TENNIS_START, C or 0.5, l2, "outcome_type")
