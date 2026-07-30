/**
 * Underdog Best Ball Draft Assistant — dashboard shell.
 *
 * Terminal-style, high-density layout for fast decisions under a 30s clock:
 *   ┌───────────────────────────┬──────────────────┐
 *   │ DraftGrid (12×18)         │ Recommendations  │
 *   ├───────────────────────────┤ (top 5)          │
 *   │ RosterTracker · Controller│                  │
 *   └───────────────────────────┴──────────────────┘
 *
 * The board is the single source of truth for the live view. Logging a pick
 * (via the controller, or "✕ taken" on a recommendation) updates it
 * optimistically, then reconciles with the backend and re-pulls recommendations
 * + strategy so every panel reacts instantly.
 */
import { useCallback, useEffect, useMemo, useState } from 'react'
import DraftGrid from './components/DraftGrid'
import RecommendationPanel from './components/RecommendationPanel'
import RosterTracker from './components/RosterTracker'
import DraftController from './components/DraftController'
import {
  fetchAvailablePlayers,
  fetchDraftBoard,
  fetchRecommendations,
  fetchStrategyState,
  logPick,
} from './api/client'
import type { LogPickResult } from './api/client'
import { cellForOverall, rosterFromBoard } from './lib/draft'
import type {
  AvailablePlayer,
  DraftPick,
  LogPickRequest,
  Recommendation,
  RecommendationResponse,
  StrategyState,
} from './types'

const MY_SLOT = 0

function App() {
  const [board, setBoard] = useState<DraftPick[]>([])
  const [recs, setRecs] = useState<RecommendationResponse | null>(null)
  const [strategy, setStrategy] = useState<StrategyState | null>(null)
  const [available, setAvailable] = useState<AvailablePlayer[]>([])
  const [live, setLive] = useState({ recs: false, strategy: false, board: false })
  const [loadingRecs, setLoadingRecs] = useState(true)

  const loadBoard = useCallback(async () => {
    const { data, live: isLive } = await fetchDraftBoard()
    setBoard(data)
    setLive((s) => ({ ...s, board: isLive }))
  }, [])

  const loadStrategy = useCallback(async () => {
    const { data, live: isLive } = await fetchStrategyState(MY_SLOT)
    setStrategy(data)
    setLive((s) => ({ ...s, strategy: isLive }))
  }, [])

  const loadRecs = useCallback(async () => {
    setLoadingRecs(true)
    const { data, live: isLive } = await fetchRecommendations(MY_SLOT, 5)
    setRecs(data)
    setLive((s) => ({ ...s, recs: isLive }))
    setLoadingRecs(false)
  }, [])

  const loadAvailable = useCallback(async () => {
    const { data } = await fetchAvailablePlayers(MY_SLOT)
    setAvailable(data)
  }, [])

  useEffect(() => {
    void loadBoard()
    void loadStrategy()
    void loadRecs()
    void loadAvailable()
  }, [loadBoard, loadStrategy, loadRecs, loadAvailable])

  const currentPick = recs?.context.current_pick_number ?? board.length + 1
  const onClockSlot = cellForOverall(currentPick).slot
  const myPicks = useMemo(() => rosterFromBoard(board, MY_SLOT), [board])

  /** The single log-pick path: optimistic board update → backend → reconcile. */
  const handleLogPick = useCallback(
    async (req: LogPickRequest): Promise<LogPickResult> => {
      const key = req.player_id.trim().toLowerCase()
      setBoard((prev) => {
        const nextOverall =
          prev.reduce((m, p) => Math.max(m, p.pick_overall), 0) + 1
        const round = cellForOverall(nextOverall).round
        // Drop any prior entry for this player, then append the new pick.
        const without = prev.filter(
          (p) => p.player_name.trim().toLowerCase() !== key,
        )
        return [
          ...without,
          {
            pick_overall: nextOverall,
            draft_round: round,
            team_slot: req.selector_id,
            position: req.position,
            player_name: req.player_id.trim(),
          },
        ]
      })
      const result = await logPick(req)
      // Reconcile with backend truth and refresh intelligence + the pool.
      await Promise.all([loadBoard(), loadRecs(), loadStrategy(), loadAvailable()])
      return result
    },
    [loadBoard, loadRecs, loadStrategy, loadAvailable],
  )

  /** "✕ taken": a recommended player was drafted by whoever is on the clock. */
  const handleMarkTaken = useCallback(
    (rec: Recommendation) =>
      void handleLogPick({
        player_id: rec.player,
        selector_id: onClockSlot,
        position: rec.position,
      }),
    [handleLogPick, onClockSlot],
  )

  const anyLive = live.recs || live.strategy || live.board

  return (
    <div className="min-h-screen bg-term-bg text-term-text">
      {/* Top status bar */}
      <header className="flex items-center justify-between border-b border-term-line bg-term-panel px-4 py-2">
        <div className="flex items-baseline gap-3">
          <span className="text-[13px] font-bold uppercase tracking-[0.2em] text-term-bright">
            UD<span className="text-term-accent">·</span>BESTBALL
          </span>
          <span className="text-[10px] uppercase tracking-widest text-term-dim">
            Draft Assistant
          </span>
        </div>
        <div className="flex items-center gap-4 text-[10px]">
          {strategy && (
            <span className="text-term-dim">
              meta:{' '}
              <span className="text-term-muted">{strategy.meta.label}</span>
            </span>
          )}
          <span className="flex items-center gap-1.5">
            <span
              className={[
                'h-2 w-2 rounded-full',
                anyLive ? 'bg-term-good' : 'bg-term-warn',
              ].join(' ')}
            />
            <span className={anyLive ? 'text-term-good' : 'text-term-warn'}>
              {anyLive ? 'BACKEND LIVE' : 'MOCK MODE'}
            </span>
          </span>
        </div>
      </header>

      {/* Main grid: left board+controls, right recommendations */}
      <main className="grid gap-3 p-3 lg:grid-cols-[minmax(0,1fr)_340px]">
        <div className="flex min-w-0 flex-col gap-3">
          <div className="h-[62vh] min-h-[420px]">
            <DraftGrid board={board} mySlot={MY_SLOT} currentPick={currentPick} />
          </div>
          <div className="grid gap-3 md:grid-cols-2">
            <RosterTracker myPicks={myPicks} strategy={strategy} />
            <DraftController
              currentPick={currentPick}
              available={available}
              onLogPick={handleLogPick}
            />
          </div>
        </div>

        <div className="h-[calc(100vh-5rem)] lg:sticky lg:top-3">
          <RecommendationPanel
            data={recs}
            loading={loadingRecs}
            live={live.recs}
            onRefresh={loadRecs}
            onMarkTaken={handleMarkTaken}
          />
        </div>
      </main>
    </div>
  )
}

export default App
