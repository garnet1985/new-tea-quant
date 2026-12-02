import React, { useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import AppVersionMark from 'ntq-ui/appVersion';
import { Dialog, Button } from 'ui';
import { startAppUpdate } from 'api/updateApi';
import { useAppVersion } from './useAppVersion';

function AppVersion() {
  const navigate = useNavigate();
  const location = useLocation();
  const { versionLabel, updateAvailable, remoteVersion } = useAppVersion();
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState('');

  if (!versionLabel) return null;

  const hint = updateAvailable
    ? (remoteVersion ? `有新版本 ${remoteVersion}` : '有可用更新')
    : '';

  const handleStart = async () => {
    setStarting(true);
    setStartError('');
    try {
      await startAppUpdate({
        session: {
          route: `${location.pathname}${location.search || ''}`,
          target_version: remoteVersion,
        },
      });
      setConfirmOpen(false);
      navigate('/update');
    } catch (err) {
      setStartError(err?.message || '无法开始升级');
    } finally {
      setStarting(false);
    }
  };

  return (
    <>
      <AppVersionMark
        label={versionLabel}
        updateHint={hint}
        onUpdateClick={updateAvailable ? () => {
          setStartError('');
          setConfirmOpen(true);
        } : undefined}
      />
      <Dialog
        open={confirmOpen}
        onClose={() => !starting && setConfirmOpen(false)}
        title={remoteVersion ? `更新到 ${remoteVersion}？` : '开始更新？'}
        size="md"
        actions={(
          <>
            <Button variant="ghost" onClick={() => setConfirmOpen(false)} disabled={starting}>
              取消
            </Button>
            <Button variant="primary" onClick={handleStart} disabled={starting}>
              {starting ? '正在开始…' : '确认更新'}
            </Button>
          </>
        )}
      >
        <div>
          <p>开始更新后，正在运行的任务（回测、作业、连接等）将被中断。</p>
          <p className="ntq-muted">请确认已保存需要保留的工作，再继续。</p>
          {startError ? <p className="ntq-muted">{startError}</p> : null}
        </div>
      </Dialog>
    </>
  );
}

export default AppVersion;
