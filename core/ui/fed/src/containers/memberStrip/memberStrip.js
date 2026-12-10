import React, { useEffect, useMemo, useState } from 'react';
import MemberStripView from 'ntq-ui/memberStrip';
import {
  fetchMemberProfile,
  fetchMembershipSettings,
  invalidateMemberProfileCache,
  MEMBERSHIP_CHANGED_EVENT,
} from 'api/settingsApi';
import { FALLBACK_REGISTER_URL, resolveRegisterUrl } from 'api/siteApi';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';

const SHELL_PREFIX = 'ui.shell.';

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

/**
 * 顶栏会员条 container：拉 profile / 事件同步 → ntq-ui/memberStrip。
 */
function MemberStrip() {
  const { t } = useLocaleMessages(SHELL_PREFIX);
  const [profile, setProfile] = useState(null);

  useEffect(() => {
    let cancelled = false;
    let loadSeq = 0;
    let unreachableRetryId = 0;

    const load = () => {
      const seq = ++loadSeq;
      fetchMemberProfile()
        .then((next) => {
          if (cancelled || seq !== loadSeq) return;
          setProfile(next);
          if (!next?.signed_in && next?.reason === 'unreachable') {
            window.clearTimeout(unreachableRetryId);
            unreachableRetryId = window.setTimeout(() => {
              invalidateMemberProfileCache();
              if (!cancelled) load();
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
          if (cancelled || seq !== loadSeq) return;
          setProfile(guestProfile(reason));
          if (reason === 'unreachable') {
            window.clearTimeout(unreachableRetryId);
            unreachableRetryId = window.setTimeout(() => {
              if (!cancelled) load();
            }, 2500);
          }
        });
    };

    load();
    const onChanged = (event) => {
      const detailProfile = event?.detail?.profile;
      if (detailProfile && typeof detailProfile === 'object' && detailProfile.signed_in) {
        window.clearTimeout(unreachableRetryId);
        setProfile(detailProfile);
        return;
      }
      const nextCatfood = event?.detail?.catfood;
      const hasCatfood = nextCatfood != null && Number.isFinite(Number(nextCatfood));
      if (hasCatfood) {
        let updatedSignedIn = false;
        setProfile((prev) => {
          if (!prev?.signed_in) return prev;
          updatedSignedIn = true;
          return { ...prev, catfood: Number(Number(nextCatfood).toFixed(2)) };
        });
        if (updatedSignedIn) return;
      }
      load();
    };
    const onVisible = () => {
      if (document.visibilityState === 'visible') load();
    };
    window.addEventListener(MEMBERSHIP_CHANGED_EVENT, onChanged);
    document.addEventListener('visibilitychange', onVisible);
    return () => {
      cancelled = true;
      window.clearTimeout(unreachableRetryId);
      window.removeEventListener(MEMBERSHIP_CHANGED_EVENT, onChanged);
      document.removeEventListener('visibilitychange', onVisible);
    };
  }, []);

  const labels = useMemo(() => ({
    catfoodDetailTitle: t('ui.shell.member.catfood_detail_title', '查看猫粮明细'),
    catfoodBefore: t('ui.shell.member.catfood_before', '还有'),
    catfoodAfter: t('ui.shell.member.catfood_after', '猫粮'),
    pointsSuffix: t('ui.shell.member.points_suffix', '点数'),
    guestUnreachable: t('ui.shell.member.guest_unreachable', '暂时连不上官网'),
    guestRejected: t('ui.shell.member.guest_rejected', '凭证无效，请到设置重新装载'),
    guestMissing: t('ui.shell.member.guest_missing', '注册可以获得更多功能'),
    settingsLink: t('ui.shell.member.settings_link', '会员设置'),
    registerLink: t('ui.shell.member.register_link', '成为会员'),
  }), [t]);

  if (!profile) return null;

  // ntq_external 关闭：profile.reason=unavailable；不展示顶栏会员条（含「成为会员」）
  if (!profile.signed_in && profile.reason === 'unavailable') {
    return null;
  }

  const signedIn = Boolean(profile.signed_in);
  const isPro = Boolean(profile.is_pro || profile.tier === 'pro');
  const catfoodText =
    profile.catfood == null || Number.isNaN(Number(profile.catfood))
      ? null
      : Number(profile.catfood).toFixed(2);
  const freeText =
    profile.catfood_free == null || Number.isNaN(Number(profile.catfood_free))
      ? null
      : Number(profile.catfood_free).toFixed(2);
  const expiresAt = String(profile.catfood_free_expires_at || '').trim();
  const chipTitle = [
    profile.name,
    t('ui.shell.member.points', '{count} 点数', { count: profile.points ?? 0 }),
    isPro ? 'Pro' : t('ui.shell.member.tier_standard', '标准'),
    catfoodText != null
      ? t('ui.shell.member.catfood_remaining', '还有 {amount} 猫粮', { amount: catfoodText })
      : null,
    freeText != null && Number(freeText) > 0 && expiresAt
      ? t(
        'ui.shell.member.catfood_expire_part',
        '其中 {free} 在 {expire} 过期',
        { free: freeText, expire: expiresAt },
      )
      : null,
  ]
    .filter(Boolean)
    .join(' · ');

  return (
    <MemberStripView
      signedIn={signedIn}
      name={profile.name}
      avatar={profile.avatar || ''}
      isPro={isPro}
      points={profile.points}
      catfoodText={catfoodText}
      chipTitle={chipTitle}
      guestReason={signedIn ? '' : (profile.reason || 'missing')}
      registerUrl={resolveRegisterUrl(profile.register_url)}
      labels={labels}
    />
  );
}

export default MemberStrip;
