import assert from 'node:assert/strict';
import { test } from 'node:test';
import { computeSeasonStandings, type ParticipantWeekStats, type PayoutConfig } from './standings-calc';

const stats: ParticipantWeekStats[] = [
  { participantId: 1, week: 1, wins: 2, losses: 0, draws: 0, lostPicks: 0, picksMade: 2 },
  { participantId: 2, week: 1, wins: 1, losses: 1, draws: 0, lostPicks: 1, picksMade: 2 },
  { participantId: 3, week: 1, wins: 1, losses: 1, draws: 0, lostPicks: 1, picksMade: 2 },
  { participantId: 1, week: 2, wins: 2, losses: 0, draws: 0, lostPicks: 0, picksMade: 2 },
  { participantId: 2, week: 2, wins: 2, losses: 0, draws: 0, lostPicks: 0, picksMade: 2 },
  { participantId: 3, week: 2, wins: 2, losses: 0, draws: 0, lostPicks: 0, picksMade: 2 },
];

const config: PayoutConfig = {
  entryFee: 100,
  weeklyPotPerWeek: 20,
  lostPicksPrizeAmount: 30,
  numWeeksInSeason: 2,
  lastWeek: 2,
  tiers: [
    { rank: 1, percentage: 0, fixedAmount: 100 },
    { rank: 2, percentage: 25, fixedAmount: null },
  ],
};

test('season payouts are withheld before the final week is complete', () => {
  const rows = computeSeasonStandings(stats, [1, 2, 3], { 1: true, 2: false }, 2, 2, config);
  assert.deepEqual(rows.map((row) => row.curWonDollars), [20, 0, 0]);
  assert.deepEqual(rows.map((row) => row.isSeasonPayoutPosition), [true, true, true]);
});

test('completed seasons award weekly and tied season payouts', () => {
  const rows = computeSeasonStandings(stats, [1, 2, 3], { 1: true, 2: true }, 2, 2, config);
  assert.deepEqual(rows.map((row) => row.curWonDollars), [120, 53.75, 53.75]);
});

test('historical standings exclude season awards even after the season ends', () => {
  const rows = computeSeasonStandings(stats, [1, 2, 3], { 1: true, 2: true }, 1, 2, config);
  assert.deepEqual(rows.map((row) => row.curWonDollars), [20, 0, 0]);
  assert.deepEqual(rows.map((row) => row.isSeasonPayoutPosition), [true, true, true]);
});
