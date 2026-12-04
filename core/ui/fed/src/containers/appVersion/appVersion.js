import React, { useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import AppVersionMark from 'ntq-ui/appVersion';
import { Dialog, Button } from 'ui';
import { startAppUpdate } from 'api/updateApi';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import { useAppVersion } from './useAppVersion';

/** 确认框与设置页 system 共用；短提示走 shell。 */
const SETTINGS_PREFIX = 'ui.settings.';
const SHELL_PREFIX = 'ui.shell.';

function AppVersion() {
  const navigate = useNavigate();
  const location = useLocation();
  const { versionLabel, updateAvailable, remoteVersion } = useAppVersion();
  const { t } = useLocaleMessages(SETTINGS_PREFIX);
  const { t: tShell } = useLocaleMessages(SHELL_PREFIX);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState('');

  if (!versionLabel) return null;

  const hint = updateAvailable
    ? (remoteVersion
      ? tShell('ui.shell.update.hint_version', '有新版本 {version}', { version: remoteVersion })
      : tShell('ui.shell.update.hint', '有可用更新'))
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
      setStartError(
        err?.message || t('ui.settings.system.update_start_failed', '无法开始升级'),
      );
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
        title={remoteVersion
          ? t('ui.settings.system.update_confirm_title', '更新到 {version}？', {
            version: remoteVersion,
          })
          : t('ui.settings.system.update_confirm_title_plain', '开始更新？')}
        size="md"
        actions={(
          <>
            <Button variant="ghost" onClick={() => setConfirmOpen(false)} disabled={starting}>
              {t('ui.settings.common.cancel', '取消')}
            </Button>
            <Button variant="primary" onClick={handleStart} disabled={starting}>
              {starting
                ? t('ui.settings.system.update_starting', '正在开始…')
                : t('ui.settings.system.update_confirm', '确认更新')}
            </Button>
          </>
        )}
      >
        <div>
          <p>{t('ui.settings.system.update_warn1', '开始更新后，正在运行的任务（回测、作业、连接等）将被中断。')}</p>
          <p className="ntq-muted">
            {t('ui.settings.system.update_warn2', '请确认已保存需要保留的工作，再继续。')}
          </p>
          {startError ? <p className="ntq-muted">{startError}</p> : null}
        </div>
      </Dialog>
    </>
  );
}

export default AppVersion;
