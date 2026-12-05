import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link as RouterLink } from 'react-router-dom';
import { Button, Icon, Loading, ProgressBar, showToast } from 'ui';
import { abandonPipelineJob, cancelPipelineJob } from 'api/runtimeApi';
import { jobDeepLink, jobDisplayName } from 'service/jobPipelineLinks';
import { publishPipelineSnapshot, subscribePipelineSnapshot } from 'service/jobPipelineBus';
import { dismissUnreadJob, subscribeUnreadJobs } from 'service/jobPipelineUnread';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import logClientError from 'service/logClientError';
import './style.scss';

const SHELL_PREFIX = 'ui.shell.';

function statusKey(row) {
  if (row?.cancel_requested) return 'cancelling';
  return String(row?.status || '').trim().toLowerCase() || '';
}

function statusLabel(row, t) {
  const s = statusKey(row);
  if (s === 'cancelling') return t('ui.shell.pipeline.status_cancelling', '取消中');
  if (s === 'stale') return t('ui.shell.pipeline.status_stale', '超时');
  if (s === 'running') return t('ui.shell.pipeline.status_running', '运行中');
  if (s === 'pending') return t('ui.shell.pipeline.status_pending', '排队中');
  if (s === 'completed') return t('ui.shell.pipeline.status_completed', '成功');
  if (s === 'failed') return t('ui.shell.pipeline.status_failed', '失败');
  if (s === 'cancelled') return t('ui.shell.pipeline.status_cancelled', '取消');
  return s || '—';
}

function statusClass(row) {
  const s = statusKey(row);
  if (s === 'cancelling' || s === 'cancelled') return 'ntq-job-pipeline-dock__status--cancelling';
  if (s === 'stale') return 'ntq-job-pipeline-dock__status--stale';
  if (s === 'pending') return 'ntq-job-pipeline-dock__status--pending';
  if (s === 'completed') return 'ntq-job-pipeline-dock__status--completed';
  if (s === 'failed') return 'ntq-job-pipeline-dock__status--failed';
  return 'ntq-job-pipeline-dock__status--running';
}

function progressPercent(row) {
  // 成功结束时后端常停在最后一次上报的 percent（未刷到 100）；展示上按满格处理。
  if (statusKey(row) === 'completed') return 100;
  const pct = Number(row?.progress?.percent);
  if (!Number.isFinite(pct)) return null;
  return Math.max(0, Math.min(100, pct));
}

function parseTimeMs(value) {
  if (value == null || value === '') return null;
  if (typeof value === 'number' && Number.isFinite(value)) return value;
  const raw = String(value).trim();
  if (!raw) return null;
  if (/^\d+$/.test(raw)) {
    const n = Number(raw);
    return Number.isFinite(n) ? n : null;
  }
  const ms = Date.parse(raw);
  return Number.isFinite(ms) ? ms : null;
}

/** 墙钟已运行时长；完成后冻结到 finished_at。 */
function formatElapsed(row, nowMs) {
  const start = parseTimeMs(row?.started_at);
  if (start == null) return '—';
  const s = statusKey(row);
  const ended = s === 'running' || s === 'stale' || s === 'cancelling' || s === 'pending'
    ? nowMs
    : (parseTimeMs(row?.finished_at) ?? nowMs);
  const sec = Math.max(0, Math.floor((ended - start) / 1000));
  if (sec < 60) return `${sec}s`;
  const mins = Math.floor(sec / 60);
  if (mins < 60) return `${mins}m`;
  const hours = Math.floor(mins / 60);
  const rem = mins % 60;
  return rem > 0 ? `${hours}h${rem}m` : `${hours}h`;
}

function JobPipelineDock() {
  const { t } = useLocaleMessages(SHELL_PREFIX);
  const [snap, setSnap] = useState(null);
  const [unread, setUnread] = useState([]);
  const [open, setOpen] = useState(false);
  const [cancellingId, setCancellingId] = useState('');
  const [nowMs, setNowMs] = useState(() => Date.now());

  useEffect(() => subscribePipelineSnapshot(setSnap), []);
  useEffect(() => subscribeUnreadJobs(setUnread), []);

  const activeJobs = useMemo(() => {
    if (Array.isArray(snap?.jobs) && snap.jobs.length) return snap.jobs;
    const rows = [];
    if (snap?.job) rows.push(snap.job);
    if (Array.isArray(snap?.pending)) rows.push(...snap.pending);
    return rows;
  }, [snap]);

  const jobs = useMemo(() => {
    const activeIds = new Set(activeJobs.map((row) => String(row?.job_id || '')).filter(Boolean));
    const unreadRows = unread.filter((row) => !activeIds.has(String(row?.job_id || '')));
    return [...activeJobs, ...unreadRows];
  }, [activeJobs, unread]);

  const hasLiveElapsed = useMemo(
    () => jobs.some((row) => {
      const s = statusKey(row);
      return s === 'running' || s === 'stale' || s === 'cancelling' || s === 'pending';
    }),
    [jobs],
  );

  useEffect(() => {
    if (!open && !hasLiveElapsed) return undefined;
    setNowMs(Date.now());
    const timerId = window.setInterval(() => setNowMs(Date.now()), 1000);
    return () => window.clearInterval(timerId);
  }, [open, hasLiveElapsed]);

  const pendingCount = Number(snap?.pending_count || 0)
    || activeJobs.filter((row) => String(row?.status || '') === 'pending').length;
  const running = snap?.job
    || activeJobs.find((row) => {
      const s = String(row?.status || '');
      return s === 'running' || s === 'stale';
    })
    || null;
  const unreadCount = unread.length;

  const handleCancel = useCallback(async (jobId) => {
    const id = String(jobId || '').trim();
    if (!id || cancellingId) return;
    setCancellingId(id);
    try {
      const out = await cancelPipelineJob(id);
      if (out?.pipeline) publishPipelineSnapshot(out.pipeline);
      showToast({
        status: 'info',
        duration: 3200,
        content: out?.reason || t('ui.shell.pipeline.toast_cancel_queued', '已从队列取消该任务'),
      });
    } catch (error) {
      logClientError('jobPipelineDock.cancel', error, id);
      showToast({
        status: 'error',
        duration: 4200,
        content: error?.message || t('ui.shell.pipeline.toast_cancel_failed', '取消失败'),
      });
    } finally {
      setCancellingId('');
    }
  }, [cancellingId, t]);

  const handleAbandon = useCallback(async (jobId) => {
    const id = String(jobId || '').trim();
    if (!id || cancellingId) return;
    setCancellingId(id);
    try {
      const out = await abandonPipelineJob(id);
      if (out?.pipeline) publishPipelineSnapshot(out.pipeline);
      showToast({
        status: 'info',
        duration: 3200,
        content: out?.reason || t('ui.shell.pipeline.toast_abandon', '已取消该任务，管道已释放'),
      });
    } catch (error) {
      logClientError('jobPipelineDock.abandon', error, id);
      showToast({
        status: 'error',
        duration: 4200,
        content: error?.message || t('ui.shell.pipeline.toast_cancel_failed', '取消失败'),
      });
    } finally {
      setCancellingId('');
    }
  }, [cancellingId, t]);

  const handleView = useCallback((jobId) => {
    dismissUnreadJob(jobId);
    setOpen(false);
  }, []);

  let markerText = t('ui.shell.pipeline.marker_idle', '无任务');
  if (running) {
    if (String(running.status || '') === 'stale') {
      markerText = pendingCount > 0
        ? t('ui.shell.pipeline.marker_stale_queued', '超时 · 排队 {count}', { count: pendingCount })
        : t('ui.shell.pipeline.marker_stale', '超时');
    } else if (running.cancel_requested) {
      markerText = t('ui.shell.pipeline.marker_cancelling', '取消中');
    } else {
      const pct = Number(running?.progress?.percent);
      const runLabel = Number.isFinite(pct) && pct > 0
        ? t('ui.shell.pipeline.marker_running_pct', '运行中 {pct}%', { pct })
        : t('ui.shell.pipeline.marker_running', '运行中');
      markerText = pendingCount > 0
        ? t('ui.shell.pipeline.marker_running_queued', '{run} · 排队 {count}', {
          run: runLabel,
          count: pendingCount,
        })
        : runLabel;
    }
  } else if (pendingCount > 0) {
    markerText = t('ui.shell.pipeline.marker_queued', '排队 {count}', { count: pendingCount });
  } else if (unreadCount > 0) {
    markerText = unreadCount > 1
      ? t('ui.shell.pipeline.marker_unread_n', '待查看 · {count}', { count: unreadCount })
      : t('ui.shell.pipeline.marker_unread', '待查看');
  }

  return (
    <div className="ntq-job-pipeline-dock">
      {open ? (
        <div className="ntq-job-pipeline-dock__panel">
          <div className="ntq-job-pipeline-dock__panel-head">
            <h3 className="ntq-job-pipeline-dock__panel-title">
              {t('ui.shell.pipeline.title', '任务管道')}
            </h3>
            <Button
              variant="ghost"
              icon="expandMore"
              aria-label={t('ui.shell.pipeline.collapse_aria', '收起管道')}
              onClick={() => setOpen(false)}
            />
          </div>
          {jobs.length === 0 ? (
            <p className="ntq-job-pipeline-dock__empty">
              {t('ui.shell.pipeline.empty', '当前没有运行、排队或待查看的任务')}
            </p>
          ) : (
            <table className="ntq-job-pipeline-dock__table">
              <thead>
                <tr>
                  <th>{t('ui.shell.pipeline.col_job', '任务')}</th>
                  <th className="ntq-job-pipeline-dock__col-status">
                    {t('ui.shell.pipeline.col_status', '状态')}
                  </th>
                  <th className="ntq-job-pipeline-dock__col-progress">
                    {t('ui.shell.pipeline.col_progress', '进度')}
                  </th>
                  <th className="ntq-job-pipeline-dock__col-elapsed">
                    {t('ui.shell.pipeline.col_elapsed', '已运行')}
                  </th>
                  <th className="ntq-job-pipeline-dock__col-page">
                    {t('ui.shell.pipeline.col_page', '页面')}
                  </th>
                  <th className="ntq-job-pipeline-dock__col-actions">
                    {t('ui.shell.pipeline.col_actions', '操作')}
                  </th>
                </tr>
              </thead>
              <tbody>
                {jobs.map((row) => {
                  const id = String(row.job_id || '');
                  const key = statusKey(row);
                  const pending = key === 'pending';
                  const completed = key === 'completed';
                  const stale = key === 'stale';
                  const live = key === 'running' || stale || key === 'cancelling';
                  const href = jobDeepLink(row);
                  const name = jobDisplayName(row, t);
                  const detail = String(row?.progress?.detail || '').trim();
                  const pct = live ? progressPercent(row) : (completed ? progressPercent(row) : null);
                  const showBar = pct != null && (live || completed);
                  return (
                    <tr key={id || `${row.kind}-${row.resource_key}-${key}`}>
                      <td>
                        <p className="ntq-job-pipeline-dock__job-name" title={name}>
                          {name}
                        </p>
                      </td>
                      <td>
                        <span className={['ntq-job-pipeline-dock__status', statusClass(row)].join(' ')}>
                          {statusLabel(row, t)}
                        </span>
                      </td>
                      <td>
                        {showBar ? (
                          <div
                            className="ntq-job-pipeline-dock__progress"
                            title={detail || `${pct}%`}
                          >
                            <ProgressBar
                              value={pct}
                              size="sm"
                              className="ntq-job-pipeline-dock__progress-bar"
                            />
                          </div>
                        ) : (
                          <span className="ntq-job-pipeline-dock__empty-cell">—</span>
                        )}
                      </td>
                      <td>
                        <span className="ntq-job-pipeline-dock__elapsed">
                          {formatElapsed(row, nowMs)}
                        </span>
                      </td>
                      <td>
                        {href ? (
                          <RouterLink
                            className="ntq-link ntq-job-pipeline-dock__job-link"
                            to={href}
                            onClick={() => {
                              if (completed) handleView(id);
                              else setOpen(false);
                            }}
                          >
                            {t('ui.shell.pipeline.enter_page', '进入页面')}
                          </RouterLink>
                        ) : (
                          <span className="ntq-job-pipeline-dock__empty-cell">—</span>
                        )}
                      </td>
                      <td align="right">
                        {pending || (key === 'running' && !row?.cancel_requested) ? (
                          <Button
                            variant="ghost"
                            disabled={Boolean(cancellingId)}
                            onClick={() => handleCancel(id)}
                          >
                            {cancellingId === id
                              ? t('ui.shell.pipeline.cancelling', '取消中…')
                              : t('ui.shell.pipeline.cancel', '取消')}
                          </Button>
                        ) : null}
                        {stale ? (
                          <Button
                            variant="ghost"
                            disabled={Boolean(cancellingId)}
                            onClick={() => handleAbandon(id)}
                          >
                            {cancellingId === id
                              ? t('ui.shell.pipeline.cancelling', '取消中…')
                              : t('ui.shell.pipeline.cancel', '取消')}
                          </Button>
                        ) : null}
                        {completed && !href ? (
                          <Button
                            variant="ghost"
                            onClick={() => dismissUnreadJob(id)}
                          >
                            {t('ui.shell.pipeline.dismiss', '知道了')}
                          </Button>
                        ) : null}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>
      ) : null}

      <button
        type="button"
        className={[
          'ntq-job-pipeline-dock__marker',
          open ? 'ntq-job-pipeline-dock__marker--open' : '',
          running && String(running.status || '') === 'stale'
            ? 'ntq-job-pipeline-dock__marker--stale'
            : '',
          running && String(running.status || '') !== 'stale'
            ? 'ntq-job-pipeline-dock__marker--running'
            : '',
          !running && pendingCount > 0 ? 'ntq-job-pipeline-dock__marker--pending' : '',
          !running && pendingCount === 0 && unreadCount > 0
            ? 'ntq-job-pipeline-dock__marker--unread'
            : '',
        ].filter(Boolean).join(' ')}
        aria-expanded={open}
        aria-label={t('ui.shell.pipeline.open_aria', '打开任务管道')}
        onClick={() => setOpen((v) => !v)}
      >
        {running && String(running.status || '') !== 'stale' ? (
          <Loading
            variant="inline"
            className="ntq-job-pipeline-dock__spin"
            aria-label={t('ui.shell.pipeline.loading_aria', '加载中')}
          />
        ) : (
          <Icon name="syncAlt" size="sm" className="ntq-job-pipeline-dock__marker-icon" />
        )}
        <span className="ntq-job-pipeline-dock__marker-text">{markerText}</span>
      </button>
    </div>
  );
}

export default JobPipelineDock;
