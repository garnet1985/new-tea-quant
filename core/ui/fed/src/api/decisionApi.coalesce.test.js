/**
 * 决策模拟进页：并发 GET 会话列表 / 打开一局只打一次网络。
 */
import request from 'service/request';
import { fetchDecisionSession, fetchDecisionSessions } from './decisionApi';

jest.mock('service/request', () => ({
  __esModule: true,
  default: {
    getJson: jest.fn(),
  },
  API_VERSION_PREFIX: '/api/v1',
  HTTP_TIMEOUT_MS: { LONG: 120000 },
}));

describe('decision session GET coalesce', () => {
  beforeEach(() => {
    request.getJson.mockReset();
  });

  test('parallel list callers share one getJson', async () => {
    request.getJson.mockResolvedValue({
      message: {
        version_id: '3',
        strategy_key: 'random_3pct',
        sessions: [{ dm_id: '1', status: 'in_progress', current_date: '20230105' }],
        last_session_id: '1',
        has_completed: false,
        has_portfolio: true,
      },
    });
    const [ua, ub] = await Promise.all([
      fetchDecisionSessions('random_3pct', { versionId: '3' }),
      fetchDecisionSessions('random_3pct', { versionId: '3' }),
    ]);
    expect(ua.lastSessionId).toBe('1');
    expect(ub.sessions[0].dmId).toBe('1');
    expect(request.getJson).toHaveBeenCalledTimes(1);
  });

  test('parallel session callers share one getJson', async () => {
    request.getJson.mockResolvedValue({
      message: {
        dm_id: '1',
        version_id: '3',
        strategy_key: 'random_3pct',
        status: 'in_progress',
        phase: 'picking',
        current_date: '20230105',
        opportunities: [],
        draft: [],
        calendar: [],
      },
    });
    const [ua, ub] = await Promise.all([
      fetchDecisionSession('random_3pct', '1', { versionId: '3' }),
      fetchDecisionSession('random_3pct', '1', { versionId: '3' }),
    ]);
    expect(ua.dmId).toBe('1');
    expect(ub.versionId).toBe('3');
    expect(request.getJson).toHaveBeenCalledTimes(1);
  });
});
