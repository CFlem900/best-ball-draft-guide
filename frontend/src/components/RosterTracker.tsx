/**
 * RosterTracker — my roster's positional counts + live build trajectory.
 *
 * Counts are derived from the live board (so they update the instant a pick is
 * logged); the build trajectory is predicted client-side (mirroring the backend
 * resolver) with the backend's committed archetype shown alongside when available.
 */
import type { Position, RosterPick, StrategyState } from '../types'
import { POSITIONS } from '../types'
import { POSITION_STYLES } from '../lib/positions'
import { countPositions, predictArchetype, TOTAL_ROUNDS } from '../lib/draft'

interface RosterTrackerProps {
  myPicks: RosterPick[]
  strategy: StrategyState | null
}

export function RosterTracker({ myPicks, strategy }: RosterTrackerProps) {
  const counts = countPositions(myPicks)
  const predicted = predictArchetype(myPicks)
  const drafted = myPicks.length
  const remaining = TOTAL_ROUNDS - drafted
  const compliance = strategy?.compliance
  const avalanche = strategy?.avalanche_fade

  return (
    <section className="flex flex-col gap-2 rounded border border-term-line bg-term-panel p-3">
      <header className="flex items-center justify-between">
        <h2 className="text-[11px] font-semibold uppercase tracking-widest text-term-bright">
          My Roster
        </h2>
        <span className="text-[10px] tabular-nums text-term-dim">
          {drafted}/{TOTAL_ROUNDS} · {remaining} left
        </span>
      </header>

      {/* Positional count line: 1 QB / 2 RB / 4 WR / 0 TE */}
      <div className="flex items-stretch gap-1.5">
        {POSITIONS.map((pos) => (
          <PosCount key={pos} pos={pos} count={counts[pos]} compliance={compliance} />
        ))}
      </div>

      {/* Build trajectory readout */}
      <div className="rounded border border-term-grid bg-term-panel2 p-2">
        <div className="flex items-center gap-2">
          <span className="text-[10px] uppercase tracking-wide text-term-dim">
            Current build
          </span>
          <span className="rounded bg-term-accent/15 px-1.5 py-0.5 text-[11px] font-bold uppercase tracking-wide text-term-accent">
            {predicted.path} Archetype
          </span>
        </div>
        <p className="mt-1 text-[10px] leading-snug text-term-muted">
          {predicted.reasoning}
        </p>
        {strategy && strategy.archetype.path !== predicted.path && (
          <p className="mt-1 text-[9px] text-term-dim">
            backend committed: {strategy.archetype.path}
          </p>
        )}
      </div>

      {/* Signals row */}
      <div className="flex flex-wrap gap-1.5">
        {avalanche?.avalanche_detected && (
          <Signal tone="warn" label={`Avalanche: ${avalanche.faded_positions.join('/')} run — fade`} />
        )}
        {compliance && !compliance.compliant && (
          <Signal tone="bad" label={`${compliance.violations.length} compliance violation(s)`} />
        )}
        {compliance?.compliant && <Signal tone="good" label="Structure compliant" />}
      </div>

      {/* Pending requirements */}
      {compliance && compliance.pending_requirements.length > 0 && (
        <ul className="space-y-0.5">
          {compliance.pending_requirements.map((req) => (
            <li key={req} className="flex gap-1 text-[9px] text-term-dim">
              <span className="text-term-warn">›</span>
              {req}
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

function PosCount({
  pos,
  count,
  compliance,
}: {
  pos: Position
  count: number
  compliance?: StrategyState['compliance']
}) {
  const style = POSITION_STYLES[pos]
  const rule = compliance?.per_position[pos]
  return (
    <div
      className={`flex flex-1 flex-col items-center rounded border px-1 py-1.5 ${style.cell}`}
      title={rule ? `min ${rule.min} / max ${rule.max}` : undefined}
    >
      <span className="text-[18px] font-bold leading-none tabular-nums">{count}</span>
      <span className="mt-0.5 text-[9px] font-semibold uppercase tracking-wide">
        {pos}
      </span>
      {rule && (
        <span className="mt-0.5 text-[8px] tabular-nums opacity-70">
          {rule.min}-{rule.max}
        </span>
      )}
    </div>
  )
}

function Signal({ tone, label }: { tone: 'good' | 'warn' | 'bad'; label: string }) {
  const cls = {
    good: 'bg-term-good/15 text-term-good border-term-good/30',
    warn: 'bg-term-warn/15 text-term-warn border-term-warn/30',
    bad: 'bg-term-bad/15 text-term-bad border-term-bad/30',
  }[tone]
  return (
    <span className={`rounded border px-1.5 py-0.5 text-[9px] font-medium ${cls}`}>
      {label}
    </span>
  )
}

export default RosterTracker
