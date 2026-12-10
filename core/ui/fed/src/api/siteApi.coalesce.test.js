/**
 * 壳层验收：并发 fetchSiteUrls 只打一次网络（StrictMode / 多订阅者）。
 */
import request from 'service/request';
import { fetchSiteUrls } from './siteApi';

jest.mock('service/request', () => ({
  __esModule: true,
  default: {
    getJson: jest.fn(),
  },
  API_VERSION_PREFIX: '/api/v1',
}));

describe('fetchSiteUrls coalesce', () => {
  beforeEach(() => {
    request.getJson.mockReset();
    request.getJson.mockResolvedValue({
      message: {
        docs_url: 'https://docs.example',
        register_url: 'https://reg.example',
        contact_url: 'https://contact.example',
        docs: {},
      },
    });
  });

  test('parallel callers share one getJson', async () => {
    // 模块内 TTL 缓存：本 suite 首次冷调用；三次并行应共用 in-flight
    const [ua, ub, uc] = await Promise.all([
      fetchSiteUrls(),
      fetchSiteUrls(),
      fetchSiteUrls(),
    ]);
    expect(ua.docsUrl).toBe('https://docs.example');
    expect(ub.registerUrl).toBe(ua.registerUrl);
    expect(uc.contactUrl).toBe('https://contact.example');
    expect(request.getJson).toHaveBeenCalledTimes(1);
  });
});
