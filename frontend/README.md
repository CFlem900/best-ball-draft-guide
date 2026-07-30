# Underdog Best Ball Draft Assistant — Frontend

A terminal-style, high-information-density dark dashboard (React 19 + TypeScript
+ Vite 8 + Tailwind v4) for making fast draft decisions under a 30-second clock.

## Run

```powershell
npm install
npm run dev      # http://localhost:5173
npm run build    # tsc -b && vite build
```

## Layout

```
┌───────────────────────────────┬──────────────────┐
│ DraftGrid (12 × 18 snake)     │ RecommendationPanel
│                               │  (top 5, catalyst │
├───────────────┬───────────────┤   badges, score   │
│ RosterTracker │ DraftController│   breakdown)      │
└───────────────┴───────────────┴──────────────────┘
```

## Components (`src/components/`)

- **`DraftGrid.tsx`** — 12×18 snake board. Cells color-coded by position
  (QB pink, RB green, WR blue, TE orange); my slot column and the on-the-clock
  cell are highlighted (the clock cell pulses).
- **`RecommendationPanel.tsx`** — consumes `get_player_recommendations`; each of
  the top 5 shows name / position / team / ADP, a **catalyst badge** naming the
  engine's primary driver (CLV Alpha · Week 17 Correlation · Barbell Veteran
  Bridge), a stacked weighted-score bar, and the engine's reasons. Each card has
  a **`✕ taken`** button — one click logs that player as drafted so they drop out
  and the list re-ranks (the "an opponent grabbed my target" flow).
- **`RosterTracker.tsx`** — positional counts (1 QB / 2 RB / 4 WR / 0 TE) plus a
  live build-trajectory readout ("Current Build: Hero RB Archetype"), avalanche
  / compliance signals, and pending requirements.
- **`DraftController.tsx`** — quick-entry form to log picks: pick a player from
  the **available-pool dropdown** (grouped by position, ADP-sorted; position is
  auto-derived), choose a selector slot, submit. Posts to the backend and
  applies an optimistic local update so the grid/roster move instantly.

## Backend integration

The Python backend (`../backend/server.py`) is an **MCP stdio** server, which a
browser can't call directly. The client (`src/api/client.ts`) targets an
optional **HTTP bridge** re-exposing the same tools as JSON:

```
GET  {BASE}/get_draft_board
GET  {BASE}/get_player_recommendations?user_id&top_n
GET  {BASE}/get_current_strategy_state?user_id
GET  {BASE}/get_available_players?user_id
POST {BASE}/log_pick   { player_id, selector_id, position }
```

Set the bridge URL with `VITE_API_BASE` (default `http://localhost:8000`).
**Without a bridge the dashboard runs fully on seeded mock data** matching the
backend's exact JSON shapes — the status LED shows `MOCK MODE` vs `BACKEND LIVE`.
