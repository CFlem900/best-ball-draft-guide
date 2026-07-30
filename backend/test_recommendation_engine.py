"""Unit tests for PlayerRecommendationEngine.

The scoring methods are pure functions of (player, context), so most tests
build a context dict directly — no database required. One integration test runs
against the seeded demo DB. Run with::

    .venv/Scripts/python.exe test_recommendation_engine.py
"""

from __future__ import annotations

from server import (
    GameEnvironment,
    Player,
    PlayerRecommendationEngine,
    seed_demo,
)

ENG = PlayerRecommendationEngine(user_id=0)


def _ctx(pick=97, qb_teams=frozenset(), bringback=frozenset(), rookies=0, envs=None):
    envs = envs or {}
    return {
        "current_pick_number": pick,
        "current_round": ENG._round_of(pick),
        "qb_teams": set(qb_teams),
        "bringback_teams": set(bringback),
        "rookie_count": rookies,
        "env_map": envs,
    }


def _p(name, pos, team, adp, rookie=False, tgt=0.0):
    return Player(name=name, position=pos, nfl_team=team, current_adp=adp,
                  is_drafted=False, is_rookie=rookie, early_season_target_share=tgt)


# --- (1) CLV --------------------------------------------------------------- #


def test_clv_faller_beats_reach():
    ctx = _ctx(pick=100)
    faller, _ = ENG._score_clv(_p("F", "WR", "X", 40), ctx)     # 60 spots of value
    reach, _ = ENG._score_clv(_p("R", "WR", "X", 160), ctx)     # 60 spots too early
    assert faller > reach, (faller, reach)


def test_clv_early_round_decays_less():
    # Same +30 spots of value, but one is a Rd-2 talent, the other Rd-14.
    ctx = _ctx(pick=100)
    early, _ = ENG._score_clv(_p("E", "WR", "X", 70), ctx)      # adp 70 -> Rd 6
    late, _ = ENG._score_clv(_p("L", "WR", "X", 70 + 12 * 8), ctx)  # deep adp -> late Rd
    # Both are +30 value spots; the early-ADP talent must score higher (less decay).
    assert early > late, (early, late)


def test_clv_decay_monotonic_in_adp_round():
    ctx = _ctx(pick=300)  # everyone is a faller so value_norm saturates
    r2, _ = ENG._score_clv(_p("a", "WR", "X", 20), ctx)    # Rd 2
    r6, _ = ENG._score_clv(_p("b", "WR", "X", 66), ctx)    # Rd 6
    r14, _ = ENG._score_clv(_p("c", "WR", "X", 160), ctx)  # Rd 14
    assert r2 > r6 > r14, (r2, r6, r14)


# --- (2) correlation ------------------------------------------------------- #


def test_qb_stack_boost():
    ctx = _ctx(qb_teams={"PHI"})
    score, reasons = ENG._score_correlation(_p("AJ", "WR", "PHI", 15), ctx)
    assert score >= 0.70, (score, reasons)
    assert any("Stacks" in r for r in reasons)


def test_qb_stack_only_pass_catchers():
    ctx = _ctx(qb_teams={"PHI"})
    # An RB on the QB's team is not a passing-game stack.
    score, _ = ENG._score_correlation(_p("rb", "RB", "PHI", 15), ctx)
    assert score == 0.0, score


def test_bringback_boost():
    envs = {
        "PHI": GameEnvironment(nfl_team="PHI", opponent="SF",
                               week17_game_total=52.5, is_shootout=True,
                               is_premium_shootout=True),
        "SF": GameEnvironment(nfl_team="SF", opponent="PHI",
                              week17_game_total=52.5, is_shootout=True,
                              is_premium_shootout=True),
    }
    ctx = _ctx(qb_teams={"PHI"}, bringback={"SF"}, envs=envs)
    score, reasons = ENG._score_correlation(_p("kittle", "TE", "SF", 45), ctx)
    # bring-back (0.35) + premium shootout (0.40) = 0.75
    assert abs(score - 0.75) < 1e-9, (score, reasons)


def test_premium_shootout_priority():
    envs = {"MIA": GameEnvironment(nfl_team="MIA", opponent="BUF",
                                   week17_game_total=51.5, is_shootout=True,
                                   is_premium_shootout=True)}
    ctx = _ctx(envs=envs)
    score, reasons = ENG._score_correlation(_p("tyreek", "WR", "MIA", 30), ctx)
    assert abs(score - 0.40) < 1e-9, (score, reasons)
    assert any("premium shootout" in r for r in reasons)


# --- (3) barbell ----------------------------------------------------------- #


def test_barbell_triggers_with_rookies():
    ctx = _ctx(rookies=2)
    score, reason = ENG._score_barbell(_p("Ladd McConkey", "WR", "LAC", 40, tgt=0.26), ctx)
    assert score >= 0.9, (score, reason)


def test_barbell_named_vet_qualifies_without_target_threshold():
    ctx = _ctx(rookies=3)
    # Josh Downs is in the explicit high-floor set; qualifies regardless.
    score, _ = ENG._score_barbell(_p("Josh Downs", "WR", "IND", 122, tgt=0.0), ctx)
    assert score == 1.0, score  # min(1.0, 0.5 + 0.2*3)


def test_barbell_dormant_without_rookies():
    ctx = _ctx(rookies=0)
    score, _ = ENG._score_barbell(_p("Jakobi Meyers", "WR", "LV", 125, tgt=0.23), ctx)
    assert score == 0.25, score  # floor value only


def test_barbell_zero_for_rookie():
    ctx = _ctx(rookies=2)
    score, _ = ENG._score_barbell(_p("rook", "WR", "CAR", 90, rookie=True, tgt=0.30), ctx)
    assert score == 0.0, score


def test_barbell_zero_for_low_floor_vet():
    ctx = _ctx(rookies=2)
    score, _ = ENG._score_barbell(_p("lowvol", "WR", "X", 100, tgt=0.10), ctx)
    assert score == 0.0, score


# --- integration (seeded DB) ----------------------------------------------- #


def test_recommend_top5_on_seeded_db():
    seed_demo(reset=True)
    out = PlayerRecommendationEngine(user_id=0).recommend(top_n=5)
    assert out["context"]["my_qb_teams"] == ["PHI"]
    assert out["context"]["bring_back_teams"] == ["SF"]
    assert out["context"]["rostered_rookies"] == 2
    recs = out["recommendations"]
    assert len(recs) == 5
    # PHI stack + premium shootout + big faller should win.
    assert recs[0]["player"] == "A.J. Brown", recs[0]
    # Scores must be sorted descending.
    scores = [r["score"] for r in recs]
    assert scores == sorted(scores, reverse=True), scores
    # Weighted components must sum to the reported total.
    for r in recs:
        assert abs(sum(r["weighted"].values()) - r["score"]) < 1e-6, r


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    failed = 0
    for fn in fns:
        try:
            fn()
            print(f"PASS {fn.__name__}")
        except AssertionError as exc:
            failed += 1
            print(f"FAIL {fn.__name__}: {exc}")
    print(f"\n{len(fns) - failed}/{len(fns)} passed")
    raise SystemExit(1 if failed else 0)
