import { pickFirstEventMarker } from './pickFirstEventMarker';

describe('pickFirstEventMarker', () => {
  it('returns null for empty markers', () => {
    expect(pickFirstEventMarker(null)).toBeNull();
    expect(pickFirstEventMarker([])).toBeNull();
  });

  it('picks earliest date', () => {
    const first = pickFirstEventMarker([
      { type: 'buy', date: '20240301', detail: { opportunity_id: 'b' } },
      { type: 'opportunity', date: '20240115', detail: { opportunity_id: 'a' } },
      { type: 'exit_end', date: '20240201', detail: { opportunity_id: 'a' } },
    ]);
    expect(first).toEqual({
      date: '20240115',
      groupId: 'a',
      marker: expect.objectContaining({ type: 'opportunity', date: '20240115' }),
    });
  });

  it('prefers buy over opportunity on the same day', () => {
    const first = pickFirstEventMarker([
      { type: 'opportunity', date: '20240110', detail: { opportunity_id: 'opp' } },
      { type: 'buy', date: '20240110', detail: { investment_id: 'inv' } },
      { type: 'take_profit', date: '20240110', detail: { investment_id: 'inv' } },
    ]);
    expect(first.date).toBe('20240110');
    expect(first.groupId).toBe('inv');
    expect(first.marker.type).toBe('buy');
  });
});
