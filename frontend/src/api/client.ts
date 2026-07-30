/**
 * Typed backend client.
 *
 * The Python backend (`backend/server.py`) is an MCP **stdio** server, which a
 * browser can't call directly. This client targets an optional HTTP bridge that
 * re-exposes the same tools as JSON endpoints:
 *
 *     GET  {BASE}/get_draft_board
 *     GET  {BASE}/get_player_recommendations?user_id&top_n
 *     GET  {BASE}/get_current_strategy_state?user_id
 *     POST {BASE}/log_pick   { player_id, selector_id }
 *
 * Set the bridge URL with `VITE_API_BASE` (default `http://localhost:8000`).
 * Every call falls back to the seeded mock data when the bridge is unreachable,
 * so the dashboard stays fully usable offline. Responses are wrapped in
 * `Sourced<T>` (`live: true` = came from the backend).
 */
import type {
  AvailablePlayer,
  DraftPick,
  LogPickRequest,
  RecommendationResponse,
  Sourced,
  StrategyState,
} from '../types'
import {
  MOCK_AVAILABLE,
  MOCK_BOARD,
  MOCK_RECOMMENDATIONS,
  MOCK_STRATEGY,
} from './mockData'

const BASE: string =
  (import.meta.env.VITE_API_BASE as string | undefined)?.replace(/\/$/, '') ??
  'http://localhost:8000'

const TIMEOUT_MS = 2500

async function getJson<T>(path: string): Promise<T> {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS)
  try {
    const res = await fetch(`${BASE}${path}`, {
      signal: controller.signal,
      headers: { Accept: 'application/json' },
    })
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    return (await res.json()) as T
  } finally {
    clearTimeout(timer)
  }
}

export async function fetchDraftBoard(): Promise<Sourced<DraftPick[]>> {
  try {
    const data = await getJson<DraftPick[]>('/get_draft_board')
    return { data, live: true }
  } catch {
    return { data: MOCK_BOARD, live: false }
  }
}

export async function fetchRecommendations(
  userId = 0,
  topN = 5,
): Promise<Sourced<RecommendationResponse>> {
  try {
    const data = await getJson<RecommendationResponse>(
      `/get_player_recommendations?user_id=${userId}&top_n=${topN}`,
    )
    return { data, live: true }
  } catch {
    return { data: MOCK_RECOMMENDATIONS, live: false }
  }
}

export async function fetchAvailablePlayers(
  userId = 0,
): Promise<Sourced<AvailablePlayer[]>> {
  try {
    const data = await getJson<AvailablePlayer[]>(
      `/get_available_players?user_id=${userId}`,
    )
    return { data, live: true }
  } catch {
    return { data: MOCK_AVAILABLE, live: false }
  }
}

export async function fetchStrategyState(
  userId = 0,
): Promise<Sourced<StrategyState>> {
  try {
    const data = await getJson<StrategyState>(
      `/get_current_strategy_state?user_id=${userId}`,
    )
    return { data, live: true }
  } catch {
    return { data: MOCK_STRATEGY, live: false }
  }
}

export interface LogPickResult {
  ok: boolean
  /** true when the pick was applied locally because the backend was offline. */
  offline: boolean
}

export async function logPick(req: LogPickRequest): Promise<LogPickResult> {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS)
  try {
    const res = await fetch(`${BASE}/log_pick`, {
      method: 'POST',
      signal: controller.signal,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(req),
    })
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    return { ok: true, offline: false }
  } catch {
    // No bridge — the caller applies an optimistic local update instead.
    return { ok: true, offline: true }
  } finally {
    clearTimeout(timer)
  }
}

export const API_BASE = BASE
