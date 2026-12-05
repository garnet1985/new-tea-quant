import { useCallback, useEffect, useState } from 'react';
import { fetchAppHealth } from 'api/healthApi';
import { probeAppUpdate } from 'api/updateApi';

/** 展示用：``0.3.0`` → ``v0.3.0`` */
export function formatAppVersionLabel(version) {
  const v = String(version || '').trim();
  if (!v) return '';
  return v.startsWith('v') ? v : `v${v}`;
}

/**
 * 系统版本 + 安静探测是否有更新（失败不打扰）。
 */
export function useAppVersion() {
  const [versionLabel, setVersionLabel] = useState('');
  const [updateAvailable, setUpdateAvailable] = useState(false);
  const [remoteVersion, setRemoteVersion] = useState('');

  const refreshProbe = useCallback(() => {
    return probeAppUpdate()
      .then((probe) => {
        const available = Boolean(probe?.update_available);
        setUpdateAvailable(available);
        setRemoteVersion(String(probe?.remote_version || '').trim());
        return probe;
      })
      .catch(() => {
        setUpdateAvailable(false);
        setRemoteVersion('');
        return null;
      });
  }, []);

  useEffect(() => {
    let alive = true;
    fetchAppHealth()
      .then(({ version }) => {
        if (!alive) return;
        setVersionLabel(formatAppVersionLabel(version));
      })
      .catch(() => {
        if (!alive) return;
        setVersionLabel('');
      });
    refreshProbe();
    return () => {
      alive = false;
    };
  }, [refreshProbe]);

  return {
    versionLabel,
    updateAvailable,
    remoteVersion,
    refreshProbe,
  };
}
