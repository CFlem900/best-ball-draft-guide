"""
HTTP bridge for the Underdog Best Ball backend.
=================================================

The core backend (`server.py`) speaks MCP over stdio, which a browser cannot
call directly. This thin FastAPI app re-exposes the same engines as plain JSON
endpoints so the Vite/React frontend can talk to it over HTTP:

    GET  /get_draft_board
    GET  /get_player_recommendations?user_id&top_n
    GET  /get_current_strategy_state?user_id
    POST /log_pick   { player_id, selector_id, position? }

It reuses the exact engine objects and SQLite store from `server.py` — no logic
is duplicated. Response shapes match the frontend's TypeScript types 1:1.

Run::

    .venv/Scripts/python.exe http_bridge.py            # serves on :8000
    .venv/Scripts/python.exe http_bridge.py --port 9000
"""

from __future__ import annotations

import argparse
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlmodel import Session, select

import server
from server import (
    DB_PATH,
    DraftBoard,
    LEAGUE_SIZE,
    Player,
    PlayerRecommendationEngine,
    POSITIONS,
    RosterStrategyEngine,
    USER_ID_ME,
    _ENGINE,
    init_db,
    normalize_name,
    seed_demo,
)

@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Ensure the store exists and has a draft to serve on first run."""
    init_db()
    with Session(_ENGINE) as session:
        has_rows = session.exec(select(DraftBoard.id).limit(1)).first() is not None
    if not has_rows:
        seed_demo(reset=False)
    yield


app = FastAPI(
    title="Underdog Best Ball — HTTP Bridge",
    version="1.0.0",
    lifespan=lifespan,
)

# The frontend dev server runs on a different origin (Vite :5173). Allow local
# cross-origin calls; tighten `allow_origins` for any non-local deployment.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------------------------------- #
# Read endpoints — thin wrappers over the engines
# --------------------------------------------------------------------------- #


@app.get("/")
def root() -> dict:
    return {
        "service": "underdog-best-ball-bridge",
        "db": str(DB_PATH),
        "endpoints": [
            "/get_draft_board",
            "/get_player_recommendations?user_id&top_n",
            "/get_current_strategy_state?user_id",
            "POST /log_pick",
        ],
    }


@app.get("/get_draft_board")
def get_draft_board() -> list[dict]:
    """Every pick in the room, in overall order (frontend `DraftPick[]`)."""
    with Session(_ENGINE) as session:
        rows = session.exec(
            select(DraftBoard).order_by(DraftBoard.pick_overall)
        ).all()
    return [
        {
            "pick_overall": r.pick_overall,
            "draft_round": r.draft_round,
            "team_slot": r.team_slot,
            "position": r.position,
            "player_name": r.player_name,
        }
        for r in rows
    ]


@app.get("/get_player_recommendations")
def get_player_recommendations(user_id: int = USER_ID_ME, top_n: int = 5) -> dict:
    """Top-N available players — mirrors the MCP tool of the same name."""
    return PlayerRecommendationEngine(user_id=user_id).recommend(top_n=top_n)


@app.get("/get_current_strategy_state")
def get_current_strategy_state(user_id: int = USER_ID_ME) -> dict:
    """Roster-structure snapshot — mirrors the MCP tool of the same name."""
    return RosterStrategyEngine(user_id=user_id).strategy_state()


@app.get("/get_available_players")
def get_available_players(user_id: int = USER_ID_ME) -> list[dict]:
    """Every undrafted player (for the pick-entry dropdown), ADP-sorted."""
    return PlayerRecommendationEngine(user_id=user_id).available_players()


# --------------------------------------------------------------------------- #
# Write endpoint — log a selection
# --------------------------------------------------------------------------- #


class LogPickBody(BaseModel):
    """Payload the DraftController posts to record a selection."""

    player_id: str          # player name (or backend id)
    selector_id: int        # team slot making the pick (0 == You)
    position: Optional[str] = None  # QB/RB/WR/TE; resolved from Player if omitted


def _next_overall(session: Session) -> int:
    latest = session.exec(
        select(DraftBoard.pick_overall).order_by(DraftBoard.pick_overall.desc())
    ).first()
    return (latest or 0) + 1


def _round_of(overall: int) -> int:
    return ((max(overall, 1) - 1) // LEAGUE_SIZE) + 1


@app.post("/log_pick")
def log_pick(body: LogPickBody) -> dict:
    """Append a selection to the board and mark the player drafted.

    Position is taken from the body when supplied, else resolved from the
    ``Player`` table by name. The pick is appended at the next overall slot and
    attributed to ``selector_id``.
    """
    name = body.player_id.strip()
    if not name:
        raise HTTPException(status_code=422, detail="player_id is required")

    with Session(_ENGINE) as session:
        # Resolve the player's canonical row (case/whitespace-insensitive).
        key = normalize_name(name)
        player = next(
            (
                p
                for p in session.exec(select(Player)).all()
                if normalize_name(p.name) == key
            ),
            None,
        )

        position = (body.position or (player.position if player else None) or "").upper()
        if position not in POSITIONS:
            raise HTTPException(
                status_code=422,
                detail=(
                    f"position required and must be one of {list(POSITIONS)} "
                    f"(unknown player '{name}')"
                ),
            )

        overall = _next_overall(session)
        pick = DraftBoard(
            pick_overall=overall,
            draft_round=_round_of(overall),
            team_slot=body.selector_id,
            position=position,
            player_name=name,
        )
        session.add(pick)
        if player is not None:
            player.is_drafted = True
            session.add(player)
        session.commit()
        session.refresh(pick)

        board_size = session.exec(select(DraftBoard.id)).all()

    return {
        "ok": True,
        "pick": {
            "pick_overall": pick.pick_overall,
            "draft_round": pick.draft_round,
            "team_slot": pick.team_slot,
            "position": pick.position,
            "player_name": pick.player_name,
        },
        "board_size": len(board_size),
    }


# --------------------------------------------------------------------------- #
# Entrypoint
# --------------------------------------------------------------------------- #


def main() -> None:
    parser = argparse.ArgumentParser(description="Underdog Best Ball HTTP bridge")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--reload", action="store_true")
    args = parser.parse_args()

    import uvicorn

    # `server:_ENGINE` etc. are already imported; run this module's `app`.
    uvicorn.run(
        "http_bridge:app" if args.reload else app,
        host=args.host,
        port=args.port,
        reload=args.reload,
        log_level="info",
    )
    # Reference imported symbol to keep linters quiet about the re-export.
    _ = server


if __name__ == "__main__":
    main()
