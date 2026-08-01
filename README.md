# Best Ball Draft Guide

[![CI](https://github.com/CFlem900/best-ball-draft-guide/actions/workflows/ci.yml/badge.svg)](https://github.com/CFlem900/best-ball-draft-guide/actions/workflows/ci.yml)

A real-time draft assistant for Underdog Best Ball fantasy drafts: a Python strategy engine that grades your in-progress draft against historically-successful roster structures and recommends the next pick — served to both an MCP client (Claude Desktop) and a terminal-style React dashboard from **one engine, two transports**.

```
┌─────────────────────────────┐        MCP (stdio)         ┌──────────────────┐
│  backend/server.py           │ ◀───────────────────────── │  Claude Desktop  │
│  RosterStrategyEngine        │                            └──────────────────┘
│  PlayerRecommendationEngine  │        JSON (HTTP)         ┌──────────────────┐
│  SQLModel → SQLite           │ ◀── backend/http_bridge.py │  React dashboard │
└─────────────────────────────┘                            └──────────────────┘
```

The HTTP bridge is a thin FastAPI adapter over the exact same engine objects the MCP tools use, so the browser path and the MCP path can't diverge.

## Try it in 30 seconds (no backend needed)

```bash
cd frontend && npm install && npm run dev    # http://localhost:5173
```

The frontend is **offline-first**: every API response is typed as live-or-mock (`Sourced<T>`), bundled mock data mirrors the backend's exact JSON shapes, and a status LED in the header shows `BACKEND LIVE` vs `MOCK MODE`. To run against the real engine:

```bash
cd backend && python -m venv .venv && .venv/Scripts/pip install -r requirements.txt
.venv/Scripts/python http_bridge.py          # http://localhost:8000
```

## What the engine does

- **Archetype detection** — reads the first four picks and resolves your committed build path (Hero RB / Zero RB / Elite TE / Robust RB), then enforces that archetype's structural constraints for the rest of the draft.
- **Pick scoring** — blends three normalized signals: closing-line value vs ADP (exponentially decayed by round), Week-17 stack/bring-back correlation with premium-shootout priority, and a barbell rule that insulates high-variance rookies with high-floor veterans.
- **Avalanche-fade detection** — watches the tail of the draft board for positional runs and shifts recommendation weight away from the position being run on.
- **Compliance** — validates the final 18-round roster (positional ranges plus the active archetype's caps) and flags violations, pending requirements, and feasibility.

Full engine documentation: [backend/README.md](backend/README.md) · frontend details: [frontend/README.md](frontend/README.md)

## Stack

Python · FastAPI · SQLModel/SQLite · MCP (Model Context Protocol) — React 19 · TypeScript (strict) · Vite · Tailwind v4.

## Tests

```bash
cd backend && .venv/Scripts/pip install -r requirements-dev.txt
.venv/Scripts/python -m pytest test_strategy_engine.py test_recommendation_engine.py
```

25 unit tests with hand-computed expected values covering archetype resolution, the three scoring components, avalanche thresholds, and the invariant that weighted component scores sum to the reported total.
