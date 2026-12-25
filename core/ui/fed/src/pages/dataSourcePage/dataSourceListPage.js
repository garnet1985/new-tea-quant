import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link as RouterLink } from 'react-router-dom';
import {
  Button,
  DataGrid,
  Icon,
  ListToolbar,
  Message,
  ProgressBar,
  SearchField,
  Section,
  Tag,
} from 'ui';
import { showToast } from 'ui/message/toast';
import { PageLayout } from 'ntq-ui';
import {
  fetchDataSourceFreshness,
  fetchDataSourceList,
  fetchDataSourceRenewStatus,
  startDataSourceRenew,
  getDataSourceDisplayLabel,
  getDataSourceOriginLabel,
  getDataSourceRenewTypeIcon,
  getDataSourceRenewTypeLabel,
  getDataSourceUpdateStatusLabel,
} from '../../api/dataSourceApi';
import DataEndTruncationAlert from 'containers/dataEndTruncation';
import UpdateStatusChip from 'ntq-ui/updateStatusChip';
import { progressRatio } from 'service/progress/ratio';
import { subscribePipelineSnapshot } from 'service/jobPipelineBus';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import { SETTINGS_FORCE_RENEW_HREF } from 'containers/versionPick/versionPickMarks';
import './dataSourceListPage.scss';

const LOCALE_PREFIX = 'ui.data_source.';

function RenewAccessTip({ t }) {
  return (
    <div className="data-source-renew-tip">
      <span>
        {t(
          'ui.data_source.list.renew_access_tip_1',
          '未注册：约 3 年、300 只股票的演示数据（至 2025 年底）。',
        )}
      </span>
      <span>
        {t(
          'ui.data_source.list.renew_access_tip_2',
          '注册后：约 3 年、全市场 5000+ 只股票数据（至 2025 年底）。',
        )}
      </span>
      <span>
        {t(
          'ui.data_source.list.renew_access_tip_3',
          '注册且有 1000 点数：全市场自 2008 年起的全部数据（每日更新）。',
        )}
      </span>
      <span>
        {t(
          'ui.data_source.list.renew_access_tip_force',
          '需要强制重拉某一项（含自定义数据源）时，请到设置 → 数据范围。',
        )}
      </span>
    </div>
  );
}

function formatElapsed(seconds, t) {
  const total = Math.max(0, Math.round(Number(seconds) || 0));
  if (total < 60) return t('ui.data_source.list.elapsed_sec', '{n}秒', { n: total });
  const minutes = Math.floor(total / 60);
  const rest = total % 60;
  if (minutes < 60) {
    return rest
      ? t('ui.data_source.list.elapsed_min_sec', '{m}分{s}秒', { m: minutes, s: rest })
      : t('ui.data_source.list.elapsed_min', '{m}分', { m: minutes });
  }
  const hours = Math.floor(minutes / 60);
  const min = minutes % 60;
  return min
    ? t('ui.data_source.list.elapsed_hours_min', '{h}小时{m}分', { h: hours, m: min })
    : t('ui.data_source.list.elapsed_hours', '{h}小时', { h: hours });
}

function taskPercent(run, progress) {
  if (!run || run.status !== 'running' || !progress) return 0;
  if (progress.source && progress.source !== run.source) return 0;
  const total = Number(progress.subTotal);
  const done = Number(progress.sub);
  if (!Number.isFinite(total) || total <= 0) return 0;
  return Math.max(0, Math.min(100, (done / total) * 100));
}

/** 当前数据源内部进度。数据包和按批抓取是两种步骤，不能只写一个分数。 */
function liveStepLabel(progress, t) {
  if (!progress) return '';
  const detail = String(progress.detail || '');
  const pack = detail.match(/^数据包 (\d+)\/(\d+)/);
  if (pack) {
    return t('ui.data_source.list.live_pack', '数据包 {sub}/{total}', {
      sub: pack[1],
      total: pack[2],
    });
  }
  const batch = detail.match(/^抓取 (\d+)\/(\d+)/);
  if (batch) {
    return t('ui.data_source.list.live_batch', '批次 {sub}/{total}', {
      sub: batch[1],
      total: batch[2],
    });
  }
  if (!(progress.subTotal > 0)) return '';
  return t('ui.data_source.list.live_step', '当前步骤 {sub}/{total}', {
    sub: progress.sub,
    total: progress.subTotal,
  });
}

function formatUpdatedThrough(value) {
  const raw = String(value || '').trim();
  if (!raw) return '—';
  if (/^\d{8}$/.test(raw)) return `${raw.slice(0, 4)}-${raw.slice(4, 6)}-${raw.slice(6, 8)}`;
  if (/^\d{6}$/.test(raw)) return `${raw.slice(0, 4)}-${raw.slice(4, 6)}`;
  return raw;
}

function elapsedLabel(run, nowSec, t) {
  if (!run) return '—';
  if (run.status === 'running' && run.startedAt > 0) {
    return formatElapsed(Math.max(0, nowSec - run.startedAt), t);
  }
  if (run.status === 'pending') return t('ui.data_source.list.elapsed_pending', '等待');
  if (run.totalSeconds != null && Number.isFinite(run.totalSeconds)) {
    return formatElapsed(run.totalSeconds, t);
  }
  return '—';
}

function resolveOriginLabel(origin, t) {
  const key = String(origin || '').trim().toLowerCase();
  if (key === 'userspace') return t('ui.data_source.list.origin_custom', '自定义');
  if (key === 'system' || !key) return t('ui.data_source.list.origin_system', '系统');
  return getDataSourceOriginLabel(origin);
}

function resolveAuthLabel(row, t) {
  if (!row?.requires_auth) return t('ui.data_source.list.auth_no_token', '无需 Token');
  return row.auth_ready
    ? t('ui.data_source.list.auth_configured', '已配置')
    : t('ui.data_source.list.auth_missing_token', '未配置 Token');
}

function resolveUpdateStatusLabel(row, t) {
  if (row?.freshness_pending) {
    return t('ui.data_source.list.status_computing', '计算中…');
  }
  const status = String(row?.update_status || '').trim();
  if (status === 'needs_update') {
    return t('ui.data_source.list.status_needs_update', '需要更新');
  }
  if (status === 'up_to_date') {
    return t('ui.data_source.list.status_up_to_date', '已经更新');
  }
  return getDataSourceUpdateStatusLabel(row);
}

function resolveRenewTypeLabel(row, t) {
  const key = String(row?.renew_type || '').trim().toLowerCase();
  if (key === 'incremental') return t('ui.data_source.list.mode_incremental', '增量');
  if (key === 'rolling') return t('ui.data_source.list.mode_rolling', '滚动');
  if (key === 'refresh') return t('ui.data_source.list.mode_refresh', '全量刷新');
  return getDataSourceRenewTypeLabel(row);
}

const EMPTY_JOB_PROGRESS = {
  source: '', step: 0, stepTotal: 0, sub: 0, subTotal: 0, ratio: 0,
};

function settleTasks(status) {
  const tasks = Array.isArray(status?.tasks) ? status.tasks : [];
  if (status?.running) return tasks;
  return tasks.map((task) => {
    if (task.status === 'pending') return { ...task, status: 'idle' };
    if (task.status === 'running') {
      return { ...task, status: task.totalSeconds != null ? 'done' : 'idle' };
    }
    return task;
  });
}

function sameJobProgress(a, b) {
  if (a === b) return true;
  if (!a || !b) return false;
  return a.source === b.source
    && a.step === b.step
    && a.stepTotal === b.stepTotal
    && a.sub === b.sub
    && a.subTotal === b.subTotal
    && a.ratio === b.ratio;
}

function sameRenewTasks(a, b) {
  if (a === b) return true;
  if (!Array.isArray(a) || !Array.isArray(b) || a.length !== b.length) return false;
  for (let i = 0; i < a.length; i += 1) {
    const left = a[i];
    const right = b[i];
    if (
      left.source !== right.source
      || left.status !== right.status
      || left.startedAt !== right.startedAt
      || left.totalSeconds !== right.totalSeconds
      || left.error !== right.error
    ) {
      return false;
    }
  }
  return true;
}

function DataSourceUpdateStatusCell({ row, label }) {
  return (
    <UpdateStatusChip
      status={row.update_status}
      label={label || getDataSourceUpdateStatusLabel(row)}
      pending={Boolean(row.freshness_pending)}
    />
  );
}

function DataSourceListPage() {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const [rows, setRows] = useState([]);
  const [dataEnd, setDataEnd] = useState({});
  const [loading, setLoading] = useState(true);
  const [pageReady, setPageReady] = useState(false);
  const [freshnessLoading, setFreshnessLoading] = useState(false);
  const [loadError, setLoadError] = useState('');
  const [freshnessError, setFreshnessError] = useState('');
  const [nameQuery, setNameQuery] = useState('');
  const [paginationModel, setPaginationModel] = useState({ page: 0, pageSize: 25 });
  const [renewing, setRenewing] = useState(false);
  const [renewSource, setRenewSource] = useState('');
  const [renewTasks, setRenewTasks] = useState([]);
  const [jobProgress, setJobProgress] = useState(EMPTY_JOB_PROGRESS);
  const [nowSec, setNowSec] = useState(() => Math.floor(Date.now() / 1000));
  const expectJobRef = useRef('');
  const watchRef = useRef(() => {});
  const jobProgressRef = useRef(jobProgress);
  const nowSecRef = useRef(nowSec);
  const renewingRef = useRef(renewing);
  const renewSourceRef = useRef(renewSource);
  const tRef = useRef(t);
  const rowsRef = useRef(rows);
  const loadFreshnessRef = useRef(() => {});
  const freshnessGenRef = useRef(0);
  const freshnessAppliedRef = useRef({});
  jobProgressRef.current = jobProgress;
  nowSecRef.current = nowSec;
  renewingRef.current = renewing;
  renewSourceRef.current = renewSource;
  tRef.current = t;
  rowsRef.current = rows;

  const taskByName = useMemo(() => {
    const map = {};
    renewTasks.forEach((task) => {
      if (task?.source) map[task.source] = task;
    });
    return map;
  }, [renewTasks]);

  const displayRows = useMemo(() => {
    const withRun = rows.map((row) => ({
      ...row,
      __run: taskByName[row.name],
    }));
    const q = nameQuery.trim().toLowerCase();
    if (!q) return withRun;
    return withRun.filter((r) => {
      const key = String(r.name || '').toLowerCase();
      const label = String(r.display_name || '').toLowerCase();
      const providers = String(r.providers_label || '').toLowerCase();
      return key.includes(q) || label.includes(q) || providers.includes(q);
    });
  }, [rows, nameQuery, taskByName]);


  const loadFreshness = useCallback((sourceNames, options = {}) => {
    const gen = freshnessGenRef.current + 1;
    freshnessGenRef.current = gen;
    setFreshnessLoading(true);
    setFreshnessError('');
    const names = Array.isArray(sourceNames) && sourceNames.length > 0 ? sourceNames : undefined;
    fetchDataSourceFreshness({
      ...(names ? { names } : {}),
      fresh: Boolean(options.fresh),
    })
      .then((res) => {
        const freshnessMap = res?.items && typeof res.items === 'object' ? res.items : {};
        setRows((prev) => prev.map((row) => {
          const patch = freshnessMap[row.name];
          if (!patch) return row;
          if ((freshnessAppliedRef.current[row.name] || 0) > gen) return row;
          freshnessAppliedRef.current[row.name] = gen;
          return { ...row, ...patch };
        }));
        if (res?.dataEnd && typeof res.dataEnd === 'object') {
          setDataEnd(res.dataEnd);
        }
      })
      .catch(() => {
        setFreshnessError(
          tRef.current('ui.data_source.list.freshness_error', '无法读取数据新鲜度，状态显示可能不准确。'),
        );
        setRows((prev) => prev.map((row) => ({
          ...row,
          freshness_pending: false,
        })));
      })
      .finally(() => setFreshnessLoading(false));
  }, []);
  loadFreshnessRef.current = loadFreshness;

  const load = useCallback(() => {
    setLoading(true);
    setLoadError('');
    fetchDataSourceList({ page: 1, limit: 500 })
      .then((res) => {
        const nextRows = Array.isArray(res?.data) ? res.data : [];
        setRows(nextRows);
        setDataEnd(res?.dataEnd && typeof res.dataEnd === 'object' ? res.dataEnd : {});
        setLoading(false);
        setPageReady(true);
        loadFreshness(nextRows.map((row) => row.name));
      })
      .catch((e) => {
        setRows([]);
        setDataEnd({});
        setLoadError(
          e?.message
          || tRef.current('ui.data_source.list.load_failed', '加载数据源列表失败'),
        );
        setLoading(false);
        setPageReady(true);
      });
  }, [loadFreshness]);

  // 只进页拉一次；勿跟 locale `t` 身份变化重跑（否则 list/freshness 连打）
  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- mount-only catalog load
  }, []);

  useEffect(() => {
    setPaginationModel((m) => ({ ...m, page: 0 }));
  }, [nameQuery]);

  useEffect(() => {
    // renew 是主动任务：只在「本页刚点了更新 / 管道里已有 data_renew / 正在跑」时轮询进度。
    let cancelled = false;
    let timer = 0;
    let sawRunning = false;
    let inFlight = false;
    let watching = false;
    const BUSY_POLL_MS = 1000;
    const schedule = (ms) => {
      window.clearTimeout(timer);
      timer = window.setTimeout(tick, ms);
    };
    const stopWatch = () => {
      watching = false;
      window.clearTimeout(timer);
      timer = 0;
    };
    const finish = (status) => {
      sawRunning = false;
      expectJobRef.current = '';
      stopWatch();
      setRenewing(false);
      setRenewSource('');
      if (status.error) {
        showToast({ status: 'error', content: status.error });
        loadFreshnessRef.current(undefined, { fresh: true });
        return;
      }
      showToast({
        status: status.message ? 'info' : 'success',
        content: status.message || tRef.current(
          'ui.data_source.list.renew_ended',
          '数据更新已结束',
        ),
      });
      loadFreshnessRef.current(undefined, { fresh: true });
    };
    let seenJobId = '';
    const refreshedSources = new Set();
    const freshnessAskedAt = new Map();
    const askFreshness = (sources, { pending = false } = {}) => {
      const now = Date.now();
      const ask = [];
      sources.forEach((source) => {
        if (!source) return;
        if (now - (freshnessAskedAt.get(source) || 0) < 1500) return;
        freshnessAskedAt.set(source, now);
        ask.push(source);
      });
      if (!ask.length) return;
      if (pending) {
        setRows((prev) => prev.map((row) => (
          ask.includes(row.name) ? { ...row, freshness_pending: true } : row
        )));
      }
      loadFreshnessRef.current(ask, { fresh: true });
    };
    const refreshFinishedSources = (tasks) => {
      const finished = [];
      const stale = [];
      (tasks || []).forEach((task) => {
        const source = String(task?.source || '').trim();
        if (!source || task.status !== 'done') return;
        if (!refreshedSources.has(source)) {
          refreshedSources.add(source);
          finished.push(source);
          return;
        }
        const row = rowsRef.current.find((item) => item.name === source);
        if (row && !row.freshness_pending && row.update_status === 'needs_update') {
          stale.push(source);
        }
      });
      if (finished.length) askFreshness(finished, { pending: true });
      if (stale.length) askFreshness(stale);
    };
    const tick = () => {
      if (cancelled || inFlight) return;
      inFlight = true;
      fetchDataSourceRenewStatus()
        .then((status) => {
          if (cancelled) return;
          const nextTasks = settleTasks(status);
          const nextProgress = status.progress || EMPTY_JOB_PROGRESS;
          const jobId = String(status.job_id || '').trim();
          if (jobId && jobId !== seenJobId) {
            seenJobId = jobId;
            refreshedSources.clear();
            freshnessAskedAt.clear();
          }
          setRenewTasks((prev) => (sameRenewTasks(prev, nextTasks) ? prev : nextTasks));
          setJobProgress((prev) => (sameJobProgress(prev, nextProgress) ? prev : nextProgress));
          if (status.running || sawRunning || expectJobRef.current) {
            refreshFinishedSources(nextTasks);
          }
          if (status.running) {
            sawRunning = true;
            watching = true;
            setRenewing(true);
            const current = (status.tasks || []).find((task) => task.status === 'running');
            setRenewSource(status.source || current?.source || '');
            schedule(BUSY_POLL_MS);
            return;
          }
          const expected = expectJobRef.current;
          const finishedThisClick = Boolean(expected) && status.job_id === expected;
          if (sawRunning || finishedThisClick) {
            finish(status);
            return;
          }
          // 点了开始但管道尚未标 running：短暂再探；否则停轮询
          if (expected) {
            watching = true;
            schedule(BUSY_POLL_MS);
            return;
          }
          stopWatch();
          setRenewing(false);
        })
        .catch((err) => {
          if (cancelled || err?.status === 404) return;
          if (watching || expectJobRef.current) schedule(4000);
        })
        .finally(() => {
          inFlight = false;
        });
    };
    const startWatch = () => {
      if (cancelled) return;
      watching = true;
      window.clearTimeout(timer);
      tick();
    };
    watchRef.current = startWatch;

    // 进页一次性对表：若别处已开跑则接上进度；空闲不续轮询
    tick();

    // 壳层管道发现 data_renew → 再开进度轮询（CLI / Agent 触发）
    const unsub = subscribePipelineSnapshot((snap) => {
      if (cancelled) return;
      const job = snap?.busy ? snap.job : null;
      const kind = String(job?.kind || '');
      if (kind !== 'data_renew') return;
      if (watching || renewingRef.current) return;
      expectJobRef.current = String(job?.job_id || expectJobRef.current || '');
      setJobProgress(EMPTY_JOB_PROGRESS);
      setRenewing(true);
      setRenewSource(String(job?.resource_key || '').replace(/^\*$/, '') || '');
      startWatch();
    });

    return () => {
      cancelled = true;
      stopWatch();
      unsub();
      watchRef.current = () => {};
    };
    // 轮询只跟本页生命周期走。freshness 通过 ref 调用，避免文案身份变化时拆掉监视。
  }, []);

  useEffect(() => {
    if (!renewing) return undefined;
    const id = window.setInterval(() => {
      setNowSec(Math.floor(Date.now() / 1000));
    }, 1000);
    return () => window.clearInterval(id);
  }, [renewing]);

  const runningTask = renewTasks.find((task) => task.status === 'running') || null;
  const runningPct = Math.round(taskPercent(runningTask, jobProgress));
  const runningTitle = useMemo(() => {
    const key = runningTask?.source || renewSource;
    if (!key) {
      return renewing
        ? t('ui.data_source.list.renew_sources_needed', '需要更新的数据源')
        : '';
    }
    const row = rows.find((item) => item.name === key);
    return getDataSourceDisplayLabel(row) || key;
  }, [renewSource, renewing, rows, runningTask, t]);

  useEffect(() => {
    const key = runningTask?.source;
    if (!key) return;
    const index = displayRows.findIndex((row) => row.name === key);
    if (index < 0) return;
    const page = Math.floor(index / paginationModel.pageSize);
    setPaginationModel((model) => (model.page === page ? model : { ...model, page }));
  }, [displayRows, paginationModel.pageSize, runningTask]);

  const beginRenew = useCallback(() => {
    startDataSourceRenew('')
      .then((started) => {
        if (started?.queued) {
          showToast({
            status: 'info',
            duration: 5000,
            content: started.reason || t(
              'ui.data_source.list.queue_toast',
              '已加入管道队列，当前任务结束后将自动执行',
            ),
          });
          return;
        }
        expectJobRef.current = started.job_id || '';
        setJobProgress(EMPTY_JOB_PROGRESS);
        setRenewing(true);
        setRenewSource('');
        watchRef.current();
        showToast({
          status: 'info',
          content: t('ui.data_source.list.renew_started_all', '已开始更新需要更新的数据源'),
        });
      })
      .catch((err) => {
        showToast({
          status: 'error',
          content: err?.message || t('ui.data_source.list.renew_failed_start', '无法开始更新'),
        });
      });
  }, [t]);

  const canOneClick = useMemo(
    () => rows.some((row) => !row.is_custom && row.can_renew),
    [rows],
  );

  const livePct = jobProgress.stepTotal > 0
    ? Math.round(progressRatio(jobProgress.ratio) * 100)
    : null;
  const liveSourceName = (() => {
    const key = jobProgress.source || runningTask?.source;
    const row = rows.find((item) => item.name === key);
    return getDataSourceDisplayLabel(row) || runningTitle || key || '…';
  })();
  const liveLabelParts = [
    t('ui.data_source.list.live_updating', '正在更新 {name}', {
      name: liveSourceName,
    }),
    jobProgress.stepTotal > 0
      ? t('ui.data_source.list.live_sources', '数据源已完成 {step}/{total}', {
        step: jobProgress.step,
        total: jobProgress.stepTotal,
      })
      : t('ui.data_source.list.live_fetching', '正在获取'),
    runningTask?.startedAt ? elapsedLabel(runningTask, nowSec, t) : '',
  ].filter(Boolean);

  // columns 身份保持稳定：进度/耗时走 ref，避免轮询重建列 → 单元格卸载 → Loading 动画重开
  const columns = useMemo(() => ([
    {
      field: 'display_name',
      headerName: t('ui.data_source.list.col_name', '名称'),
      minWidth: 160,
      flex: 0.4,
      valueGetter: (params) => getDataSourceDisplayLabel(params.row),
      renderCell: (params) => (
        <span className="data-source-list-cell-name">
          {params.value || params.row.name}
        </span>
      ),
    },
    {
      field: 'providers_label',
      headerName: t('ui.data_source.list.col_providers', '数据来源'),
      minWidth: 120,
      flex: 0.25,
      renderCell: (params) => (
        <span className="ntq-muted" data-ntq-help="data-source-list-providers">
          {params.value || '—'}
        </span>
      ),
    },
    {
      field: 'update_status',
      headerName: t('ui.data_source.list.col_status', '数据状态'),
      width: 180,
      valueGetter: (params) => resolveUpdateStatusLabel(params.row, t),
      renderCell: (params) => {
        const run = params.row.__run;
        const progress = jobProgressRef.current;
        if (run?.status === 'running') {
          const pct = taskPercent(run, progress);
          const detail = progress.source === run.source
            ? (liveStepLabel(progress, t) || t('ui.data_source.list.live_fetching', '正在获取'))
            : t('ui.data_source.list.live_fetching', '正在获取');
          const label = pct > 0
            ? `${detail} · ${Math.round(pct)}%`
            : detail;
          return (
            <span className="data-source-list-status-running" data-ntq-help="data-source-list-status">
              {label}
            </span>
          );
        }
        if (run?.status === 'failed') {
          return (
            <span
              className="data-source-list-status-failed"
              title={run.error || t('ui.data_source.list.renew_failed', '更新失败')}
              data-ntq-help="data-source-list-status"
            >
              <Tag status="error" variant="solid">
                {t('ui.data_source.list.renew_failed', '更新失败')}
              </Tag>
            </span>
          );
        }
        return (
          <span data-ntq-help="data-source-list-status">
            <DataSourceUpdateStatusCell
              row={params.row}
              label={resolveUpdateStatusLabel(params.row, t)}
            />
          </span>
        );
      },
    },
    {
      field: 'updated_through',
      headerName: t('ui.data_source.list.col_updated_through', '更新至'),
      width: 120,
      valueGetter: (params) => (
        params.row.freshness_pending ? '' : formatUpdatedThrough(params.row.updated_through)
      ),
      renderCell: (params) => (
        <span className="ntq-muted">
          {params.row.freshness_pending ? '—' : (params.value || '—')}
        </span>
      ),
    },
    {
      field: 'elapsed',
      headerName: t('ui.data_source.list.col_elapsed', '总耗时'),
      width: 110,
      sortable: false,
      valueGetter: (params) => elapsedLabel(params.row.__run, nowSecRef.current, t),
      renderCell: (params) => (
        <span className="data-source-list-elapsed">
          {elapsedLabel(params.row.__run, nowSecRef.current, t)}
        </span>
      ),
    },
    {
      field: 'origin',
      headerName: t('ui.data_source.list.col_origin', '来源'),
      width: 100,
      valueGetter: (params) => resolveOriginLabel(params.row.origin, t),
      renderCell: (params) => (
        <span data-ntq-help="data-source-list-origin">
          {params.row.is_custom ? (
            <Tag status="info" variant="outline">{params.value}</Tag>
          ) : (
            <Tag status="neutral" variant="outline">{params.value}</Tag>
          )}
        </span>
      ),
    },
    {
      field: 'renew_type',
      headerName: t('ui.data_source.list.col_renew_type', '更新方式'),
      width: 148,
      valueGetter: (params) => resolveRenewTypeLabel(params.row, t),
      renderCell: (params) => {
        const iconName = getDataSourceRenewTypeIcon(params.row.renew_type);
        return (
          <div className="data-source-list-cell-mode" data-ntq-help="data-source-list-renew-type">
            <Icon name={iconName} size="lg" tone="cyan" />
            <span>{params.value}</span>
          </div>
        );
      },
    },
    {
      field: 'renew_interval_length',
      headerName: t('ui.data_source.list.col_interval', '更新间隔'),
      width: 110,
      valueGetter: (params) => {
        const unit = params.row.renew_interval_unit;
        const length = params.row.renew_interval_length;
        if (length == null || length === '') return '—';
        if (unit === 'month') {
          return t('ui.data_source.list.interval_months', '{n} 个月', { n: length });
        }
        if (unit === 'quarter') {
          return t('ui.data_source.list.interval_quarters', '{n} 个季度', { n: length });
        }
        return t('ui.data_source.list.interval_days', '{n} 天', { n: length });
      },
    },
    {
      field: 'rate_limit_per_minute',
      headerName: t('ui.data_source.list.col_rate_limit', '限速'),
      width: 100,
      valueGetter: (params) => {
        const limit = params.row.rate_limit_per_minute;
        if (limit == null || limit === '') return '—';
        return t('ui.data_source.list.rate_per_min', '{n}/分钟', { n: limit });
      },
      renderCell: (params) => (
        <span data-ntq-help="data-source-list-rate-limit">{params.value}</span>
      ),
    },
    {
      field: 'auth_ready',
      headerName: t('ui.data_source.list.col_auth', '认证'),
      width: 120,
      valueGetter: (params) => resolveAuthLabel(params.row, t),
      renderCell: (params) => {
        const row = params.row;
        if (!row.requires_auth) {
          return (
            <span data-ntq-help="data-source-list-auth">
              <Tag status="neutral" variant="outline">{params.value}</Tag>
            </span>
          );
        }
        if (row.auth_ready) {
          return (
            <span data-ntq-help="data-source-list-auth">
              <Tag status="success" variant="solid">{params.value}</Tag>
            </span>
          );
        }
        return (
          <span
            className="data-source-list-auth-warn"
            title={row.auth_hint || t('ui.data_source.list.auth_title_missing', '未配置 Token')}
            data-ntq-help="data-source-list-auth"
          >
            <Tag status="warning" variant="outline">{params.value}</Tag>
          </span>
        );
      },
    },
  ]), [t]);

  const statusTag = renewing
    ? {
      label: t('ui.data_source.list.status_updating', '更新中…'),
      status: 'warning',
      variant: 'solid',
    }
    : {
      label: t('ui.data_source.list.status_ready', '就绪'),
      status: 'neutral',
      variant: 'outline',
    };

  return (
    <PageLayout
      className="data-source-list-page"
      localePrefix={LOCALE_PREFIX}
      breadcrumbsItems={[{
        label: t('ui.data_source.list.breadcrumb_advanced', '高级功能'),
        to: '/advanced/tags',
      }]}
      breadcrumbsCurrent={t('ui.data_source.list.breadcrumb_current', '数据源接入')}
      bannerTitle={t('ui.data_source.list.banner_title', '数据源接入')}
      bannerDescription={t(
        'ui.data_source.list.banner_description',
        '查看已接入的外部数据源，并更新本地行情与基础数据。',
      )}
      bannerRightSlot={(
        <Tag status={statusTag.status} variant={statusTag.variant}>
          {statusTag.label}
        </Tag>
      )}
      loading={!pageReady}
      loadingMessage={t('ui.data_source.list.loading', '正在加载数据源…')}
    >
      <Section className="data-source-list-page__stack" gap="md">
        {loadError ? <Message status="error">{loadError}</Message> : null}
        {freshnessError ? (
          <Message status="warning" onClose={() => setFreshnessError('')}>
            {freshnessError}
          </Message>
        ) : null}
        <DataEndTruncationAlert dataEnd={dataEnd} />
        <Message status="info">
          <div className="data-source-list-force-tip">
            {t(
              'ui.data_source.list.force_tip',
              '当前页面只能一键更新。如果您需要单独强制更新个别数据源，请到',
            )}
            {' '}
            <RouterLink className="ntq-link" to={SETTINGS_FORCE_RENEW_HREF}>
              {t('ui.data_source.list.force_tip_link', '设置 → 数据范围')}
            </RouterLink>
            {t('ui.data_source.list.force_tip_end', ' 进行改动。但注意，强制更新单个数据源可能会打乱数据之间的依赖并且可能需要花费较长时间，请谨慎使用。')}
          </div>
        </Message>

        <Section className="data-source-list-grid" gap="md">
          <ListToolbar
            search={(
              <SearchField
                fluid
                surface="glass"
                placeholder={t(
                  'ui.data_source.list.search_ph',
                  '搜索名称、标识或数据供应商',
                )}
                label={t('ui.data_source.list.search_label', '搜索数据源')}
                value={nameQuery}
                onChange={(e) => setNameQuery(e.target.value)}
              />
            )}
            actions={(
              <>
                <Button
                  variant="primary"
                  icon="play"
                  tooltip={<RenewAccessTip t={t} />}
                  onClick={beginRenew}
                  disabled={loading || renewing || !canOneClick}
                >
                  {renewing && !renewSource
                    ? t('ui.data_source.list.renew_updating', '更新中…')
                    : t('ui.data_source.list.renew_all', '一键更新')}
                </Button>
                <Button
                  variant="glass"
                  icon="refresh"
                  onClick={load}
                  disabled={loading || freshnessLoading}
                >
                  {t('ui.data_source.list.refresh', '刷新列表')}
                </Button>
              </>
            )}
          />

          {renewing ? (
            <ProgressBar
              className="data-source-list-live"
              size="md"
              value={livePct}
              label={liveLabelParts.join(' · ')}
              showPercent={livePct != null}
            />
          ) : null}

          <div
            className="data-source-list-grid-body"
            style={{ '--data-source-renew-pct': `${runningPct}%` }}
          >
            <DataGrid
              autoHeight
              rows={displayRows}
              columns={columns}
              loading={loading}
              pageSizeOptions={[10, 25, 50, 100]}
              paginationModel={paginationModel}
              onPaginationModelChange={setPaginationModel}
              getRowId={(row) => row.id}
              getRowClassName={(params) => (
                params.row?.__run?.status === 'running' ? 'data-source-list-row--renewing' : ''
              )}
            />
          </div>
        </Section>
      </Section>
    </PageLayout>
  );
}

export default DataSourceListPage;
