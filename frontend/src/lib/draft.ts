/**
 * Snake-draft geometry + client-side archetype prediction.
 *
 * The archetype predictor mirrors the backend's `determine_current_archetype`
 * (first-four-picks logic) so the RosterTracker can update *instantly* under the
 * draft clock without a backend round-trip. The backend remains the source of
 * truth; this is a fast local echo.
 */
import type { DraftPick, Position, RosterPick } from '../types'

export const LEAGUE_SIZE = 12
export const TOTAL_ROUNDS = 18

/** Which grid cell (round, team slot) a given overall pick lands in. */
export function cellForOverall(
  overall: number,
  leagueSize = LEAGUE_SIZE,
): { round: number; slot: number } {
  const round = Math.ceil(overall / leagueSize)
  const idx = (overall - 1) % leagueSize
  // Snake: odd rounds run left→right, even rounds right→left.
  const slot = round % 2 === 1 ? idx : leagueSize - 1 - idx
  return { round, slot }
}

/** Overall pick number for a given (round, slot) in a snake draft. */
export function overallForCell(
  round: number,
  slot: number,
  leagueSize = LEAGUE_SIZE,
): number {
  const idx = round % 2 === 1 ? slot : leagueSize - 1 - slot
  return (round - 1) * leagueSize + idx + 1
}

export interface ArchetypePrediction {
  path: string
  reasoning: string
}

/**
 * Predict the structural build from the first four picks — a local echo of the
 * backend resolver (Elite TE > Hero RB > Zero RB > Robust RB).
 */
export function predictArchetype(picks: RosterPick[]): ArchetypePrediction {
  const firstFour = picks.filter((p) => p.round <= 4)
  const countInRounds = (pos: Position, lo: number, hi: number) =>
    firstFour.filter((p) => p.position === pos && p.round >= lo && p.round <= hi)
      .length

  if (firstFour.length === 0) {
    return { path: 'Undecided', reasoning: 'No picks yet — every path open.' }
  }

  const teEarly = countInRounds('TE', 1, 4)
  const rb12 = countInRounds('RB', 1, 2)
  const rb34 = countInRounds('RB', 3, 4)
  const rbEarly = countInRounds('RB', 1, 4)

  if (teEarly >= 1) {
    return {
      path: 'Elite TE',
      reasoning: 'Premium TE taken Rd 1-4 — do not draft a third TE.',
    }
  }
  if (rb12 === 1 && rb34 === 0) {
    return {
      path: 'Hero RB',
      reasoning: 'One RB anchor in Rd 1-2, none since — pivot to WR volume (cap 5 RB).',
    }
  }
  if (rbEarly === 0) {
    return {
      path: 'Zero RB',
      reasoning: 'No RB through four picks — buy 6-7 RBs in the dead zone.',
    }
  }
  if (rb12 >= 2) {
    return {
      path: 'Robust RB',
      reasoning: `${rb12} RBs in Rd 1-2 — anchor-RB build aligned with the 2026 meta.`,
    }
  }
  return {
    path: 'Undecided',
    reasoning: 'Early picks do not yet match one canonical structure.',
  }
}

/** Project my roster picks out of the full board for a given team slot. */
export function rosterFromBoard(
  board: DraftPick[],
  teamSlot: number,
): RosterPick[] {
  return board
    .filter((p) => p.team_slot === teamSlot)
    .sort((a, b) => a.pick_overall - b.pick_overall)
    .map((p) => ({
      round: p.draft_round,
      overall: p.pick_overall,
      position: p.position,
      player: p.player_name,
    }))
}

/** Positional counts for a set of picks. */
export function countPositions(
  picks: { position: Position }[],
): Record<Position, number> {
  const counts: Record<Position, number> = { QB: 0, RB: 0, WR: 0, TE: 0 }
  for (const p of picks) counts[p.position] += 1
  return counts
}
