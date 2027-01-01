import { cleanupSimulationByTemplate } from './strategySimulation';
import { stripRuntimeStrategySettings } from '../stripRuntimeStrategySettings';

describe('simulation date format', () => {
  it('stores the date-picker value as YYYYMMDD when the editor saves', () => {
    const saved = cleanupSimulationByTemplate({
      execution: {
        start_date: '2026-12-08',
        end_date: '2026-12-29',
        mode: 'entity_based',
      },
      assumption: { template: 'standard' },
      risk_control: {},
    });
    expect(saved.execution.start_date).toBe('20261208');
    expect(saved.execution.end_date).toBe('20261229');
  });

  it('converts dashed dates again when the draft is submitted', () => {
    const submitted = stripRuntimeStrategySettings({
      simulation: {
        execution: {
          start_date: '2026-12-08',
          end_date: '20261229',
          mode: 'entity_based',
        },
      },
    });
    expect(submitted.simulation.execution.start_date).toBe('20261208');
    expect(submitted.simulation.execution.end_date).toBe('20261229');
  });
});
