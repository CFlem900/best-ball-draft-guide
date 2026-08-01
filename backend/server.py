"""
Underdog Best Ball Draft Assistant — Strategy Backend
=====================================================

A local desktop backend that evaluates an in-progress Underdog Best Ball draft
against historically successful roster structures, tuned for the 2026
"RB Return to Power" meta, and recommends who to draft next.

The public surface is:

    * ``RosterStrategyEngine``       — grades roster *structure* (archetype,
      avalanche fade, final-roster compliance).
    * ``PlayerRecommendationEngine`` — scores every *available player* on three
      weighted algorithms (CLV, Week-17 correlation, barbell/rookie insulation)
      and returns the top 5 to select.
    * an MCP server exposing ``get_current_strategy_state`` and
      ``get_player_recommendations``.

Data model (SQLModel / SQLite @ ``underdog_meta.db``):

    * ``DraftBoard``      — the single source of truth: every pick made across
      the whole draft room, in overall pick order. Also the feed we watch for
      position "runs" (avalanches) and from which each team's roster is derived.
    * ``RosterNode``      — a *read-model* (not a table) projected from
      ``DraftBoard`` via ``team_slot == user_id``. You are ``user_id = 0``.
    * ``Player``          — the player universe: ADP, team, rookie flag,
      projected early-season target share, and an ``is_drafted`` flag.
    * ``GameEnvironment`` — per-team Week 17 matchup context (opponent, implied
      total, shootout flags) used for stacking / bring-back / shootout scoring.

Run modes::

    python server.py seed        # (re)create + seed a demo draft
    python server.py selftest    # print the strategy snapshot as JSON
    python server.py recommend   # print the top-5 player recommendations as JSON
    python server.py             # run the MCP server over stdio (default)
"""

from __future__ import annotations

import json
import math
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from sqlmodel import Field, Session, SQLModel, create_engine, delete, select

# --------------------------------------------------------------------------- #
# Storage
# --------------------------------------------------------------------------- #

DB_PATH = Path(__file__).resolve().parent / "underdog_meta.db"
_ENGINE = create_engine(f"sqlite:///{DB_PATH}", echo=False)

USER_ID_ME = 0        # "You" — the roster the engine grades.
LEAGUE_SIZE = 12      # Underdog Best Ball is 12-team.
POSITIONS = ("QB", "RB", "WR", "TE")


def normalize_name(name: str) -> str:
    """Case/whitespace-insensitive key for matching player names across the
    free-text draft log and the ``Player`` universe."""
    return " ".join(name.split()).lower()


class DraftBoard(SQLModel, table=True):
    """The single source of truth: every pick made in the draft room.

    One persisted table holds the whole room. A team's roster (including
    yours) is *derived* from this by filtering on ``team_slot`` — there is no
    second table to keep in sync. This is also the global tape the
    Avalanche-Fade detector reads to spot a sudden run on a position.
    """

    id: Optional[int] = Field(default=None, primary_key=True)
    pick_overall: int = Field(index=True)     # 1-based overall selection order
    draft_round: int                          # 1-based round the pick was made
    team_slot: int = Field(index=True)        # which team made the pick (0 == You)
    position: str = Field(index=True)         # QB / RB / WR / TE
    player_name: str

    def as_roster_node(self) -> "RosterNode":
        """Project this board row onto one team's roster view."""
        return RosterNode(
            user_id=self.team_slot,
            draft_round=self.draft_round,
            pick_overall=self.pick_overall,
            position=self.position,
            player_name=self.player_name,
        )


class RosterNode(SQLModel):
    """A single drafted slot on one team's roster.

    A **read-model** (not a table) projected from :class:`DraftBoard` via
    ``team_slot == user_id``. Keeping it as a lightweight DTO preserves the
    roster-centric evaluation API while leaving ``DraftBoard`` as the only
    persisted source of truth.
    """

    user_id: int                              # 0 == "You" (== DraftBoard.team_slot)
    draft_round: int                          # 1-based round the pick was made
    pick_overall: int                         # overall pick number in the room
    position: str                             # QB / RB / WR / TE
    player_name: str


class Player(SQLModel, table=True):
    """The player universe the recommender scores.

    ``is_drafted`` flips to ``True`` once a player is taken by any team; the
    recommender only considers ``is_drafted == False``.
    """

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    position: str = Field(index=True)         # QB / RB / WR / TE
    nfl_team: str = Field(index=True)         # e.g. "PHI"
    current_adp: float = Field(index=True)    # live average draft position (pick #)
    is_drafted: bool = Field(default=False, index=True)
    is_rookie: bool = Field(default=False)
    # Projected share of team targets in the early season (weeks 1-6). Drives the
    # barbell "high-floor veteran" insulation multiplier.
    early_season_target_share: float = Field(default=0.0)


class GameEnvironment(SQLModel, table=True):
    """Per-team Week 17 matchup context (best-ball's championship week).

    One row per NFL team. ``opponent`` lets us resolve a QB's bring-back target;
    the shootout flags drive the correlation multipliers.
    """

    id: Optional[int] = Field(default=None, primary_key=True)
    nfl_team: str = Field(index=True, unique=True)
    opponent: str
    week17_game_total: float                  # implied over/under total
    is_shootout: bool = Field(default=False)
    is_premium_shootout: bool = Field(default=False)


def init_db() -> None:
    """Create tables if they do not yet exist."""
    SQLModel.metadata.create_all(_ENGINE)


# --------------------------------------------------------------------------- #
# 2026 meta profile — "RB Return to Power"
# --------------------------------------------------------------------------- #
# Base positional draft-value weights for the current season. RB is elevated
# relative to the Zero-RB era; these are the priors the recommender starts from
# before archetype needs and live board runs (avalanches) adjust them.

META_YEAR = 2026
META_LABEL = "RB Return to Power"
META_BASE_WEIGHTS: dict[str, float] = {
    "RB": 1.30,
    "WR": 1.00,
    "TE": 0.85,
    "QB": 0.70,
}

# Total roster + league-wide structural compliance rules (Underdog Best Ball).
ROSTER_SIZE = 18
GLOBAL_ROSTER_RULES: dict[str, tuple[int, int]] = {
    # position: (min_total, max_total)
    "QB": (2, 3),
    "RB": (4, 7),   # archetype narrows this further
    "WR": (7, 9),
    "TE": (1, 3),   # archetype narrows this further
}


# --------------------------------------------------------------------------- #
# Archetypes
# --------------------------------------------------------------------------- #


@dataclass
class Archetype:
    """A historically-successful roster structure encoded as constraints.

    ``early_signature`` inspects the picks made so far (round-aware) and returns
    ``True`` when the roster's early rounds match this structure's fingerprint.

    ``final_rules`` overrides ``GLOBAL_ROSTER_RULES`` for positions the
    archetype constrains more tightly (e.g. Hero-RB caps RBs at 5).
    """

    name: str
    thesis: str
    early_signature: Callable[["RoundCounts"], bool]
    final_rules: dict[str, tuple[int, int]] = field(default_factory=dict)
    # Multiplicative nudge to the meta base weights when this path is committed.
    weight_bias: dict[str, float] = field(default_factory=dict)

    def merged_rules(self) -> dict[str, tuple[int, int]]:
        rules = dict(GLOBAL_ROSTER_RULES)
        rules.update(self.final_rules)
        return rules


class RoundCounts:
    """Round-indexed position tallies for a set of picks.

    Provides ``count(position, lo, hi)`` = number of picks of ``position`` taken
    in the inclusive round window ``[lo, hi]``.
    """

    def __init__(self, picks: list[RosterNode]):
        self._picks = sorted(picks, key=lambda p: p.draft_round)

    def count(self, position: str, lo: int = 1, hi: int = 99) -> int:
        return sum(
            1
            for p in self._picks
            if p.position == position and lo <= p.draft_round <= hi
        )

    @property
    def rounds_drafted(self) -> int:
        return max((p.draft_round for p in self._picks), default=0)


# --- structural fingerprints ------------------------------------------------ #
# Note: these are "not yet violated" tests. Early in a draft several archetypes
# can remain simultaneously viable; determine_current_archetype() resolves which
# path the roster has actually committed to.


def _hero_rb_signature(rc: RoundCounts) -> bool:
    # Exactly 1 RB in rounds 1-2, and 0 RBs in rounds 3-6.
    return rc.count("RB", 1, 2) == 1 and rc.count("RB", 3, 6) == 0


def _zero_rb_signature(rc: RoundCounts) -> bool:
    # 0 RBs in rounds 1-5.
    return rc.count("RB", 1, 5) == 0


def _elite_te_signature(rc: RoundCounts) -> bool:
    # Exactly 1 TE taken in rounds 1-4.
    return rc.count("TE", 1, 4) == 1


ARCHETYPES: list[Archetype] = [
    Archetype(
        name="Hero RB",
        thesis=(
            "Anchor with one elite RB early (Rd 1-2), then hammer WR through "
            "the mid rounds and backfill RB depth late. Favored by the 2026 "
            "RB-return meta."
        ),
        early_signature=_hero_rb_signature,
        final_rules={"RB": (3, 5)},          # hard cap 5 RBs
        weight_bias={"WR": 1.10, "RB": 0.95},  # need WR now; RB anchor secured
    ),
    Archetype(
        name="Zero RB",
        thesis=(
            "Fade RB entirely early (0 RB through Rd 5), load elite WR/TE, then "
            "buy the RB dead-zone in bulk. Higher variance in a run-heavy RB "
            "market."
        ),
        early_signature=_zero_rb_signature,
        final_rules={"RB": (6, 7)},          # requires 6-7 RBs total
        weight_bias={"RB": 1.20, "WR": 1.05},
    ),
    Archetype(
        name="Elite TE",
        thesis=(
            "Secure a positional cheat-code TE early (Rd 1-4) and never touch "
            "the position again — exactly 2 TEs total."
        ),
        early_signature=_elite_te_signature,
        final_rules={"TE": (2, 2)},          # hard cap exactly 2 TEs
        weight_bias={"TE": 0.20},            # TE need is essentially satisfied
    ),
]


# --------------------------------------------------------------------------- #
# The roster-structure engine
# --------------------------------------------------------------------------- #


class RosterStrategyEngine:
    """Evaluates a user's in-progress roster against winning best-ball
    structures and the live draft board.

    All reads go through a short-lived SQLModel :class:`Session`. The engine is
    stateless between calls; construct one per request (cheap) or reuse it.
    """

    def __init__(self, user_id: int = USER_ID_ME, engine=_ENGINE):
        self.user_id = user_id
        self._engine = engine

    # -- data access -------------------------------------------------------- #

    def _load_roster(self) -> list[RosterNode]:
        """Derive this user's roster from the single-source ``DraftBoard``."""
        with Session(self._engine) as session:
            rows = session.exec(
                select(DraftBoard)
                .where(DraftBoard.team_slot == self.user_id)
                .order_by(DraftBoard.pick_overall)
            ).all()
        return [row.as_roster_node() for row in rows]

    def _load_recent_board(self, n: int = 12) -> list[DraftBoard]:
        with Session(self._engine) as session:
            rows = session.exec(
                select(DraftBoard).order_by(DraftBoard.pick_overall.desc()).limit(n)
            ).all()
        # Return in chronological (ascending) order for readability.
        return list(reversed(rows))

    # -- roster shape ------------------------------------------------------- #

    @staticmethod
    def position_counts(roster: list[RosterNode]) -> dict[str, int]:
        counts = {pos: 0 for pos in POSITIONS}
        for node in roster:
            counts[node.position] = counts.get(node.position, 0) + 1
        return counts

    # -- (3) archetype determination --------------------------------------- #

    def determine_current_archetype(
        self, roster: Optional[list[RosterNode]] = None
    ) -> dict:
        """Evaluate the first 4 picks to decide which structural path the
        roster is on.

        Returns the committed ``path`` (or ``"Undecided"`` when the early
        signature is still ambiguous), the archetypes still viable, and a
        meta-aware note. Elite-TE is resolved first because taking a premium TE
        early is a hard, unambiguous structural commitment; RB timing then
        separates Hero-RB from Zero-RB.
        """
        if roster is None:
            roster = self._load_roster()

        first_four = [p for p in roster if p.draft_round <= 4]
        rc = RoundCounts(first_four)

        viable = [a.name for a in ARCHETYPES if a.early_signature(rc)]

        # Resolve the committed path from the strongest early signal downward.
        path = "Undecided"
        reasoning: str

        te_early = rc.count("TE", 1, 4)
        rb_1_2 = rc.count("RB", 1, 2)
        rb_early = rc.count("RB", 1, 4)

        if te_early >= 1:
            path = "Elite TE"
            reasoning = (
                f"A TE was taken inside Rd 1-4 ({te_early} so far) — a premium-TE "
                "commitment. Do not draft a third TE."
            )
        elif rb_1_2 == 1 and rc.count("RB", 3, 4) == 0:
            path = "Hero RB"
            reasoning = (
                "Exactly one RB anchored in Rd 1-2 with none since — the Hero-RB "
                "fingerprint. Pivot to WR volume; backfill RB late (cap 5)."
            )
        elif rb_early == 0:
            path = "Zero RB"
            reasoning = (
                "No RB through the first four picks — tracking Zero RB. In the "
                "2026 RB-return meta this is high-variance; plan to buy 6-7 RBs "
                "in the dead zone."
            )
        elif rb_1_2 >= 2:
            path = "Robust RB"
            reasoning = (
                f"{rb_1_2} RBs inside Rd 1-2 — a Robust/Anchor-RB build, well "
                "aligned with the 2026 RB-return meta. Cap the room at 5-6 RBs."
            )
        else:
            reasoning = (
                "Early picks do not yet match a single canonical structure; "
                "multiple paths remain open."
            )

        return {
            "path": path,
            "viable_paths": viable,
            "picks_evaluated": len(first_four),
            "reasoning": reasoning,
            "meta_context": f"{META_YEAR} meta: {META_LABEL}",
        }

    # -- (4) Avalanche-Fade detection -------------------------------------- #

    def detect_avalanche_fade(
        self,
        window: int = 12,
        run_threshold: int = 5,
        board: Optional[list[DraftBoard]] = None,
    ) -> dict:
        """Watch the last ``window`` picks on the board for a positional run.

        If more than ``run_threshold`` picks of a single position land inside
        the window, that position is "avalanching" — supply is draining and the
        remaining pool is being overbid. We flag it to *fade* and reallocate its
        recommendation weight toward the alternatives (WR / TE), which are
        falling in value as the room chases the run.
        """
        if board is None:
            board = self._load_recent_board(window)

        pos_counts = Counter(pick.position for pick in board)

        faded = sorted(
            (pos for pos, c in pos_counts.items() if c > run_threshold),
            key=lambda p: pos_counts[p],
            reverse=True,
        )

        # Start from the meta priors and apply the fade.
        weights = dict(META_BASE_WEIGHTS)
        alternatives = ("WR", "TE")  # where value pools when a run empties a position
        for pos in faded:
            # Collapse the run position; hand its weight to the alternatives.
            reclaimed = weights.get(pos, 0.0) * 0.65
            weights[pos] = round(weights.get(pos, 0.0) * 0.35, 4)
            live_alts = [a for a in alternatives if a not in faded]
            if live_alts:
                bump = reclaimed / len(live_alts)
                for alt in live_alts:
                    weights[alt] = round(weights.get(alt, 0.0) + bump, 4)

        return {
            "window": len(board),
            "run_threshold": run_threshold,
            "position_counts": dict(pos_counts),
            "faded_positions": faded,
            "avalanche_detected": bool(faded),
            "adjusted_weights": weights,
            "note": (
                f"Run detected on {', '.join(faded)} — fading and shifting weight "
                "to WR/TE."
                if faded
                else "No positional run in the recent window."
            ),
        }

    # -- (5) final-roster compliance --------------------------------------- #

    def evaluate_compliance(
        self,
        roster: Optional[list[RosterNode]] = None,
        archetype_name: Optional[str] = None,
    ) -> dict:
        """Grade the roster against final-roster structural rules.

        Distinguishes three states per position rule:

            * **violation** — a hard cap (max) is already exceeded (unfixable).
            * **pending**   — a minimum not yet met, but still reachable.
            * **ok**        — within range / on track.

        Also runs a global feasibility check: can the remaining picks satisfy
        every unmet minimum without breaching total roster size?
        """
        if roster is None:
            roster = self._load_roster()

        counts = self.position_counts(roster)
        drafted = len(roster)
        remaining = ROSTER_SIZE - drafted

        # Resolve which ruleset applies.
        rules = dict(GLOBAL_ROSTER_RULES)
        arch = next((a for a in ARCHETYPES if a.name == archetype_name), None)
        if arch is not None:
            rules = arch.merged_rules()

        violations: list[str] = []
        pending: list[str] = []
        per_position: dict[str, dict] = {}

        min_still_needed = 0
        for pos in POSITIONS:
            lo, hi = rules.get(pos, (0, ROSTER_SIZE))
            have = counts.get(pos, 0)
            need = max(lo - have, 0)
            min_still_needed += need

            if have > hi:
                status = "violation"
                violations.append(
                    f"{pos}: {have} drafted exceeds hard cap of {hi}."
                )
            elif have < lo:
                status = "pending"
                pending.append(f"{pos}: need {need} more (min {lo}).")
            else:
                status = "ok"

            per_position[pos] = {
                "have": have,
                "min": lo,
                "max": hi,
                "need_more": need,
                "at_cap": have >= hi,
                "status": status,
            }

        # Global structural checks.
        if drafted > ROSTER_SIZE:
            violations.append(
                f"Roster has {drafted} players; limit is {ROSTER_SIZE}."
            )

        # Feasibility: can we still satisfy all minimums with picks left?
        feasible = min_still_needed <= remaining
        if not feasible:
            violations.append(
                f"Infeasible: {min_still_needed} minimum picks still required but "
                f"only {remaining} roster slots remain."
            )

        compliant = not violations
        return {
            "ruleset": archetype_name or "global",
            "roster_size": ROSTER_SIZE,
            "drafted": drafted,
            "slots_remaining": remaining,
            "position_counts": counts,
            "per_position": per_position,
            "violations": violations,
            "pending_requirements": pending,
            "min_picks_still_required": min_still_needed,
            "feasible": feasible,
            "compliant": compliant,
        }

    # -- recommendation blend (positional) --------------------------------- #

    def _recommend_next(
        self,
        compliance: dict,
        archetype_name: str,
        avalanche: dict,
    ) -> dict:
        """Blend meta priors + archetype bias + live avalanche fade + unmet
        roster needs into a ranked list of positions to target next."""
        weights = dict(avalanche["adjusted_weights"])

        # Apply the committed archetype's bias.
        arch = next((a for a in ARCHETYPES if a.name == archetype_name), None)
        if arch is not None:
            for pos, mult in arch.weight_bias.items():
                weights[pos] = round(weights.get(pos, 0.0) * mult, 4)

        # Hard structural gating: never recommend a position already at its cap;
        # strongly boost any position whose minimum is still unmet.
        per_pos = compliance["per_position"]
        scores: dict[str, float] = {}
        for pos in POSITIONS:
            info = per_pos[pos]
            if info["at_cap"]:
                continue  # cannot draft more of this position
            score = weights.get(pos, 0.0)
            if info["need_more"] > 0:
                # Urgency scales with how many we still owe.
                score *= 1.0 + 0.35 * info["need_more"]
            scores[pos] = round(score, 4)

        ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
        return {
            "ranked_positions": [pos for pos, _ in ranked],
            "scores": dict(ranked),
            "primary_target": ranked[0][0] if ranked else None,
        }

    # -- (public) full snapshot -------------------------------------------- #

    def strategy_state(self) -> dict:
        """Assemble the complete strategy snapshot for ``user_id``.

        This is the single payload the ``get_current_strategy_state`` MCP tool
        returns.
        """
        roster = self._load_roster()
        board = self._load_recent_board(12)

        archetype = self.determine_current_archetype(roster)
        avalanche = self.detect_avalanche_fade(board=board)
        compliance = self.evaluate_compliance(roster, archetype["path"])
        recommendation = self._recommend_next(
            compliance, archetype["path"], avalanche
        )

        return {
            "user_id": self.user_id,
            "meta": {"year": META_YEAR, "label": META_LABEL,
                     "base_weights": META_BASE_WEIGHTS},
            "roster": {
                "size": len(roster),
                "position_counts": self.position_counts(roster),
                "picks": [
                    {
                        "round": p.draft_round,
                        "overall": p.pick_overall,
                        "position": p.position,
                        "player": p.player_name,
                    }
                    for p in roster
                ],
            },
            "archetype": archetype,
            "avalanche_fade": avalanche,
            "compliance": compliance,
            "recommendation": recommendation,
        }


# --------------------------------------------------------------------------- #
# Player recommendation — scoring parameters
# --------------------------------------------------------------------------- #

# Algorithm weights (must sum to 1.0).
WEIGHT_CLV = 0.40
WEIGHT_CORRELATION = 0.35
WEIGHT_BARBELL = 0.25

# (1) CLV --------------------------------------------------------------------
# Exponential decay applied to CLV, keyed on the player's ADP *round*: beating
# ADP by the same number of spots is worth far more on an early-ADP talent
# (Rd 1-4) than on a late-round dart (Rd 12-18). k=0.18 gives ~1.00 in Rd 1,
# ~0.58 in Rd 4, ~0.14 in Rd 12, ~0.05 in Rd 18.
CLV_DECAY_K = 0.18
# Logistic scale (in draft spots) mapping raw CLV to [0, 1]; ~10 spots ≈ one
# standard "value" unit.
CLV_VALUE_SCALE = 10.0

# (2) Week-17 correlation ----------------------------------------------------
CORR_QB_STACK = 0.70          # available WR/TE on the same team as a rostered QB
CORR_BRINGBACK = 0.35         # available pass-catcher on that QB's Wk-17 opponent
CORR_PREMIUM_SHOOTOUT = 0.40  # player is in a 2026 premium shootout (PHI@SF, BUF@MIA)
CORR_SHOOTOUT = 0.20          # player is in any other flagged high-total game
# The 2026 premium shootouts the engine prioritizes (unordered team pairs).
PREMIUM_SHOOTOUTS: set[frozenset[str]] = {
    frozenset({"PHI", "SF"}),
    frozenset({"BUF", "MIA"}),
}

# (3) Barbell / rookie insulation -------------------------------------------
# Once you carry this many high-variance rookies, insulate with high-floor vets.
ROOKIE_INSULATION_THRESHOLD = 2
# A non-rookie projecting for at least this early-season target share qualifies
# as a "high-floor early-season veteran".
EARLY_TARGET_FLOOR = 0.22
# Explicit high-floor veterans (heavy early-season target projections) — always
# qualify regardless of the numeric threshold.
HIGH_FLOOR_VETS: set[str] = {"Ladd McConkey", "Jakobi Meyers", "Josh Downs"}


# --------------------------------------------------------------------------- #
# The player-recommendation engine
# --------------------------------------------------------------------------- #


class PlayerRecommendationEngine:
    """Scores every available player and returns the best selections.

    For each ``Player`` with ``is_drafted == False`` it computes three
    normalized ([0, 1]) component scores and blends them 40 / 35 / 25:

        1. **CLV** — value captured versus ADP, exponentially decayed by the
           player's ADP round (early-round value counts for much more).
        2. **Week-17 correlation** — QB stacking, bring-back, and 2026 premium
           shootout priority (PHI@SF, BUF@MIA).
        3. **Barbell** — high-floor veteran insulation once the roster carries
           high-variance rookies.
    """

    def __init__(self, user_id: int = USER_ID_ME, engine=_ENGINE):
        self.user_id = user_id
        self._engine = engine

    # -- data access -------------------------------------------------------- #

    def _current_pick_number(self, session: Session) -> int:
        """The next overall pick on the clock = latest recorded pick + 1."""
        latest = session.exec(
            select(DraftBoard.pick_overall).order_by(DraftBoard.pick_overall.desc())
        ).first()
        return (latest or 0) + 1

    @staticmethod
    def _round_of(pick_number: int) -> int:
        return ((max(pick_number, 1) - 1) // LEAGUE_SIZE) + 1

    def _load_available(self, session: Session) -> list[Player]:
        """Players still on the board.

        Availability is **board-driven**: a player is unavailable if their
        ``is_drafted`` flag is set *or* their name appears anywhere on the
        ``DraftBoard`` (matched case/whitespace-insensitively). This makes
        logging a pick reliably remove that player from recommendations even if
        the logged name differs in casing from the ``Player`` row.
        """
        drafted = {
            normalize_name(n)
            for n in session.exec(select(DraftBoard.player_name)).all()
        }
        players = session.exec(
            select(Player).order_by(Player.current_adp)
        ).all()
        return [
            p
            for p in players
            if not p.is_drafted and normalize_name(p.name) not in drafted
        ]

    def _load_my_players(self, session: Session) -> list[Player]:
        """My drafted players, resolved by joining my board picks to ``Player``.

        ``DraftBoard`` is the source of truth for *who picked what*; ``Player``
        carries the metadata (team, rookie flag) we need for correlation and
        barbell scoring.
        """
        my_names = set(
            session.exec(
                select(DraftBoard.player_name).where(
                    DraftBoard.team_slot == self.user_id
                )
            ).all()
        )
        if not my_names:
            return []
        return list(
            session.exec(select(Player).where(Player.name.in_(my_names))).all()
        )

    def _load_environments(self, session: Session) -> dict[str, GameEnvironment]:
        return {
            env.nfl_team: env
            for env in session.exec(select(GameEnvironment)).all()
        }

    # -- scoring context ---------------------------------------------------- #

    def _build_context(self, session: Session) -> dict:
        pick_number = self._current_pick_number(session)
        my_players = self._load_my_players(session)
        env_map = self._load_environments(session)

        qb_teams = {p.nfl_team for p in my_players if p.position == "QB"}
        # A QB's bring-back is the pass game on their Week-17 opponent.
        bringback_teams = {
            env_map[team].opponent for team in qb_teams if team in env_map
        }
        rookie_count = sum(1 for p in my_players if p.is_rookie)

        return {
            "current_pick_number": pick_number,
            "current_round": self._round_of(pick_number),
            "qb_teams": qb_teams,
            "bringback_teams": bringback_teams,
            "rookie_count": rookie_count,
            "env_map": env_map,
        }

    # -- (1) Closing Line Value -------------------------------------------- #

    def _score_clv(self, player: Player, ctx: dict) -> tuple[float, str]:
        """CLV = value captured vs ADP, decayed by the player's ADP round.

        Spec formula is ``current_adp - current_pick_number``; a player is a
        *value* when still available past their ADP, i.e. the pick number has
        advanced beyond their ADP. We therefore score the value-positive
        orientation ``current_pick_number - current_adp`` so fallers — not
        reaches — are rewarded.
        """
        value_spots = ctx["current_pick_number"] - player.current_adp
        # Logistic squash to [0, 1]; 0.5 at par, saturating for large falls.
        value_norm = 1.0 / (1.0 + math.exp(-value_spots / CLV_VALUE_SCALE))

        adp_round = self._round_of(int(math.ceil(player.current_adp)))
        decay = math.exp(-CLV_DECAY_K * (adp_round - 1))

        score = value_norm * decay
        if value_spots >= 0:
            reason = (
                f"Available {value_spots:.0f} spots past ADP {player.current_adp:.0f} "
                f"(Rd-{adp_round} talent, decay ×{decay:.2f})"
            )
        else:
            reason = (
                f"{-value_spots:.0f} spots ahead of ADP {player.current_adp:.0f} "
                f"— a reach (Rd-{adp_round}, decay ×{decay:.2f})"
            )
        return score, reason

    # -- (2) Week-17 correlation ------------------------------------------- #

    def _score_correlation(self, player: Player, ctx: dict) -> tuple[float, list[str]]:
        score = 0.0
        reasons: list[str] = []

        # QB stack: available WR/TE on the same team as one of my QBs.
        if player.position in ("WR", "TE") and player.nfl_team in ctx["qb_teams"]:
            score += CORR_QB_STACK
            reasons.append(f"Stacks my {player.nfl_team} QB (+{CORR_QB_STACK})")

        # Bring-back: pass-catcher on my QB's Week-17 opponent.
        if (
            player.position in ("WR", "TE", "QB")
            and player.nfl_team in ctx["bringback_teams"]
        ):
            score += CORR_BRINGBACK
            reasons.append(f"Bring-back off my QB's Wk-17 game (+{CORR_BRINGBACK})")

        # Shootout priority (2026 premium games weighted highest).
        env = ctx["env_map"].get(player.nfl_team)
        pair = (
            frozenset({player.nfl_team, env.opponent}) if env is not None else None
        )
        if (env is not None and env.is_premium_shootout) or (
            pair is not None and pair in PREMIUM_SHOOTOUTS
        ):
            score += CORR_PREMIUM_SHOOTOUT
            reasons.append(
                f"2026 premium shootout {player.nfl_team}@"
                f"{env.opponent if env else '?'} (+{CORR_PREMIUM_SHOOTOUT})"
            )
        elif env is not None and env.is_shootout:
            score += CORR_SHOOTOUT
            reasons.append(
                f"High-total Wk-17 game vs {env.opponent} (+{CORR_SHOOTOUT})"
            )

        return min(score, 1.0), reasons

    # -- (3) Barbell / rookie insulation ----------------------------------- #

    @staticmethod
    def _is_high_floor_vet(player: Player) -> bool:
        return (not player.is_rookie) and (
            player.name in HIGH_FLOOR_VETS
            or player.early_season_target_share >= EARLY_TARGET_FLOOR
        )

    def _score_barbell(self, player: Player, ctx: dict) -> tuple[float, str]:
        if not self._is_high_floor_vet(player):
            return 0.0, ""

        rookies = ctx["rookie_count"]
        if rookies >= ROOKIE_INSULATION_THRESHOLD:
            # Scale insulation with how many high-variance rookies we carry.
            score = min(1.0, 0.5 + 0.2 * rookies)
            reason = (
                f"High-floor vet ({player.early_season_target_share:.0%} early "
                f"targets) insulates {rookies} rostered rookies"
            )
        else:
            score = 0.25  # a stable floor is always mildly valuable
            reason = (
                f"High-floor vet ({player.early_season_target_share:.0%} early "
                "targets)"
            )
        return score, reason

    # -- per-player total --------------------------------------------------- #

    def score_player(self, player: Player, ctx: dict) -> dict:
        clv, clv_reason = self._score_clv(player, ctx)
        corr, corr_reasons = self._score_correlation(player, ctx)
        barbell, barbell_reason = self._score_barbell(player, ctx)

        total = (
            WEIGHT_CLV * clv
            + WEIGHT_CORRELATION * corr
            + WEIGHT_BARBELL * barbell
        )

        reasons = [clv_reason] + corr_reasons
        if barbell_reason:
            reasons.append(barbell_reason)

        return {
            "player": player.name,
            "position": player.position,
            "nfl_team": player.nfl_team,
            "current_adp": player.current_adp,
            "is_rookie": player.is_rookie,
            "score": round(total, 4),
            "components": {
                "clv": round(clv, 4),
                "correlation": round(corr, 4),
                "barbell": round(barbell, 4),
            },
            "weighted": {
                "clv": round(WEIGHT_CLV * clv, 4),
                "correlation": round(WEIGHT_CORRELATION * corr, 4),
                "barbell": round(WEIGHT_BARBELL * barbell, 4),
            },
            "reasons": reasons,
        }

    # -- (public) available pool ------------------------------------------- #

    def available_players(self) -> list[dict]:
        """Every undrafted player (for pick-entry dropdowns), ADP-sorted."""
        with Session(self._engine) as session:
            players = self._load_available(session)
        return [
            {
                "name": p.name,
                "position": p.position,
                "nfl_team": p.nfl_team,
                "current_adp": p.current_adp,
                "is_rookie": p.is_rookie,
            }
            for p in players
        ]

    # -- (public) top-N ----------------------------------------------------- #

    def recommend(self, top_n: int = 5) -> dict:
        """Score all available players and return the top ``top_n``."""
        with Session(self._engine) as session:
            ctx = self._build_context(session)
            available = self._load_available(session)
            scored = [self.score_player(p, ctx) for p in available]

        scored.sort(key=lambda s: s["score"], reverse=True)

        return {
            "user_id": self.user_id,
            "context": {
                "current_pick_number": ctx["current_pick_number"],
                "current_round": ctx["current_round"],
                "my_qb_teams": sorted(ctx["qb_teams"]),
                "bring_back_teams": sorted(ctx["bringback_teams"]),
                "rostered_rookies": ctx["rookie_count"],
                "available_pool": len(available),
            },
            "weights": {
                "clv": WEIGHT_CLV,
                "correlation": WEIGHT_CORRELATION,
                "barbell": WEIGHT_BARBELL,
            },
            "recommendations": scored[:top_n],
        }


# --------------------------------------------------------------------------- #
# Demo seed (so the tools return something meaningful out of the box)
# --------------------------------------------------------------------------- #


def seed_demo(reset: bool = True) -> None:
    """(Re)create a small, illustrative in-progress draft.

    Scenario (mid Rd-9, seat 1 of a 12-team room):

        * You are on a Hero-RB path and hold **Jalen Hurts (PHI)** plus two
          high-variance rookies — so QB stacking, the PHI@SF bring-back, and the
          barbell insulation all light up.
        * The room is mid RB-run — enough to trip the Avalanche-Fade detector.
    """
    init_db()
    if reset:
        # Clear rows in-place rather than unlinking the file — robust on Windows
        # where another open handle (e.g. a running bridge) would block deletion.
        with Session(_ENGINE) as session:
            for model in (DraftBoard, Player, GameEnvironment):
                session.exec(delete(model))
            session.commit()

    # --- the board: single source of truth ---------------------------------
    # (pick_overall, round, team_slot, position, player). Your picks are the
    # team_slot == 0 rows (a seat-1 snake: 1, 24, 25, 48, 49, 72, 73, 96).
    board = [
        # your roster — Hero-RB fingerprint + a QB anchor + two rookies
        (1, 1, 0, "RB", "Bijan Robinson"),
        (24, 2, 0, "WR", "Nico Collins"),
        (25, 3, 0, "WR", "Drake London"),
        (48, 4, 0, "WR", "DK Metcalf"),
        (49, 5, 0, "TE", "Trey McBride"),
        (72, 6, 0, "QB", "Jalen Hurts"),
        (73, 7, 0, "WR", "Luther Burden III"),   # rookie
        (96, 8, 0, "RB", "Ollie Gordon II"),      # rookie
        # the room's most recent picks — a deep RB run (avalanche).
        # Round 6 is an even round, so the snake runs right-to-left:
        # overall 61 belongs to slot 11 and descends to slot 1 at 71.
        (61, 6, 11, "WR", "Chris Olave"),
        (62, 6, 10, "QB", "Jayden Daniels"),
        (63, 6, 9, "RB", "Kenneth Walker"),
        (64, 6, 8, "RB", "James Cook"),
        (65, 6, 7, "RB", "Aaron Jones"),
        (66, 6, 6, "TE", "David Njoku"),
        (67, 6, 5, "RB", "Chuba Hubbard"),
        (68, 6, 4, "RB", "Tony Pollard"),
        (69, 6, 3, "WR", "Jerry Jeudy"),
        (70, 6, 2, "RB", "Zamir White"),
        (71, 6, 1, "RB", "Rhamondre Stevenson"),
    ]

    # --- the player universe -----------------------------------------------
    # (name, position, team, adp, is_rookie, early_target_share)
    drafted_players = [
        ("Bijan Robinson", "RB", "ATL", 2, False, 0.0),
        ("Nico Collins", "WR", "HOU", 14, False, 0.26),
        ("Drake London", "WR", "ATL", 20, False, 0.27),
        ("DK Metcalf", "WR", "PIT", 45, False, 0.24),
        ("Trey McBride", "TE", "ARI", 35, False, 0.23),
        ("Jalen Hurts", "QB", "PHI", 55, False, 0.0),
        ("Luther Burden III", "WR", "CHI", 130, True, 0.15),
        ("Ollie Gordon II", "RB", "LV", 140, True, 0.0),
        ("Chris Olave", "WR", "NO", 50, False, 0.25),
        ("Jayden Daniels", "QB", "WAS", 58, False, 0.0),
        ("Kenneth Walker", "RB", "SEA", 60, False, 0.0),
        ("James Cook", "RB", "BUF", 40, False, 0.0),
        ("Aaron Jones", "RB", "MIN", 65, False, 0.0),
        ("David Njoku", "TE", "CLE", 80, False, 0.19),
        ("Chuba Hubbard", "RB", "CAR", 70, False, 0.0),
        ("Tony Pollard", "RB", "TEN", 75, False, 0.0),
        ("Jerry Jeudy", "WR", "CLE", 78, False, 0.20),
        ("Zamir White", "RB", "LV", 135, False, 0.0),
        ("Rhamondre Stevenson", "RB", "NE", 85, False, 0.0),
    ]
    available_players = [
        # PHI pass-catchers — stack my Jalen Hurts (and a premium shootout)
        ("A.J. Brown", "WR", "PHI", 15, False, 0.27),
        ("DeVonta Smith", "WR", "PHI", 40, False, 0.24),
        ("Dallas Goedert", "TE", "PHI", 110, False, 0.16),
        # SF — bring-back off PHI@SF + premium shootout
        ("Christian McCaffrey", "RB", "SF", 6, False, 0.0),
        ("George Kittle", "TE", "SF", 45, False, 0.22),
        ("Brandon Aiyuk", "WR", "SF", 70, False, 0.23),
        ("Ricky Pearsall", "WR", "SF", 120, False, 0.18),
        # BUF@MIA — 2026 premium shootout priority (not my stack)
        ("Tyreek Hill", "WR", "MIA", 30, False, 0.28),
        ("Jaylen Waddle", "WR", "MIA", 60, False, 0.24),
        ("Khalil Shakir", "WR", "BUF", 100, False, 0.21),
        ("Dalton Kincaid", "TE", "BUF", 85, False, 0.19),
        # high-floor vets — barbell insulation for my two rookies
        ("Ladd McConkey", "WR", "LAC", 40, False, 0.26),
        ("Jakobi Meyers", "WR", "LV", 125, False, 0.23),
        ("Josh Downs", "WR", "IND", 122, False, 0.24),
        # filler / contrast
        ("Rome Odunze", "WR", "CHI", 80, False, 0.21),
        ("Najee Harris", "RB", "LAC", 95, False, 0.0),
        ("Baker Mayfield", "QB", "TB", 115, False, 0.0),
        ("Tetairoa McMillan", "WR", "CAR", 90, True, 0.19),  # rookie, no barbell
        # broader pool so logging common names actually shrinks availability
        ("Saquon Barkley", "RB", "PHI", 8, False, 0.0),
        ("Garrett Wilson", "WR", "NYJ", 22, False, 0.26),
        ("Puka Nacua", "WR", "LAR", 18, False, 0.28),
        ("Josh Jacobs", "RB", "GB", 33, False, 0.0),
        ("Kyren Williams", "RB", "LAR", 44, False, 0.0),
        ("Marvin Harrison Jr.", "WR", "ARI", 36, False, 0.24),
        ("Malik Nabers", "WR", "NYG", 25, False, 0.27),
        ("Sam LaPorta", "TE", "DET", 62, False, 0.21),
        ("Travis Kelce", "TE", "KC", 72, False, 0.20),
        ("Patrick Mahomes", "QB", "KC", 68, False, 0.0),
        ("Josh Allen", "QB", "BUF", 50, False, 0.0),
        ("Terry McLaurin", "WR", "WAS", 42, False, 0.23),
        ("DJ Moore", "WR", "CHI", 55, False, 0.22),
        ("Breece Hall", "RB", "NYJ", 20, False, 0.0),
        ("Jonathan Taylor", "RB", "IND", 16, False, 0.0),
        ("Amon-Ra St. Brown", "WR", "DET", 12, False, 0.27),
        ("Deebo Samuel", "WR", "SF", 88, False, 0.19),
        ("Calvin Ridley", "WR", "TEN", 105, False, 0.22),
    ]

    # --- Week 17 environments ----------------------------------------------
    # (team, opponent, total, is_shootout, is_premium_shootout)
    environments = [
        ("PHI", "SF", 52.5, True, True),
        ("SF", "PHI", 52.5, True, True),
        ("BUF", "MIA", 51.5, True, True),
        ("MIA", "BUF", 51.5, True, True),
        ("LAC", "DEN", 44.0, False, False),
        ("LV", "KC", 46.5, False, False),
        ("IND", "JAX", 45.5, False, False),
        ("CHI", "GB", 43.5, False, False),
        ("CAR", "TB", 47.0, False, False),
        ("TB", "CAR", 47.0, False, False),
        ("HOU", "TEN", 42.0, False, False),
        ("ATL", "NO", 44.5, False, False),
    ]

    # A broad supplemental board so the pick dropdown covers ~everyone. Skips
    # names already curated above (case-insensitive); WR/TE target share is
    # derived from ADP.
    from player_pool import SUPPLEMENTAL_PLAYERS

    curated = {
        normalize_name(row[0]) for row in (*drafted_players, *available_players)
    }
    supplemental: list[tuple] = []
    for name, pos, team, adp, rookie in SUPPLEMENTAL_PLAYERS:
        if normalize_name(name) in curated:
            continue
        curated.add(normalize_name(name))
        tgt = round(max(0.14, 0.30 - adp * 0.0006), 3) if pos in ("WR", "TE") else 0.0
        supplemental.append((name, pos, team, float(adp), rookie, tgt))

    with Session(_ENGINE) as session:
        for overall, rnd, slot, pos, name in board:
            session.add(
                DraftBoard(
                    pick_overall=overall, draft_round=rnd, team_slot=slot,
                    position=pos, player_name=name,
                )
            )
        for name, pos, team, adp, rookie, tgt in drafted_players:
            session.add(
                Player(
                    name=name, position=pos, nfl_team=team, current_adp=adp,
                    is_drafted=True, is_rookie=rookie, early_season_target_share=tgt,
                )
            )
        for name, pos, team, adp, rookie, tgt in (*available_players, *supplemental):
            session.add(
                Player(
                    name=name, position=pos, nfl_team=team, current_adp=adp,
                    is_drafted=False, is_rookie=rookie, early_season_target_share=tgt,
                )
            )
        for team, opp, total, shootout, premium in environments:
            session.add(
                GameEnvironment(
                    nfl_team=team, opponent=opp, week17_game_total=total,
                    is_shootout=shootout, is_premium_shootout=premium,
                )
            )
        session.commit()


# --------------------------------------------------------------------------- #
# MCP server
# --------------------------------------------------------------------------- #

from mcp.server.fastmcp import FastMCP  # noqa: E402  (import here to keep CLI light)

mcp = FastMCP("underdog-best-ball")


@mcp.tool()
def get_current_strategy_state(user_id: int = USER_ID_ME) -> dict:
    """Return the full best-ball strategy snapshot for a drafter.

    Evaluates the roster (``RosterNode``) for ``user_id`` (default ``0`` = You)
    against the 2026 "RB Return to Power" meta: which structural archetype the
    roster has committed to, live Avalanche-Fade weighting from the draft board,
    final-roster compliance, and a ranked next-pick recommendation.
    """
    init_db()
    engine = RosterStrategyEngine(user_id=user_id)
    return engine.strategy_state()


@mcp.tool()
def get_player_recommendations(user_id: int = USER_ID_ME, top_n: int = 5) -> dict:
    """Return the top ``top_n`` available players to draft next.

    Scores every ``Player`` with ``is_drafted == False`` for ``user_id``
    (default ``0`` = You) by blending three weighted algorithms:

        * **CLV (40%)** — value vs ADP, exponentially decayed by ADP round.
        * **Week-17 correlation (35%)** — QB stacking, bring-back, and 2026
          premium shootout priority (PHI@SF, BUF@MIA).
        * **Barbell (25%)** — high-floor veteran insulation when the roster
          carries high-variance rookies.

    Returns the draft context, the algorithm weights, and the ranked picks with
    a per-component score breakdown and human-readable reasons.
    """
    init_db()
    engine = PlayerRecommendationEngine(user_id=user_id)
    return engine.recommend(top_n=top_n)


@mcp.tool()
def get_available_players(user_id: int = USER_ID_ME) -> dict:
    """List every undrafted player (name, position, team, ADP, rookie flag).

    Intended for pick-entry UIs (dropdowns) so opponent selections can be logged
    without free-text. Availability is board-driven for ``user_id`` (default 0).
    """
    init_db()
    return {"players": PlayerRecommendationEngine(user_id=user_id).available_players()}


# --------------------------------------------------------------------------- #
# Entrypoint
# --------------------------------------------------------------------------- #


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else "serve"

    if cmd == "seed":
        seed_demo(reset=True)
        print(f"Seeded demo draft at {DB_PATH}")
        return 0

    if cmd == "selftest":
        init_db()
        engine = RosterStrategyEngine(user_id=USER_ID_ME)
        print(json.dumps(engine.strategy_state(), indent=2))
        return 0

    if cmd == "recommend":
        init_db()
        engine = PlayerRecommendationEngine(user_id=USER_ID_ME)
        print(json.dumps(engine.recommend(top_n=5), indent=2))
        return 0

    # Default: run the MCP server over stdio.
    init_db()
    mcp.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
