"""E022 (NBA, infrastructure validation, no model change): can the cached ESPN box replace the play-by-play
player table for the E009 availability input once play-by-play ends (May 2026)?

Pre-registered acceptance criteria (written into spec.json before any comparison ran):
  A. participation: the set of players with a box line equals the play-by-play participants in >= 98% of
     overlap team-games' player rows (pooled Jaccard over player-team-game rows);
  B. impact: Pearson r(GmSc ESPN, GmSc play-by-play) >= 0.97 on paired player-games;
  C. feature: on overlap games, r(avail_loss_diff with ESPN preferred, with play-by-play) >= 0.95, and the mean
     absolute difference <= 25% of the mean |avail_loss_diff| (games where either is non-zero);
  D. development identity: source="ext" gives the same avail_loss_diff as E009 on every row with t < 2026-01-01.
If A-D pass, the ESPN path is accepted for the champion's live input, and ONE pre-registered holdout read of the
extended arm (E009 miss1 + source "ext") is made on 2026 games without play-by-play (research/holdout/run_reads_s3.py).
Evidence class: HIST-timed (box scores are final results used only for later games)."""
import numpy as np
import pandas as pd

from research.lib import espn_box as eb
from research.lib import frames
from research.lib.common import DEV_END, EXPERIMENTS, now_utc, read_json, write_json
from research.lib.nba_players import player_games
from research.lib.xbuild import nba_espn_players

EXP = "E022_nba_espn_box_path"
D = EXPERIMENTS / EXP
CRIT = {"A_participation_jaccard_min": 0.98, "B_gmsc_r_min": 0.97, "C_feature_r_min": 0.95,
        "C_mad_ratio_max": 0.25, "D_dev_identical": True}
E009 = {"builder": "research.lib.xbuild:nba_avail", "params": {"miss_games": 1}}


def spec():
    if not (D / "spec.json").exists():
        write_json(D / "spec.json", {
            "id": EXP, "sport": "nba", "type": "analysis",
            "hypothesis": "The cached ESPN box (full per-player stats) reproduces the play-by-play player table well "
                          "enough to carry the E009 availability input past May 2026 (roadmap N9b, proposal P3).",
            "criteria": CRIT, "arms": {}, "arm_hashes": {}, "k_configs": 0, "registered_utc": now_utc()})
        write_json(D / "status.json", {"state": "registered", "history": []})


def main():
    spec()
    crit = read_json(D / "spec.json")["criteria"]
    f = frames.get("nba")
    base = f.rename(columns={})
    eg = eb.espn_player_games()
    pg = player_games()
    pairs = eb.overlap_games(base, eg)
    smap, q_stat = eb.id_map(pairs, pg, eg)
    mp, q_name = eb.full_map(smap, eg, eb.pbp_names(), eb.rookies())

    # A/B: player rows on overlap games (ESPN preferred table vs play-by-play table)
    ex = nba_espn_players(base, prefer_espn=True)
    ov = set(pairs.gid)
    a = pg[pg.gid.isin(ov)][["gid", "pid", "team", "gmsc"]]
    b = ex[ex.gid.isin(ov)]
    m = a.merge(b, on=["gid", "pid", "team"], how="outer", suffixes=("_pbp", "_espn"), indicator=True)
    jac = float((m._merge == "both").mean())
    both = m[m._merge == "both"]
    r_gmsc = float(np.corrcoef(both.gmsc_pbp, both.gmsc_espn)[0, 1])
    only = m[m._merge != "both"]

    # C/D: the feature under each source
    feats = {}
    for src in ("pbp", "espn_pref", "ext"):
        fr = frames.get("nba", E009["builder"], {**E009["params"], **({} if src == "pbp" else {"source": src})})
        feats[src] = fr.set_index("rid")[["t", "avail_loss_diff", "source"]]
    p, e = feats["pbp"], feats["espn_pref"]
    ovr = p.index[p.index.isin(f[f.game_id.isin(ov)].rid)]
    x, y = p.loc[ovr, "avail_loss_diff"], e.loc[ovr, "avail_loss_diff"]
    nz = (x != 0) | (y != 0)
    r_feat = float(np.corrcoef(x[nz], y[nz])[0, 1])
    mad_ratio = float((x[nz] - y[nz]).abs().mean() / x[nz].abs().mean())
    dev = p.t < DEV_END
    dev_identical = bool(np.allclose(p.loc[dev, "avail_loss_diff"], feats["ext"].loc[p.index[dev], "avail_loss_diff"],
                                     atol=1e-12))
    ext = feats["ext"]
    cov = {}
    for name, mask in (("2025-26 pbp", (ext.t >= "2025-10-01") & (ext.t < "2026-04-10") & (ext.source == "pbp")),
                       ("2026 espn-only", (ext.t >= DEV_END) & (ext.source == "espn")),
                       ("2026-27", ext.t >= "2026-10-01")):
        v = ext.loc[mask, "avail_loss_diff"]
        cov[name] = {"n": int(mask.sum()), "share_nonzero": float((v != 0).mean()), "mean_abs": float(v.abs().mean())}
    checks = {"A_participation_jaccard": jac, "B_gmsc_r": r_gmsc, "C_feature_r": r_feat, "C_mad_ratio": mad_ratio,
              "D_dev_identical": dev_identical}
    passed = {"A": jac >= crit["A_participation_jaccard_min"], "B": r_gmsc >= crit["B_gmsc_r_min"],
              "C": r_feat >= crit["C_feature_r_min"] and mad_ratio <= crit["C_mad_ratio_max"], "D": dev_identical}
    res = {"id": EXP, "type": "analysis", "evidence": "HIST-timed", "overlap_games": len(pairs),
           "overlap_feature_rows": int(nz.sum()), "id_map_stat": q_stat, "id_map_name": q_name,
           "unmatched_rows": {"pbp_only": int((only._merge == "left_only").sum()),
                              "espn_only": int((only._merge == "right_only").sum()),
                              "pbp_only_mean_gmsc": float(only[only._merge == "left_only"].gmsc_pbp.mean())},
           "checks": checks, "passed": passed, "accepted": all(passed.values()), "coverage": cov}
    write_json(D / "results.json", res)
    write_json(D / "status.json", {"state": "done", "outcome": ("ACCEPTED" if res["accepted"] else "REJECTED") +
                                   f": jaccard {jac:.3f}, r_gmsc {r_gmsc:.3f}, r_feat {r_feat:.3f}, "
                                   f"mad {mad_ratio:.2f}, dev identical {dev_identical}", "history": []})
    print(res)


if __name__ == "__main__":
    main()
