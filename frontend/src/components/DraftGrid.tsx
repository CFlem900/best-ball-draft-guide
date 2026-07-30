/**
 * DraftGrid — a 12x18 snake-draft board.
 *
 * Columns = the 12 team slots, rows = the 18 rounds. Drafted cells are
 * color-coded by fantasy position; my slot column and the on-the-clock cell are
 * highlighted. Hovering a cell surfaces the full pick.
 */
import { useMemo, useState } from 'react'
import type { DraftPick, Position } from '../types'
import { POSITION_STYLES, abbreviatePlayer } from '../lib/positions'
import { LEAGUE_SIZE, TOTAL_ROUNDS, cellForOverall, overallForCell } from '../lib/draft'

interface DraftGridProps {
  board: DraftPick[]
  /** My team slot (0-based). Column is highlighted. */
  mySlot?: number
  /** The overall pick currently on the clock. */
  currentPick?: number
}

const ROUNDS = Array.from({ length: TOTAL_ROUNDS }, (_, i) => i + 1)
const SLOTS = Array.from({ length: LEAGUE_SIZE }, (_, i) => i)

export function DraftGrid({ board, mySlot = 0, currentPick }: DraftGridProps) {
  const [hover, setHover] = useState<DraftPick | null>(null)

  // Index picks by "round:slot" for O(1) cell lookup.
  const byCell = useMemo(() => {
    const map = new Map<string, DraftPick>()
    for (const p of board) map.set(`${p.draft_round}:${p.team_slot}`, p)
    return map
  }, [board])

  const clock = currentPick ? cellForOverall(currentPick) : null

  return (
    <section className="flex h-full flex-col overflow-hidden rounded border border-term-line bg-term-panel">
      <header className="flex items-center justify-between border-b border-term-line px-3 py-2">
        <div className="flex items-baseline gap-2">
          <h2 className="text-[11px] font-semibold uppercase tracking-widest text-term-bright">
            Draft Board
          </h2>
          <span className="text-[10px] text-term-dim">12 teams × 18 rounds</span>
        </div>
        <PositionLegend />
      </header>

      <div className="min-h-0 flex-1 overflow-auto p-2">
        <table className="w-full border-separate border-spacing-[3px]">
          <thead>
            <tr>
              <th className="w-7" />
              {SLOTS.map((slot) => (
                <th
                  key={slot}
                  className={[
                    'h-6 rounded text-center text-[10px] font-semibold tabular-nums',
                    slot === mySlot
                      ? 'bg-term-accent2/20 text-term-accent2'
                      : 'text-term-dim',
                  ].join(' ')}
                >
                  {slot === mySlot ? 'YOU' : slot + 1}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {ROUNDS.map((round) => (
              <tr key={round}>
                <th className="pr-1 text-right text-[10px] font-medium tabular-nums text-term-dim">
                  {round}
                </th>
                {SLOTS.map((slot) => {
                  const pick = byCell.get(`${round}:${slot}`) ?? null
                  const isMine = slot === mySlot
                  const isClock =
                    clock?.round === round && clock?.slot === slot
                  const overall = overallForCell(round, slot)
                  return (
                    <Cell
                      key={slot}
                      pick={pick}
                      overall={overall}
                      isMyColumn={isMine}
                      isOnClock={isClock}
                      onHover={setHover}
                    />
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <footer className="flex h-8 items-center border-t border-term-line px-3 text-[10px]">
        {hover ? (
          <span className="truncate">
            <span className={POSITION_STYLES[hover.position].text}>
              {hover.position}
            </span>{' '}
            <span className="text-term-bright">{hover.player_name}</span>
            <span className="text-term-dim">
              {' '}
              · pick #{hover.pick_overall} · slot {hover.team_slot + 1}
            </span>
          </span>
        ) : (
          <span className="text-term-dim">
            Hover a cell for pick detail · pulsing cell = on the clock
          </span>
        )}
      </footer>
    </section>
  )
}

interface CellProps {
  pick: DraftPick | null
  overall: number
  isMyColumn: boolean
  isOnClock: boolean
  onHover: (p: DraftPick | null) => void
}

function Cell({ pick, overall, isMyColumn, isOnClock, onHover }: CellProps) {
  const base =
    'h-9 rounded border text-center align-middle text-[10px] leading-tight transition-colors'

  if (isOnClock && !pick) {
    return (
      <td
        className={`${base} animate-term-pulse border-term-accent/70 bg-term-accent/15 text-term-accent`}
        title={`On the clock — pick #${overall}`}
      >
        <div className="font-bold">#{overall}</div>
        <div className="text-[8px] uppercase tracking-wide">on clock</div>
      </td>
    )
  }

  if (!pick) {
    return (
      <td
        className={[
          base,
          isMyColumn
            ? 'border-term-accent2/30 bg-term-accent2/5'
            : 'border-term-grid/60 bg-term-panel2/40',
        ].join(' ')}
      >
        <span className="text-[9px] tabular-nums text-term-dim/40">{overall}</span>
      </td>
    )
  }

  const style = POSITION_STYLES[pick.position]
  return (
    <td
      onMouseEnter={() => onHover(pick)}
      onMouseLeave={() => onHover(null)}
      className={[
        base,
        style.cell,
        'cursor-default hover:brightness-125',
        isMyColumn ? 'ring-1 ring-term-accent2/60' : '',
        isOnClock ? 'ring-2 ring-term-accent' : '',
      ].join(' ')}
      title={`${pick.position} · ${pick.player_name} · #${pick.pick_overall}`}
    >
      <div className="font-semibold uppercase">{pick.position}</div>
      <div className="truncate px-0.5 text-[9px] text-term-text">
        {abbreviatePlayer(pick.player_name)}
      </div>
    </td>
  )
}

function PositionLegend() {
  const positions: Position[] = ['QB', 'RB', 'WR', 'TE']
  return (
    <div className="flex items-center gap-2">
      {positions.map((pos) => (
        <span key={pos} className="flex items-center gap-1">
          <span className={`h-2 w-2 rounded-sm ${POSITION_STYLES[pos].dot}`} />
          <span className="text-[10px] text-term-muted">{pos}</span>
        </span>
      ))}
    </div>
  )
}

export default DraftGrid
