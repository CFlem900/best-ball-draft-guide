/**
 * Position + catalyst presentation helpers.
 *
 * NOTE: Tailwind's JIT only sees class names that appear *literally* in source,
 * so every position/catalyst variant is written as a full static class string
 * (no `text-pos-${x}` interpolation).
 */
import type { Position, ScoreComponents } from '../types'

export interface PositionStyle {
  /** Solid text color for the position. */
  text: string
  /** Solid dot/marker background. */
  dot: string
  /** Translucent fill + border + text, for drafted grid cells / chips. */
  cell: string
  /** Short label. */
  label: Position
}

export const POSITION_STYLES: Record<Position, PositionStyle> = {
  QB: {
    text: 'text-pos-qb',
    dot: 'bg-pos-qb',
    cell: 'bg-pos-qb/15 text-pos-qb border-pos-qb/40',
    label: 'QB',
  },
  RB: {
    text: 'text-pos-rb',
    dot: 'bg-pos-rb',
    cell: 'bg-pos-rb/15 text-pos-rb border-pos-rb/40',
    label: 'RB',
  },
  WR: {
    text: 'text-pos-wr',
    dot: 'bg-pos-wr',
    cell: 'bg-pos-wr/15 text-pos-wr border-pos-wr/40',
    label: 'WR',
  },
  TE: {
    text: 'text-pos-te',
    dot: 'bg-pos-te',
    cell: 'bg-pos-te/15 text-pos-te border-pos-te/40',
    label: 'TE',
  },
}

/** "Christian McCaffrey" -> "C.McCaffrey"; "A.J. Brown" -> "A.Brown". */
export function abbreviatePlayer(name: string): string {
  const parts = name.trim().split(/\s+/)
  if (parts.length === 1) return parts[0]
  const first = parts[0][0]
  const last = parts[parts.length - 1].replace(/[^A-Za-z'-]/g, '')
  return `${first}.${last}`
}

export type CatalystKey = keyof ScoreComponents

export interface Catalyst {
  key: CatalystKey
  label: string
  blurb: string
  /** Static Tailwind classes for the badge. */
  badge: string
}

const CATALYSTS: Record<CatalystKey, Omit<Catalyst, 'key'>> = {
  clv: {
    label: 'CLV Alpha',
    blurb: 'Falling past ADP — closing-line value',
    badge: 'bg-term-good/15 text-term-good border-term-good/40',
  },
  correlation: {
    label: 'Week 17 Correlation',
    blurb: 'Stack / bring-back / shootout leverage',
    badge: 'bg-pos-qb/15 text-pos-qb border-pos-qb/40',
  },
  barbell: {
    label: 'Barbell Veteran Bridge',
    blurb: 'High-floor vet insulating rostered rookies',
    badge: 'bg-pos-te/15 text-pos-te border-pos-te/40',
  },
}

/** The dominant catalyst = the weighted component contributing the most score. */
export function primaryCatalyst(weighted: ScoreComponents): Catalyst {
  const entries = Object.entries(weighted) as [CatalystKey, number][]
  const [key] = entries.reduce((best, cur) => (cur[1] > best[1] ? cur : best))
  return { key, ...CATALYSTS[key] }
}
