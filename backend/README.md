# Underdog Best Ball Draft Assistant — Backend

A local desktop strategy engine + MCP server that grades an in-progress
Underdog Best Ball draft against historically-successful roster structures,
tuned for the 2026 **"RB Return to Power"** meta.

## Setup

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python server.py seed        # create + seed underdog_meta.db
```

## Run modes

| Command | Purpose |
| --- | --- |
| `python server.py seed`      | (Re)create and seed a demo draft into `underdog_meta.db`. |
| `python server.py selftest`  | Print the full roster-strategy snapshot as JSON (no MCP). |
| `python server.py recommend` | Print the top-5 player recommendations as JSON (no MCP). |
| `python server.py`           | Run the MCP server over stdio (default). |
| `python http_bridge.py`      | Run the HTTP bridge for the frontend (serves on :8000). |

## HTTP bridge (for the frontend)

`server.py` speaks MCP over stdio, which a browser can't call. `http_bridge.py`
is a thin FastAPI app that re-exposes the same engines as JSON (with CORS), so
the Vite/React frontend can reach them:

```powershell
.venv\Scripts\python http_bridge.py            # http://127.0.0.1:8000
.venv\Scripts\python http_bridge.py --port 9000 --reload
```

| Endpoint | Returns |
| --- | --- |
| `GET /get_draft_board` | every pick (frontend `DraftPick[]`) |
| `GET /get_player_recommendations?user_id&top_n` | top-N picks |
| `GET /get_current_strategy_state?user_id` | roster-structure snapshot |
| `GET /get_available_players?user_id` | undrafted pool (for the pick dropdown) |
| `POST /log_pick` `{player_id, selector_id, position?}` | append a selection |

It seeds the demo draft on first run if the DB is empty. Point the frontend at
it with `VITE_API_BASE` (defaults to `http://localhost:8000`).

## Data model (SQLModel → `underdog_meta.db`)

- **`DraftBoard`** — the **single source of truth**: every pick in the room, in
  overall order, tagged with `team_slot`. The Avalanche-Fade detector watches
  its tail for positional runs; every team's roster is derived from it.
- **`RosterNode`** — a **read-model** (not a table) projected from `DraftBoard`
  via `team_slot == user_id`. You are `user_id = 0`.
- **`Player`** — the player universe (~155 players): a handful of tuned demo
  anchors plus a broad board from `player_pool.py`, each with `current_adp`,
  `nfl_team`, `is_rookie`, projected `early_season_target_share`, and an
  `is_drafted` flag. Availability is **board-driven**: a player drops from
  recommendations / the pick dropdown when `is_drafted` is set *or* their name
  appears on the `DraftBoard` (matched case/whitespace-insensitively), so
  logging a pick reliably removes them.
- **`GameEnvironment`** — per-team Week 17 matchup context (`opponent`, implied
  total, shootout flags) driving stacking / bring-back / shootout scoring.

## `PlayerRecommendationEngine`

Scores every available player and returns the top 5, blending three normalized
algorithms:

- **CLV (40%)** — value vs ADP (`current_pick_number - current_adp`, the
  value-positive orientation), exponentially decayed by the player's **ADP
  round** so an early-round discount outweighs the same discount on a late dart.
- **Week-17 correlation (35%)** — a heavy multiplier for available WR/TE that
  **stack** a rostered QB, a secondary **bring-back** multiplier for that QB's
  Week-17 opponent, and top priority for the 2026 **premium shootouts**
  (PHI @ SF, BUF @ MIA).
- **Barbell / rookie insulation (25%)** — when the roster carries high-variance
  rookies, a floor multiplier for high-floor early-season veterans (Ladd
  McConkey, Jakobi Meyers, Josh Downs, or any vet over the target-share floor).

## MCP tools

- `get_current_strategy_state(user_id=0)` — the assembled snapshot: roster
  shape, committed archetype, live avalanche-fade weights, compliance report,
  and a ranked next-pick recommendation.
- `get_player_recommendations(user_id=0, top_n=5)` — ranked next picks with a
  per-component score breakdown and human-readable reasons.
- `get_available_players(user_id=0)` — the undrafted player pool.

## `RosterStrategyEngine`

- **Archetypes** (structural constraints):
  - *Hero RB* — exactly 1 RB in Rd 1-2, 0 RBs in Rd 3-6; final hard cap 5 RBs.
  - *Zero RB* — 0 RBs in Rd 1-5; final roster requires 6-7 RBs.
  - *Elite TE* — exactly 1 TE in Rd 1-4; final hard cap exactly 2 TEs.
- **`determine_current_archetype()`** — reads the first 4 picks and resolves the
  committed path (Elite-TE > Hero-RB > Zero-RB > Robust-RB), meta-aware.
- **`detect_avalanche_fade()`** — if >5 of one position land in the last 12
  board picks, that position is faded and its recommendation weight is shifted
  to WR/TE.
- **`evaluate_compliance()`** — enforces the final roster: size 18, QB 2-3,
  WR 7-9, plus the active archetype's RB/TE caps; flags cap **violations**,
  unmet-min **pending** requirements, and global **feasibility**.

## Registering with an MCP client

To register with an MCP client (e.g. Claude Desktop), point it at the venv
Python and `server.py` using absolute paths for your checkout:

```json
{
  "mcpServers": {
    "underdog-best-ball": {
      "command": "<path-to-repo>\\backend\\.venv\\Scripts\\python.exe",
      "args": ["<path-to-repo>\\backend\\server.py"]
    }
  }
}
```

## Tests

```powershell
.venv\Scripts\python test_strategy_engine.py        # 12 checks, no DB required
.venv\Scripts\python test_recommendation_engine.py  # 13 checks (CLV/corr/barbell)
```
