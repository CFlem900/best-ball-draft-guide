/**
 * Mock fallbacks mirroring the backend's seeded demo (`server.py seed`).
 *
 * These match the exact JSON shapes returned by `get_player_recommendations`
 * and `get_current_strategy_state`, so the dashboard is fully functional
 * offline and the transition to a live HTTP bridge is seamless.
 */
import type {
  AvailablePlayer,
  DraftPick,
  RecommendationResponse,
  StrategyState,
} from '../types'

/** The full 12x18 draft board — the seed's 19 recorded picks. */
export const MOCK_BOARD: DraftPick[] = [
  // My roster (team_slot 0): Hero-RB + QB anchor + two rookies
  { pick_overall: 1, draft_round: 1, team_slot: 0, position: 'RB', player_name: 'Bijan Robinson' },
  { pick_overall: 24, draft_round: 2, team_slot: 0, position: 'WR', player_name: 'Nico Collins' },
  { pick_overall: 25, draft_round: 3, team_slot: 0, position: 'WR', player_name: 'Drake London' },
  { pick_overall: 48, draft_round: 4, team_slot: 0, position: 'WR', player_name: 'DK Metcalf' },
  { pick_overall: 49, draft_round: 5, team_slot: 0, position: 'TE', player_name: 'Trey McBride' },
  { pick_overall: 72, draft_round: 6, team_slot: 0, position: 'QB', player_name: 'Jalen Hurts' },
  { pick_overall: 73, draft_round: 7, team_slot: 0, position: 'WR', player_name: 'Luther Burden III' },
  { pick_overall: 96, draft_round: 8, team_slot: 0, position: 'RB', player_name: 'Ollie Gordon II' },
  // The room's recent RB run (avalanche). Round 6 is an even round, so the
  // snake runs right-to-left: overall 61 = slot 11, descending to slot 1 at 71.
  { pick_overall: 61, draft_round: 6, team_slot: 11, position: 'WR', player_name: 'Chris Olave' },
  { pick_overall: 62, draft_round: 6, team_slot: 10, position: 'QB', player_name: 'Jayden Daniels' },
  { pick_overall: 63, draft_round: 6, team_slot: 9, position: 'RB', player_name: 'Kenneth Walker' },
  { pick_overall: 64, draft_round: 6, team_slot: 8, position: 'RB', player_name: 'James Cook' },
  { pick_overall: 65, draft_round: 6, team_slot: 7, position: 'RB', player_name: 'Aaron Jones' },
  { pick_overall: 66, draft_round: 6, team_slot: 6, position: 'TE', player_name: 'David Njoku' },
  { pick_overall: 67, draft_round: 6, team_slot: 5, position: 'RB', player_name: 'Chuba Hubbard' },
  { pick_overall: 68, draft_round: 6, team_slot: 4, position: 'RB', player_name: 'Tony Pollard' },
  { pick_overall: 69, draft_round: 6, team_slot: 3, position: 'WR', player_name: 'Jerry Jeudy' },
  { pick_overall: 70, draft_round: 6, team_slot: 2, position: 'RB', player_name: 'Zamir White' },
  { pick_overall: 71, draft_round: 6, team_slot: 1, position: 'RB', player_name: 'Rhamondre Stevenson' },
]

/** The undrafted pool for the pick dropdown (mirrors the backend seed). */
export const MOCK_AVAILABLE: AvailablePlayer[] = [
  { name: 'Christian McCaffrey', position: 'RB', nfl_team: 'SF', current_adp: 6, is_rookie: false },
  { name: 'Saquon Barkley', position: 'RB', nfl_team: 'PHI', current_adp: 8, is_rookie: false },
  { name: 'Amon-Ra St. Brown', position: 'WR', nfl_team: 'DET', current_adp: 12, is_rookie: false },
  { name: 'A.J. Brown', position: 'WR', nfl_team: 'PHI', current_adp: 15, is_rookie: false },
  { name: 'Jonathan Taylor', position: 'RB', nfl_team: 'IND', current_adp: 16, is_rookie: false },
  { name: 'Puka Nacua', position: 'WR', nfl_team: 'LAR', current_adp: 18, is_rookie: false },
  { name: 'Breece Hall', position: 'RB', nfl_team: 'NYJ', current_adp: 20, is_rookie: false },
  { name: 'Garrett Wilson', position: 'WR', nfl_team: 'NYJ', current_adp: 22, is_rookie: false },
  { name: 'Malik Nabers', position: 'WR', nfl_team: 'NYG', current_adp: 25, is_rookie: false },
  { name: 'Tyreek Hill', position: 'WR', nfl_team: 'MIA', current_adp: 30, is_rookie: false },
  { name: 'Josh Jacobs', position: 'RB', nfl_team: 'GB', current_adp: 33, is_rookie: false },
  { name: 'Marvin Harrison Jr.', position: 'WR', nfl_team: 'ARI', current_adp: 36, is_rookie: false },
  { name: 'DeVonta Smith', position: 'WR', nfl_team: 'PHI', current_adp: 40, is_rookie: false },
  { name: 'Ladd McConkey', position: 'WR', nfl_team: 'LAC', current_adp: 40, is_rookie: false },
  { name: 'Terry McLaurin', position: 'WR', nfl_team: 'WAS', current_adp: 42, is_rookie: false },
  { name: 'Kyren Williams', position: 'RB', nfl_team: 'LAR', current_adp: 44, is_rookie: false },
  { name: 'George Kittle', position: 'TE', nfl_team: 'SF', current_adp: 45, is_rookie: false },
  { name: 'Josh Allen', position: 'QB', nfl_team: 'BUF', current_adp: 50, is_rookie: false },
  { name: 'DJ Moore', position: 'WR', nfl_team: 'CHI', current_adp: 55, is_rookie: false },
  { name: 'Jaylen Waddle', position: 'WR', nfl_team: 'MIA', current_adp: 60, is_rookie: false },
  { name: 'Sam LaPorta', position: 'TE', nfl_team: 'DET', current_adp: 62, is_rookie: false },
  { name: 'Patrick Mahomes', position: 'QB', nfl_team: 'KC', current_adp: 68, is_rookie: false },
  { name: 'Brandon Aiyuk', position: 'WR', nfl_team: 'SF', current_adp: 70, is_rookie: false },
  { name: 'Travis Kelce', position: 'TE', nfl_team: 'KC', current_adp: 72, is_rookie: false },
  { name: 'Rome Odunze', position: 'WR', nfl_team: 'CHI', current_adp: 80, is_rookie: false },
  { name: 'Dalton Kincaid', position: 'TE', nfl_team: 'BUF', current_adp: 85, is_rookie: false },
  { name: 'Deebo Samuel', position: 'WR', nfl_team: 'SF', current_adp: 88, is_rookie: false },
  { name: 'Tetairoa McMillan', position: 'WR', nfl_team: 'CAR', current_adp: 90, is_rookie: true },
  { name: 'Najee Harris', position: 'RB', nfl_team: 'LAC', current_adp: 95, is_rookie: false },
  { name: 'Khalil Shakir', position: 'WR', nfl_team: 'BUF', current_adp: 100, is_rookie: false },
  { name: 'Calvin Ridley', position: 'WR', nfl_team: 'TEN', current_adp: 105, is_rookie: false },
  { name: 'Dallas Goedert', position: 'TE', nfl_team: 'PHI', current_adp: 110, is_rookie: false },
  { name: 'Baker Mayfield', position: 'QB', nfl_team: 'TB', current_adp: 115, is_rookie: false },
  { name: 'Ricky Pearsall', position: 'WR', nfl_team: 'SF', current_adp: 120, is_rookie: false },
  { name: 'Josh Downs', position: 'WR', nfl_team: 'IND', current_adp: 122, is_rookie: false },
  { name: 'Jakobi Meyers', position: 'WR', nfl_team: 'LV', current_adp: 125, is_rookie: false },
]

export const MOCK_RECOMMENDATIONS: RecommendationResponse = {
  user_id: 0,
  context: {
    current_pick_number: 97,
    current_round: 9,
    my_qb_teams: ['PHI'],
    bring_back_teams: ['SF'],
    rostered_rookies: 2,
    available_pool: 18,
  },
  weights: { clv: 0.4, correlation: 0.35, barbell: 0.25 },
  recommendations: [
    {
      player: 'A.J. Brown', position: 'WR', nfl_team: 'PHI', current_adp: 15,
      is_rookie: false, score: 0.909,
      components: { clv: 0.835, correlation: 1.0, barbell: 0.9 },
      weighted: { clv: 0.334, correlation: 0.35, barbell: 0.225 },
      reasons: [
        'Available 82 spots past ADP 15 (Rd-2 talent, decay ×0.84)',
        'Stacks my PHI QB (+0.7)',
        '2026 premium shootout PHI@SF (+0.4)',
        'High-floor vet (27% early targets) insulates 2 rostered rookies',
      ],
    },
    {
      player: 'DeVonta Smith', position: 'WR', nfl_team: 'PHI', current_adp: 40,
      is_rookie: false, score: 0.8073,
      components: { clv: 0.5808, correlation: 1.0, barbell: 0.9 },
      weighted: { clv: 0.2323, correlation: 0.35, barbell: 0.225 },
      reasons: [
        'Available 57 spots past ADP 40 (Rd-4 talent, decay ×0.58)',
        'Stacks my PHI QB (+0.7)',
        '2026 premium shootout PHI@SF (+0.4)',
        'High-floor vet (24% early targets) insulates 2 rostered rookies',
      ],
    },
    {
      player: 'George Kittle', position: 'TE', nfl_team: 'SF', current_adp: 45,
      is_rookie: false, score: 0.7193,
      components: { clv: 0.5796, correlation: 0.75, barbell: 0.9 },
      weighted: { clv: 0.2318, correlation: 0.2625, barbell: 0.225 },
      reasons: [
        'Available 52 spots past ADP 45 (Rd-4 talent, decay ×0.58)',
        "Bring-back off my QB's Wk-17 game (+0.35)",
        '2026 premium shootout SF@PHI (+0.4)',
        'High-floor vet (22% early targets) insulates 2 rostered rookies',
      ],
    },
    {
      player: 'Tyreek Hill', position: 'WR', nfl_team: 'MIA', current_adp: 30,
      is_rookie: false, score: 0.6437,
      components: { clv: 0.6968, correlation: 0.4, barbell: 0.9 },
      weighted: { clv: 0.2787, correlation: 0.14, barbell: 0.225 },
      reasons: [
        'Available 67 spots past ADP 30 (Rd-3 talent, decay ×0.70)',
        '2026 premium shootout MIA@BUF (+0.4)',
        'High-floor vet (28% early targets) insulates 2 rostered rookies',
      ],
    },
    {
      player: 'Brandon Aiyuk', position: 'WR', nfl_team: 'SF', current_adp: 70,
      is_rookie: false, score: 0.6399,
      components: { clv: 0.381, correlation: 0.75, barbell: 0.9 },
      weighted: { clv: 0.1524, correlation: 0.2625, barbell: 0.225 },
      reasons: [
        'Available 27 spots past ADP 70 (Rd-6 talent, decay ×0.41)',
        "Bring-back off my QB's Wk-17 game (+0.35)",
        '2026 premium shootout SF@PHI (+0.4)',
        'High-floor vet (23% early targets) insulates 2 rostered rookies',
      ],
    },
  ],
}

export const MOCK_STRATEGY: StrategyState = {
  user_id: 0,
  meta: {
    year: 2026,
    label: 'RB Return to Power',
    base_weights: { RB: 1.3, WR: 1.0, TE: 0.85, QB: 0.7 },
  },
  roster: {
    size: 8,
    position_counts: { QB: 1, RB: 2, WR: 4, TE: 1 },
    picks: [
      { round: 1, overall: 1, position: 'RB', player: 'Bijan Robinson' },
      { round: 2, overall: 24, position: 'WR', player: 'Nico Collins' },
      { round: 3, overall: 25, position: 'WR', player: 'Drake London' },
      { round: 4, overall: 48, position: 'WR', player: 'DK Metcalf' },
      { round: 5, overall: 49, position: 'TE', player: 'Trey McBride' },
      { round: 6, overall: 72, position: 'QB', player: 'Jalen Hurts' },
      { round: 7, overall: 73, position: 'WR', player: 'Luther Burden III' },
      { round: 8, overall: 96, position: 'RB', player: 'Ollie Gordon II' },
    ],
  },
  archetype: {
    path: 'Hero RB',
    viable_paths: ['Hero RB'],
    picks_evaluated: 4,
    reasoning:
      'Exactly one RB anchored in Rd 1-2 with none since — the Hero-RB fingerprint. Pivot to WR volume; backfill RB late (cap 5).',
    meta_context: '2026 meta: RB Return to Power',
  },
  avalanche_fade: {
    faded_positions: ['RB'],
    position_counts: { RB: 8, WR: 2, TE: 1, QB: 1 },
    avalanche_detected: true,
    note: 'Run detected on RB — fading and shifting weight to WR/TE.',
  },
  compliance: {
    ruleset: 'Hero RB',
    roster_size: 18,
    drafted: 8,
    slots_remaining: 10,
    position_counts: { QB: 1, RB: 2, WR: 4, TE: 1 },
    per_position: {
      QB: { have: 1, min: 2, max: 3, need_more: 1, at_cap: false, status: 'pending' },
      RB: { have: 2, min: 3, max: 5, need_more: 1, at_cap: false, status: 'pending' },
      WR: { have: 4, min: 7, max: 9, need_more: 3, at_cap: false, status: 'pending' },
      TE: { have: 1, min: 1, max: 3, need_more: 0, at_cap: false, status: 'ok' },
    },
    violations: [],
    pending_requirements: [
      'QB: need 1 more (min 2).',
      'RB: need 1 more (min 3).',
      'WR: need 3 more (min 7).',
    ],
    compliant: true,
  },
}
