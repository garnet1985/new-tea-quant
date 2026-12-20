import {
  EXECUTE_SETTINGS_DEFAULTS,
  fingerprintSignature,
  isFingerprintEqual,
  stableStringify,
} from './strategySettingsFingerprint';

describe('strategySettingsFingerprint', () => {
  it('stableStringify ignores object key order', () => {
    expect(stableStringify({ b: 1, a: 2 })).toBe(stableStringify({ a: 2, b: 1 }));
  });

  it('ignores non-fingerprint fields such as price_simulator and analysis', () => {
    const base = {
      core: { n: 1 },
      simulation: { execution: { mode: 'entity_based' } },
    };
    const withPrice = {
      ...base,
      price_simulator: { lookback: 20 },
      enumerator: { max_workers: 4 },
      meta: { name: 'x' },
      analysis: { enabled: true },
    };
    expect(isFingerprintEqual(base, withPrice)).toBe(true);
    expect(isFingerprintEqual(base, { ...base, analysis: { enabled: false } })).toBe(true);
  });

  it('detects fingerprint field changes', () => {
    const a = { core: { n: 1 }, goal: { take_profit: { stages: [] } } };
    const b = { core: { n: 2 }, goal: { take_profit: { stages: [] } } };
    expect(isFingerprintEqual(a, b)).toBe(false);
    expect(fingerprintSignature(a)).not.toBe(fingerprintSignature(b));
  });

  it('treats editor draft and freeze with empty nested simulation the same', () => {
    const draft = {
      core: { n: 1 },
      simulation: {
        execution: { mode: 'entity_based' },
        assumption: { tradability: { slippage: {} } },
      },
      enumerator: { max_workers: 4 },
    };
    const freeze = {
      core: { n: 1 },
      simulation: { execution: { mode: 'entity_based' } },
    };
    expect(isFingerprintEqual(draft, freeze)).toBe(true);
  });

  it('treats omitted defaults the same as an explicit freeze of those defaults', () => {
    const draft = {
      core: { n: 1 },
      simulation: {
        execution: { mode: 'entity_based', start_date: '20200101', end_date: '20201231' },
      },
    };
    const freeze = {
      core: { n: 1 },
      data: EXECUTE_SETTINGS_DEFAULTS.data,
      portfolio: EXECUTE_SETTINGS_DEFAULTS.portfolio,
      simulation: {
        ...EXECUTE_SETTINGS_DEFAULTS.simulation,
        execution: { mode: 'entity_based', start_date: '20200101', end_date: '20201231' },
      },
    };
    expect(isFingerprintEqual(draft, freeze)).toBe(true);
  });

  it('treats omitted bar_interval as the default written into a version freeze', () => {
    const draft = {
      core: { n: 1 },
      simulation: {
        execution: { mode: 'entity_based', start_date: '20230101', end_date: '20231231' },
      },
    };
    const freeze = {
      core: { n: 1 },
      simulation: {
        execution: {
          bar_interval: '1d',
          mode: 'entity_based',
          start_date: '20230101',
          end_date: '20231231',
        },
      },
    };
    expect(isFingerprintEqual(draft, freeze)).toBe(true);
    expect(isFingerprintEqual(draft, {
      ...freeze,
      simulation: {
        execution: {
          ...freeze.simulation.execution,
          bar_interval: '1h',
        },
      },
    })).toBe(false);
  });

  it('treats omitted price merge gap as the default written into a version freeze', () => {
    const draft = {
      core: { rsi_oversold_threshold: 20 },
      simulation: {
        execution: { mode: 'entity_based', start_date: '20230101', end_date: '20231231' },
      },
    };
    const freeze = {
      core: { rsi_oversold_threshold: 20 },
      simulation: {
        execution: { mode: 'entity_based', start_date: '20230101', end_date: '20231231' },
        price: { opportunity_merge_gap: 1 },
      },
    };
    expect(isFingerprintEqual(draft, freeze)).toBe(true);
    expect(isFingerprintEqual(draft, {
      ...freeze,
      simulation: {
        ...freeze.simulation,
        price: { opportunity_merge_gap: 0 },
      },
    })).toBe(false);
  });

  it('ignores UI draft keys such as force_exit_when_draft', () => {
    const freeze = {
      core: { n: 1 },
      simulation: { risk_control: { skip_enter_when: ['st'] } },
    };
    const draft = {
      core: { n: 1 },
      simulation: {
        risk_control: {
          skip_enter_when: ['st'],
          force_exit_when_draft: { status: 'x' },
        },
      },
    };
    expect(isFingerprintEqual(draft, freeze)).toBe(true);
  });
});
