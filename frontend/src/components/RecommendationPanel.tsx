/**
 * RecommendationPanel — right-hand sidebar of top-5 picks.
 *
 * Consumes `get_player_recommendations`. Each card shows name / position / team
 * / ADP, a catalyst badge naming the engine's primary driver (CLV Alpha,
 * Week 17 Correlation, Barbell Veteran Bridge), a stacked score bar of the three
 * weighted components, and the engine's own reasons.
 */
import type { Recommendation, RecommendationResponse } from '../types'
import { POSITION_STYLES, primaryCatalyst } from '../lib/positions'

interface RecommendationPanelProps {
  data: RecommendationResponse | null
  loading: boolean
  live: boolean
  onRefresh: () => void
  /** Mark a recommended player as drafted (removes them from the pool). */
  onMarkTaken: (rec: Recommendation) => void
}

export function RecommendationPanel({
  data,
  loading,
  live,
  onRefresh,
  onMarkTaken,
}: RecommendationPanelProps) {
  const ctx = data?.context
  return (
    <section className="flex h-full flex-col overflow-hidden rounded border border-term-line bg-term-panel">
      <header className="flex items-center justify-between border-b border-term-line px-3 py-2">
        <div className="flex items-center gap-2">
          <h2 className="text-[11px] font-semibold uppercase tracking-widest text-term-bright">
            Recommendations
          </h2>
          <span
            className={[
              'rounded px-1.5 py-0.5 text-[9px] font-semibold uppercase',
              live
                ? 'bg-term-good/15 text-term-good'
                : 'bg-term-warn/15 text-term-warn',
            ].join(' ')}
            title={live ? 'Served by the backend' : 'Backend offline — mock data'}
          >
            {live ? 'live' : 'mock'}
          </span>
        </div>
        <button
          type="button"
          onClick={onRefresh}
          className="rounded border border-term-line px-2 py-0.5 text-[10px] text-term-muted transition-colors hover:border-term-accent hover:text-term-accent"
        >
          ↻ refresh
        </button>
      </header>

      {ctx && (
        <div className="grid grid-cols-2 gap-x-3 gap-y-1 border-b border-term-line px-3 py-2 text-[10px]">
          <Meta label="On clock" value={`#${ctx.current_pick_number} · Rd ${ctx.current_round}`} />
          <Meta label="Pool" value={`${ctx.available_pool} avail`} />
          <Meta label="My QB" value={ctx.my_qb_teams.join(', ') || '—'} />
          <Meta label="Bring-back" value={ctx.bring_back_teams.join(', ') || '—'} />
        </div>
      )}

      <div className="min-h-0 flex-1 overflow-auto p-2">
        {loading && <div className="p-4 text-center text-[11px] text-term-dim">Scoring pool…</div>}
        {!loading && data?.recommendations.length === 0 && (
          <div className="p-4 text-center text-[11px] text-term-dim">No available players.</div>
        )}
        <ol className="flex flex-col gap-2">
          {data?.recommendations.map((rec, i) => (
            <RecCard
              key={rec.player}
              rec={rec}
              rank={i + 1}
              onMarkTaken={onMarkTaken}
            />
          ))}
        </ol>
      </div>
    </section>
  )
}

function Meta({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between">
      <span className="text-term-dim">{label}</span>
      <span className="font-medium tabular-nums text-term-text">{value}</span>
    </div>
  )
}

function RecCard({
  rec,
  rank,
  onMarkTaken,
}: {
  rec: Recommendation
  rank: number
  onMarkTaken: (rec: Recommendation) => void
}) {
  const pos = POSITION_STYLES[rec.position]
  const catalyst = primaryCatalyst(rec.weighted)
  return (
    <li className="rounded border border-term-grid bg-term-panel2 p-2 transition-colors hover:border-term-line">
      <div className="flex items-start justify-between gap-2">
        <div className="flex min-w-0 items-center gap-2">
          <span className="w-4 shrink-0 text-center text-[11px] font-bold tabular-nums text-term-dim">
            {rank}
          </span>
          <span
            className={`shrink-0 rounded border px-1 py-0.5 text-[9px] font-bold ${pos.cell}`}
          >
            {rec.position}
          </span>
          <div className="min-w-0">
            <div className="flex items-center gap-1.5">
              <span className="truncate text-[12px] font-semibold text-term-bright">
                {rec.player}
              </span>
              {rec.is_rookie && (
                <span className="shrink-0 rounded bg-term-accent/15 px-1 text-[8px] font-semibold uppercase text-term-accent">
                  R
                </span>
              )}
            </div>
            <div className="text-[10px] text-term-dim">
              {rec.nfl_team} · ADP{' '}
              <span className="tabular-nums text-term-muted">{rec.current_adp}</span>
            </div>
          </div>
        </div>
        <div className="flex shrink-0 flex-col items-end">
          <div className="text-[13px] font-bold tabular-nums text-term-bright">
            {rec.score.toFixed(3)}
          </div>
          <div className="text-[8px] uppercase tracking-wide text-term-dim">score</div>
          <button
            type="button"
            onClick={() => onMarkTaken(rec)}
            title="Mark this player drafted (removes from the pool)"
            className="mt-1 rounded border border-term-line px-1.5 py-0.5 text-[9px] text-term-dim transition-colors hover:border-term-bad hover:text-term-bad"
          >
            ✕ taken
          </button>
        </div>
      </div>

      <div className="mt-1.5">
        <span
          className={`inline-block rounded border px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-wide ${catalyst.badge}`}
          title={catalyst.blurb}
        >
          ▸ {catalyst.label}
        </span>
      </div>

      <ScoreBar weighted={rec.weighted} total={rec.score} />

      <ul className="mt-1.5 space-y-0.5">
        {rec.reasons.slice(0, 3).map((r, i) => (
          <li key={i} className="flex gap-1 text-[9px] leading-snug text-term-muted">
            <span className="text-term-dim">·</span>
            <span className="min-w-0">{r}</span>
          </li>
        ))}
      </ul>
    </li>
  )
}

/** Stacked bar showing each weighted component's contribution to the score. */
function ScoreBar({
  weighted,
  total,
}: {
  weighted: Recommendation['weighted']
  total: number
}) {
  const denom = total > 0 ? total : 1
  const segs = [
    { key: 'clv', pct: (weighted.clv / denom) * 100, cls: 'bg-term-good', label: 'CLV' },
    { key: 'correlation', pct: (weighted.correlation / denom) * 100, cls: 'bg-pos-qb', label: 'Corr' },
    { key: 'barbell', pct: (weighted.barbell / denom) * 100, cls: 'bg-pos-te', label: 'Barbell' },
  ]
  return (
    <div className="mt-1.5">
      <div className="flex h-1.5 overflow-hidden rounded-full bg-term-bg">
        {segs.map((s) => (
          <div key={s.key} className={s.cls} style={{ width: `${s.pct}%` }} title={`${s.label}: ${s.pct.toFixed(0)}%`} />
        ))}
      </div>
      <div className="mt-1 flex justify-between text-[8px] tabular-nums text-term-dim">
        <span>CLV {weighted.clv.toFixed(2)}</span>
        <span>Corr {weighted.correlation.toFixed(2)}</span>
        <span>Bar {weighted.barbell.toFixed(2)}</span>
      </div>
    </div>
  )
}

export default RecommendationPanel
