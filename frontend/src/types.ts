/**
 * Shared domain types.
 *
 * These mirror the JSON payloads returned by the Python backend
 * (`backend/server.py`): `get_player_recommendations`, `get_current_strategy_state`,
 * and the draft board. Keep them in sync with the SQLModel/tool shapes.
 */

export type Position = 'QB' | 'RB' | 'WR' | 'TE'

export const POSITIONS: readonly Position[] = ['QB', 'RB', 'WR', 'TE'] as const

/** One selection in the global draft board (backend `DraftBoard`). */
export interface DraftPick {
  pick_overall: number
  draft_round: number
  team_slot: number
  position: Position
  player_name: string
}

/** Per-component recommendation scores (0..1) and their weighted contributions. */
export interface ScoreComponents {
  clv: number
  correlation: number
  barbell: number
}

/** A single ranked recommendation from `get_player_recommendations`. */
export interface Recommendation {
  player: string
  position: Position
  nfl_team: string
  current_adp: number
  is_rookie: boolean
  score: number
  components: ScoreComponents
  weighted: ScoreComponents
  reasons: string[]
}

export interface RecommendationContext {
  current_pick_number: number
  current_round: number
  my_qb_teams: string[]
  bring_back_teams: string[]
  rostered_rookies: number
  available_pool: number
}

export interface RecommendationResponse {
  user_id: number
  context: RecommendationContext
  weights: ScoreComponents
  recommendations: Recommendation[]
}

/** A pick on my own roster (backend `strategy_state.roster.picks`). */
export interface RosterPick {
  round: number
  overall: number
  position: Position
  player: string
}

export interface Archetype {
  path: string
  viable_paths: string[]
  picks_evaluated: number
  reasoning: string
  meta_context: string
}

export interface PositionCompliance {
  have: number
  min: number
  max: number
  need_more: number
  at_cap: boolean
  status: 'ok' | 'pending' | 'violation'
}

export interface Compliance {
  ruleset: string
  roster_size: number
  drafted: number
  slots_remaining: number
  position_counts: Record<Position, number>
  per_position: Record<Position, PositionCompliance>
  violations: string[]
  pending_requirements: string[]
  compliant: boolean
}

export interface AvalancheFade {
  faded_positions: Position[]
  position_counts: Partial<Record<Position, number>>
  avalanche_detected: boolean
  note: string
}

export interface StrategyState {
  user_id: number
  meta: { year: number; label: string; base_weights: Record<Position, number> }
  roster: {
    size: number
    position_counts: Record<Position, number>
    picks: RosterPick[]
  }
  archetype: Archetype
  avalanche_fade: AvalancheFade
  compliance: Compliance
}

/** An undrafted player, for the pick-entry dropdown (`get_available_players`). */
export interface AvailablePlayer {
  name: string
  position: Position
  nfl_team: string
  current_adp: number
  is_rookie: boolean
}

/** Payload the DraftController posts to log an opponent (or my) selection. */
export interface LogPickRequest {
  /** Player identifier — name or backend player id. */
  player_id: string
  /** Selector identifier — the team slot (0 == You). */
  selector_id: number
  /** Position of the pick (QB/RB/WR/TE). Lets the bridge log unknown players. */
  position: Position
}

/** Wrapper marking whether data came from the live backend or the mock fallback. */
export interface Sourced<T> {
  data: T
  live: boolean
}
