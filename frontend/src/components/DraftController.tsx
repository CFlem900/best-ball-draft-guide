/**
 * DraftController — compact form to log a pick as opponents (or you) select.
 *
 * Pick a player from the available-pool **dropdown** (grouped by position,
 * ADP-sorted) and a selector slot; position is derived from the chosen player.
 * On submit it posts to the backend bridge (`log_pick`), or applies an
 * optimistic local update when offline. The next snake pick auto-suggests the
 * selector slot.
 */
import { useMemo, useState } from 'react'
import type { FormEvent } from 'react'
import type { AvailablePlayer, LogPickRequest, Position } from '../types'
import { POSITIONS } from '../types'
import type { LogPickResult } from '../api/client'
import { POSITION_STYLES } from '../lib/positions'
import { LEAGUE_SIZE, cellForOverall } from '../lib/draft'

interface DraftControllerProps {
  /** The overall pick on the clock — used to auto-suggest the selector slot. */
  currentPick: number
  /** Undrafted players to choose from (already ADP-sorted from the backend). */
  available: AvailablePlayer[]
  /** Shared log path (optimistic board update + backend reconcile). */
  onLogPick: (req: LogPickRequest) => Promise<LogPickResult>
}

export function DraftController({
  currentPick,
  available,
  onLogPick,
}: DraftControllerProps) {
  const suggested = cellForOverall(currentPick)
  const [playerName, setPlayerName] = useState('')
  const [selector, setSelector] = useState<number>(suggested.slot)
  const [busy, setBusy] = useState(false)
  const [flash, setFlash] = useState<{ tone: 'ok' | 'err'; msg: string } | null>(null)

  const selected = useMemo(
    () => available.find((p) => p.name === playerName) ?? null,
    [available, playerName],
  )

  // Options grouped by position, ADP-sorted within each group.
  const grouped = useMemo(() => {
    const by: Record<Position, AvailablePlayer[]> = { QB: [], RB: [], WR: [], TE: [] }
    for (const p of available) by[p.position].push(p)
    for (const pos of POSITIONS) by[pos].sort((a, b) => a.current_adp - b.current_adp)
    return by
  }, [available])

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (!selected) {
      setFlash({ tone: 'err', msg: 'Select a player' })
      return
    }
    setBusy(true)
    const req: LogPickRequest = {
      player_id: selected.name,
      selector_id: selector,
      position: selected.position,
    }
    const result = await onLogPick(req)
    setFlash({
      tone: 'ok',
      msg: result.offline
        ? `Logged locally: ${selected.name} → slot ${selector + 1}`
        : `Logged: ${selected.name} → slot ${selector + 1}`,
    })
    setPlayerName('')
    setBusy(false)
  }

  return (
    <section className="rounded border border-term-line bg-term-panel p-3">
      <header className="mb-2 flex items-center justify-between">
        <h2 className="text-[11px] font-semibold uppercase tracking-widest text-term-bright">
          Log Pick
        </h2>
        <span className="text-[10px] tabular-nums text-term-dim">
          clock #{currentPick} · slot {suggested.slot + 1} · {available.length} avail
        </span>
      </header>

      <form onSubmit={submit} className="flex flex-col gap-2">
        <label className="flex flex-col gap-1">
          <span className="text-[9px] uppercase tracking-wide text-term-dim">
            Player
          </span>
          <select
            value={playerName}
            onChange={(e) => setPlayerName(e.target.value)}
            className="rounded border border-term-grid bg-term-bg px-2 py-1.5 text-[12px] text-term-bright focus:border-term-accent focus:outline-none"
          >
            <option value="">— select available player —</option>
            {POSITIONS.map((pos) =>
              grouped[pos].length ? (
                <optgroup key={pos} label={pos}>
                  {grouped[pos].map((p) => (
                    <option key={p.name} value={p.name}>
                      {p.name} · {p.nfl_team} · ADP {p.current_adp}
                      {p.is_rookie ? ' · R' : ''}
                    </option>
                  ))}
                </optgroup>
              ) : null,
            )}
          </select>
        </label>

        <div className="grid grid-cols-2 gap-2">
          <label className="flex flex-col gap-1">
            <span className="text-[9px] uppercase tracking-wide text-term-dim">
              Selector ID (slot)
            </span>
            <select
              value={selector}
              onChange={(e) => setSelector(Number(e.target.value))}
              className="rounded border border-term-grid bg-term-bg px-2 py-1.5 text-[12px] text-term-bright focus:border-term-accent focus:outline-none"
            >
              {Array.from({ length: LEAGUE_SIZE }, (_, i) => i).map((s) => (
                <option key={s} value={s}>
                  {s === 0 ? 'Slot 1 (YOU)' : `Slot ${s + 1}`}
                </option>
              ))}
            </select>
          </label>

          <div className="flex flex-col gap-1">
            <span className="text-[9px] uppercase tracking-wide text-term-dim">
              Position
            </span>
            {/* Position is derived from the chosen player. */}
            <div className="flex h-full items-center rounded border border-term-grid bg-term-bg px-2">
              {selected ? (
                <span
                  className={`rounded border px-1.5 py-0.5 text-[11px] font-bold ${POSITION_STYLES[selected.position].cell}`}
                >
                  {selected.position}
                </span>
              ) : (
                <span className="text-[11px] text-term-dim">auto</span>
              )}
            </div>
          </div>
        </div>

        <button
          type="submit"
          disabled={busy || !selected}
          className="mt-1 rounded bg-term-accent/20 py-1.5 text-[11px] font-bold uppercase tracking-widest text-term-accent transition-colors hover:bg-term-accent/30 disabled:opacity-40"
        >
          {busy ? 'Logging…' : '⏎ Log Selection'}
        </button>
      </form>

      {flash && (
        <p
          className={[
            'mt-2 text-[10px]',
            flash.tone === 'ok' ? 'text-term-good' : 'text-term-bad',
          ].join(' ')}
        >
          {flash.msg}
        </p>
      )}
    </section>
  )
}

export default DraftController
