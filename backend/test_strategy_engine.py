"""Unit tests for RosterStrategyEngine.

These exercise the pure evaluation logic by feeding rosters / boards directly
into the engine methods, so no database is required. Run with::

    .venv/Scripts/python.exe -m pytest test_strategy_engine.py -q
    # or, with no pytest installed:
    .venv/Scripts/python.exe test_strategy_engine.py
"""

from __future__ import annotations

from server import DraftBoard, RosterNode, RosterStrategyEngine


def _pick(rnd: int, pos: str, name: str = "x", overall: int | None = None) -> RosterNode:
    return RosterNode(
        user_id=0,
        draft_round=rnd,
        pick_overall=overall if overall is not None else rnd,
        position=pos,
        player_name=name,
    )


ENG = RosterStrategyEngine(user_id=0)


# --- archetype determination ----------------------------------------------- #


def test_hero_rb_detected():
    roster = [_pick(1, "RB"), _pick(2, "WR"), _pick(3, "WR"), _pick(4, "WR")]
    out = ENG.determine_current_archetype(roster)
    assert out["path"] == "Hero RB", out


def test_zero_rb_detected():
    roster = [_pick(1, "WR"), _pick(2, "WR"), _pick(3, "TE"), _pick(4, "WR")]
    out = ENG.determine_current_archetype(roster)
    # A TE in Rd 1-4 is the strongest signal -> Elite TE takes precedence.
    assert out["path"] == "Elite TE", out


def test_zero_rb_pure():
    roster = [_pick(1, "WR"), _pick(2, "WR"), _pick(3, "WR"), _pick(4, "WR")]
    out = ENG.determine_current_archetype(roster)
    assert out["path"] == "Zero RB", out


def test_elite_te_precedence():
    roster = [_pick(1, "TE"), _pick(2, "RB"), _pick(3, "WR"), _pick(4, "WR")]
    out = ENG.determine_current_archetype(roster)
    assert out["path"] == "Elite TE", out


def test_robust_rb():
    roster = [_pick(1, "RB"), _pick(2, "RB"), _pick(3, "WR"), _pick(4, "WR")]
    out = ENG.determine_current_archetype(roster)
    assert out["path"] == "Robust RB", out


# --- avalanche fade -------------------------------------------------------- #


def _board(positions: list[str]) -> list[DraftBoard]:
    return [
        DraftBoard(pick_overall=i, draft_round=1, team_slot=i % 12,
                   position=p, player_name="x")
        for i, p in enumerate(positions, start=1)
    ]


def test_avalanche_triggers_on_rb_run():
    board = _board(["RB"] * 6 + ["WR"] * 4 + ["TE", "QB"])  # 6 RBs > 5
    out = ENG.detect_avalanche_fade(board=board)
    assert out["avalanche_detected"] is True
    assert out["faded_positions"] == ["RB"]
    # Faded RB weight collapses; WR/TE get the reclaimed weight.
    assert out["adjusted_weights"]["RB"] < out["adjusted_weights"]["WR"]
    assert out["adjusted_weights"]["WR"] > 1.0
    assert out["adjusted_weights"]["TE"] > 0.85


def test_no_avalanche_under_threshold():
    board = _board(["RB"] * 5 + ["WR"] * 5 + ["TE", "QB"])  # max 5 of any pos, not > 5
    out = ENG.detect_avalanche_fade(board=board)
    assert out["avalanche_detected"] is False
    assert out["faded_positions"] == []


# --- compliance ------------------------------------------------------------ #


def test_hero_rb_cap_violation():
    # 6 RBs exceeds the Hero-RB hard cap of 5.
    roster = [_pick(r, "RB") for r in range(1, 7)]
    out = ENG.evaluate_compliance(roster, "Hero RB")
    assert out["compliant"] is False
    assert any("RB" in v and "cap" in v for v in out["violations"]), out["violations"]


def test_zero_rb_requires_six():
    # Zero RB needs 6-7 RBs; a 5-RB roster leaves RB pending, not a violation.
    roster = [_pick(r, "RB") for r in range(1, 6)]
    out = ENG.evaluate_compliance(roster, "Zero RB")
    assert out["per_position"]["RB"]["need_more"] == 1
    assert any("RB" in p for p in out["pending_requirements"])


def test_elite_te_exact_cap():
    roster = [_pick(1, "TE"), _pick(2, "TE"), _pick(3, "TE")]
    out = ENG.evaluate_compliance(roster, "Elite TE")
    assert out["compliant"] is False  # 3 TEs > cap of exactly 2
    assert any("TE" in v for v in out["violations"])


def test_infeasible_flagged():
    # 17 QBs is both a cap violation and structurally infeasible.
    roster = [_pick(r, "QB") for r in range(1, 18)]
    out = ENG.evaluate_compliance(roster, "Hero RB")
    assert out["compliant"] is False
    assert out["feasible"] is False


def test_clean_partial_roster_is_compliant():
    roster = [_pick(1, "RB"), _pick(2, "WR"), _pick(3, "WR")]
    out = ENG.evaluate_compliance(roster, "Hero RB")
    assert out["compliant"] is True  # nothing exceeded; mins still reachable
    assert out["feasible"] is True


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
