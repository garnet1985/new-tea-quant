import {
  getShellSnapshot,
  publishShellMemberProfile,
  publishShellSnapshot,
  subscribeShellSnapshot,
} from './shellBus';

describe('shellBus', () => {
  beforeEach(() => {
    publishShellSnapshot({
      ready: false,
      siteUrls: null,
      memberProfile: null,
      error: null,
    });
  });

  test('publish then getShellSnapshot', () => {
    publishShellSnapshot({
      ready: true,
      siteUrls: { docsUrl: 'https://docs.example', registerUrl: '' },
      memberProfile: { signed_in: false, reason: 'missing' },
      error: null,
    });
    const snap = getShellSnapshot();
    expect(snap.ready).toBe(true);
    expect(snap.siteUrls.docsUrl).toBe('https://docs.example');
    expect(snap.memberProfile.reason).toBe('missing');
  });

  test('subscribe gets current then updates', () => {
    const seen = [];
    const unsub = subscribeShellSnapshot((snap) => {
      seen.push(snap.ready);
    });
    expect(seen[0]).toBe(false);
    publishShellSnapshot({ ready: true, siteUrls: null, memberProfile: null, error: null });
    expect(seen[seen.length - 1]).toBe(true);
    unsub();
    publishShellSnapshot({ ready: false, siteUrls: null, memberProfile: null, error: null });
    expect(seen.filter((v) => v === false).length).toBe(1);
  });

  test('publishShellMemberProfile keeps siteUrls', () => {
    publishShellSnapshot({
      ready: true,
      siteUrls: { docsUrl: 'https://docs.example' },
      memberProfile: { signed_in: false },
      error: null,
    });
    publishShellMemberProfile({ signed_in: true, name: 'Ada' });
    const snap = getShellSnapshot();
    expect(snap.siteUrls.docsUrl).toBe('https://docs.example');
    expect(snap.memberProfile.name).toBe('Ada');
  });
});
