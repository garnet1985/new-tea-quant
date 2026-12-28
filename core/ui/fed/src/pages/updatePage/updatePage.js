import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button, Heading, Loading, Message, ProgressBar, Section } from 'ui';
import { fetchUpdateStatus } from 'api/updateApi';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import './updatePage.scss';

const LOCALE_PREFIX = 'ui.update.';

function phasePercent(phases) {
  const list = Array.isArray(phases) ? phases : [];
  if (!list.length) return 0;
  const done = list.filter((p) => p.state === 'done').length;
  const active = list.some((p) => p.state === 'active') ? 0.45 : 0;
  return Math.min(99, Math.round(((done + active) / list.length) * 100));
}

/**
 * 升级分步页：新 BFF ready 后轮询 marker；覆盖依赖 / DB / plan 等长步骤。
 */
function UpdatePage() {
  const navigate = useNavigate();
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const [status, setStatus] = useState(null);
  const [error, setError] = useState('');
  const [pollWarning, setPollWarning] = useState('');

  useEffect(() => {
    let alive = true;
    const tick = () => {
      fetchUpdateStatus()
        .then((next) => {
          if (!alive) return;
          setStatus(next);
          setPollWarning('');
          setError('');
          if (next && !next.in_progress && next.session?.pending_completion_message === false) {
            // 完成后由 completion guard 处理；此处可回欢迎页
          }
        })
        .catch((err) => {
          if (!alive) return;
          // 切换期 BFF 可能短暂不可达
          setPollWarning(
            err?.message ||
              t('ui.update.poll_warning', '暂时无法连接升级状态，正在重试…'),
          );
        });
    };
    tick();
    const id = setInterval(tick, 1000);
    return () => {
      alive = false;
      clearInterval(id);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- poll on mount; t fallback only for catch
  }, []);

  const phases = useMemo(() => status?.phases || [], [status?.phases]);
  const percent = useMemo(() => phasePercent(phases), [phases]);
  const inProgress = Boolean(status?.in_progress);
  const target = status?.target_version || status?.session?.target_version || '';
  const fromVer = status?.from_version || status?.local_version || '';

  if (!status && !pollWarning && !error) {
    return (
      <Loading
        variant="page"
        message={t('ui.update.loading', '检查升级状态…')}
        className="ntq-loading--min-40vh"
      />
    );
  }

  let versionLine = t('ui.update.keep_open', '请勿关闭本窗口或强制结束进程。');
  if (fromVer && target) {
    versionLine = t('ui.update.upgrade_range', '从 {from} 升级到 {target}', {
      from: fromVer,
      target,
    });
  } else if (target) {
    versionLine = t('ui.update.target', '目标版本 {target}', { target });
  }

  return (
    <div className="ntq-update-page">
      <div className="ntq-content-inner ntq-update-page__inner">
        <Section gap="lg">
          <Heading level="h1" gap="sm">
            {t('ui.update.title', '正在更新')}
          </Heading>
          <p className="ntq-muted">{versionLine}</p>

          {pollWarning ? <Message status="warning">{pollWarning}</Message> : null}
          {error ? <Message status="error">{error}</Message> : null}

          {!inProgress && status ? (
            <Message status="info">
              {t(
                'ui.update.idle_message',
                '当前没有进行中的升级。若刚刚完成更新，应用会自动回到您之前的位置。',
              )}
            </Message>
          ) : null}

          {inProgress && !status.progress_ui_ready ? (
            <Message status="info">
              {t(
                'ui.update.ready_hint',
                '正在切换到新版本（短暂中断属正常）。新服务就绪后将显示详细进度。',
              )}
            </Message>
          ) : null}

          <div className="ntq-update-page__progress">
            <ProgressBar value={inProgress ? percent : 100} />
            <p className="ntq-muted ntq-update-page__stage">
              {status?.stage_label ||
                (inProgress
                  ? t('ui.update.processing', '处理中…')
                  : t('ui.update.stage_idle', '空闲'))}
            </p>
          </div>

          <ol className="ntq-update-page__phases">
            {phases.map((phase) => (
              <li
                key={phase.id}
                className={`ntq-update-page__phase ntq-update-page__phase--${phase.state || 'pending'}`}
              >
                {phase.label}
              </li>
            ))}
          </ol>

          <p className="ntq-muted">
            {t(
              'ui.update.note',
              '升级过程中正在运行的任务会被中断。依赖安装或数据脚本可能需要较长时间，请耐心等待。',
            )}
          </p>

          {!inProgress ? (
            <Button variant="ghost" onClick={() => navigate('/welcome')}>
              {t('ui.update.back', '返回')}
            </Button>
          ) : null}
        </Section>
      </div>
    </div>
  );
}

export default UpdatePage;
