import { useEffect, useRef } from 'react';
import { FALLBACK_REGISTER_URL, fetchSiteUrls } from 'api/siteApi';
import {
  fetchMemberProfile,
  fetchMembershipSettings,
  invalidateMemberProfileCache,
  MEMBERSHIP_CHANGED_EVENT,
} from 'api/settingsApi';
import { showToast } from 'ui/message/toast';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import {
  getShellSnapshot,
  publishShellMemberProfile,
  publishShellSnapshot,
} from 'service/shellBus';

function guestProfile(reason = 'missing') {
  return {
    signed_in: false,
    register_url: FALLBACK_REGISTER_URL,
    name: '',
    avatar: '',
    points: null,
    tier: null,
    is_pro: false,
    catfood: null,
    reason,
  };
}

/** 模块级：StrictMode 双挂载也只跑一轮并行拉取。 */
let bootPromise = null;

function loadShellOnce() {
  const snap = getShellSnapshot();
  if (snap.ready) {
    return Promise.resolve({
      siteUrls: snap.siteUrls,
      memberProfile: snap.memberProfile,
    });
  }
  if (bootPromise) return bootPromise;
  bootPromise = Promise.all([
    fetchSiteUrls().catch(() => null),
    fetchMemberProfile().catch(async () => {
      try {
        const membership = await fetchMembershipSettings();
        if (membership?.configured) return guestProfile('unreachable');
      } catch (_err) {
        /* missing */
      }
      return guestProfile('missing');
    }),
  ])
    .then(([siteUrls, memberProfile]) => {
      publishShellSnapshot({
        ready: true,
        siteUrls,
        memberProfile,
        error: null,
      });
      return { siteUrls, memberProfile };
    })
    .catch((err) => {
      publishShellSnapshot({
        ready: true,
        siteUrls: null,
        memberProfile: guestProfile('missing'),
        error: err?.message || 'shell bootstrap failed',
      });
      return null;
    })
    .finally(() => {
      bootPromise = null;
    });
  return bootPromise;
}

/**
 * 壳层一次拉取 site + membership/profile，写入 shellBus。
 * 管道监视仍由 JobPipelineWatch 独立负责；UpdateCompletion 仍挂在 App 外层。
 */
function formatCutoff(raw) {
  const text = String(raw || '').trim();
  if (text.length === 8 && /^\d{8}$/.test(text)) {
    return `${text.slice(0, 4)}-${text.slice(4, 6)}-${text.slice(6)}`;
  }
  return text;
}

function ShellBootstrap() {
  const { t } = useLocaleMessages('ui.shell.');
  const toastedCutoff = useRef('');

  useEffect(() => {
    let cancelled = false;
    let unreachableRetryId = 0;

    const announceClearedCutoff = (profile) => {
      const cleared = String(profile?.assumed_cutoff_cleared || '').trim();
      if (!cleared || toastedCutoff.current === cleared) return;
      toastedCutoff.current = cleared;
      showToast({
        status: 'info',
        duration: 8000,
        content: t(
          'ui.shell.pro_cutoff_cleared',
          '你已是专业会员，已取消假定截止日 {date}。扫描和回测会按真实交易日。若要固定在某一天，到设置里重新填写。',
          { date: formatCutoff(cleared) },
        ),
      });
    };

    const refreshProfile = () => {
      invalidateMemberProfileCache();
      return fetchMemberProfile()
        .then((profile) => {
          if (cancelled) return;
          publishShellMemberProfile(profile);
          announceClearedCutoff(profile);
          if (!profile?.signed_in && profile?.reason === 'unreachable') {
            window.clearTimeout(unreachableRetryId);
            unreachableRetryId = window.setTimeout(() => {
              if (!cancelled) refreshProfile();
            }, 2500);
          }
        })
        .catch(async () => {
          let reason = 'missing';
          try {
            const membership = await fetchMembershipSettings();
            if (membership?.configured) reason = 'unreachable';
          } catch (_err) {
            reason = 'missing';
          }
          if (cancelled) return;
          publishShellMemberProfile(guestProfile(reason));
          if (reason === 'unreachable') {
            window.clearTimeout(unreachableRetryId);
            unreachableRetryId = window.setTimeout(() => {
              if (!cancelled) refreshProfile();
            }, 2500);
          }
        });
    };

    loadShellOnce().then((result) => {
      if (cancelled || !result?.memberProfile) return;
      announceClearedCutoff(result.memberProfile);
      if (
        !result.memberProfile.signed_in
        && result.memberProfile.reason === 'unreachable'
      ) {
        window.clearTimeout(unreachableRetryId);
        unreachableRetryId = window.setTimeout(() => {
          if (!cancelled) refreshProfile();
        }, 2500);
      }
    });

    const onChanged = (event) => {
      const detailProfile = event?.detail?.profile;
      if (detailProfile && typeof detailProfile === 'object' && detailProfile.signed_in) {
        window.clearTimeout(unreachableRetryId);
        publishShellMemberProfile(detailProfile);
        announceClearedCutoff(detailProfile);
        return;
      }
      const nextCatfood = event?.detail?.catfood;
      const hasCatfood = nextCatfood != null && Number.isFinite(Number(nextCatfood));
      if (hasCatfood) {
        // 局部猫粮更新：交给 MemberStrip 订阅侧合并；此处仍拉一次保证一致
      }
      refreshProfile();
    };

    const onVisible = () => {
      if (document.visibilityState === 'visible') refreshProfile();
    };

    window.addEventListener(MEMBERSHIP_CHANGED_EVENT, onChanged);
    document.addEventListener('visibilitychange', onVisible);
    return () => {
      cancelled = true;
      window.clearTimeout(unreachableRetryId);
      window.removeEventListener(MEMBERSHIP_CHANGED_EVENT, onChanged);
      document.removeEventListener('visibilitychange', onVisible);
    };
  }, [t]);

  return null;
}

export default ShellBootstrap;
