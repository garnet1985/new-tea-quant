/** 壳层一次 bootstrap 的快照总线：site URLs + 会员 profile。 */

const listeners = new Set();

const EMPTY = Object.freeze({
  ready: false,
  siteUrls: null,
  memberProfile: null,
  error: null,
});

let latest = { ...EMPTY };

export function getShellSnapshot() {
  return latest;
}

export function publishShellSnapshot(partial) {
  const next = partial && typeof partial === 'object' ? partial : {};
  latest = {
    ready: Boolean(next.ready),
    siteUrls: next.siteUrls ?? latest.siteUrls,
    memberProfile: next.memberProfile ?? latest.memberProfile,
    error: next.error != null ? next.error : latest.error,
  };
  listeners.forEach((fn) => {
    try {
      fn(latest);
    } catch (_) {
      /* ignore subscriber errors */
    }
  });
}

/** 只改 profile（会员变更后），保留 site。 */
export function publishShellMemberProfile(profile) {
  publishShellSnapshot({
    ready: latest.ready || Boolean(profile),
    siteUrls: latest.siteUrls,
    memberProfile: profile,
    error: latest.error,
  });
}

export function subscribeShellSnapshot(fn) {
  listeners.add(fn);
  try {
    fn(latest);
  } catch (_) {
    /* ignore */
  }
  return () => {
    listeners.delete(fn);
  };
}
