import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { RealCost, type CostOverview } from './Cost';

const overview: CostOverview = {
  source: 'system_tables', windowDays: 30,
  totals: { spendUsd: null, requests: 12, unpriced: true },
  byModel: [], byTier: [], byUser: [], byGroup: [], daily: [], recent: [],
  frontierShare: { frontier: 0, smaller: 12, smallerPct: 100 },
  frontierDownroute: { requests: 0, frontierSpendUsd: 0, ifLargeUsd: 0, ifSmallUsd: 0, savedLargePct: 0, savedSmallPct: 0 },
  counterfactual: { dbuToUsd: 0.07, windowDays: 30, actualTotalUsd: 0, tiers: [], defaults: {} },
};

describe('real cost with incomplete pricing', () => {
  it('renders null spend, average, ROI and projection as Unpriced', () => {
    const html = renderToStaticMarkup(<RealCost data={overview} rangeDays={30} setRangeDays={() => {}} />);
    expect(html).toMatch(/Total spend<[^]*?Unpriced/);
    expect(html).toMatch(/Avg cost \/ query<[^]*?Unpriced/);
    expect(html).toContain('Unpriced: ROI unavailable');
    expect(html).toContain('Unpriced: cost projection unavailable');
    expect(html).not.toContain('NaN');
  });
});
