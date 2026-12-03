from markets.staking import StakingConfig, units_for, warn_multiplier

CFG = StakingConfig(bankroll=2000, unit_size_pct=1.0, max_units=2.0, unit_step=0.25, min_units=0.25,
                    default_warn_scale=0.5, warn_scale={"questionable": 0.5, "doubtful": 0.25, "surface": 0.75})


def test_units_basic_and_cap():
    assert units_for(0.0105, cfg=CFG)[:2] == (1.0, 20.0)       # 1.05% -> 1.00u, $20
    assert units_for(0.0157, cfg=CFG)[0] == 1.5
    assert units_for(0.05, cfg=CFG)[0] == 2.0                   # capped
    assert units_for(0.001, cfg=CFG)[0] == 0.0                  # below min -> no bet


def test_warn_scaling_and_block():
    assert units_for(0.02, "WARN", "Harden Questionable (~3 pts)", CFG)[0] == 1.0
    assert units_for(0.02, "WARN", "x Doubtful; surface inferred", CFG)[0] == 0.5
    assert units_for(0.02, "WARN", "something new", CFG)[0] == 1.0      # default 0.5
    assert units_for(0.02, "BLOCK", "", CFG)[0] == 0.0
    assert warn_multiplier("", CFG) == 1.0
