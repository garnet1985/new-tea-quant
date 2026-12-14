import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link as RouterLink, useSearchParams } from 'react-router-dom';
import {
  Button,
  HelpTooltip,
  Loading,
  Section,
  Tag,
} from 'ui';
import { PageLayout } from 'ntq-ui';
import {
  fetchStrategyList,
  fetchStrategyScanContext,
  fetchStrategyScanProgress,
  fetchStrategyScanReadiness,
  getStrategyDisplayLabel,
  getStrategyDesignPath,
  startStrategyScan,
} from '../../api/strategyApi';
import {
  fetchPostProcessProcessors,
  setPostProcessRunEnabled,
} from '../../api/postProcessApi';
import {
  groupStrategiesByCategory,
  readStrategyListCategoryQuery,
  STRATEGY_LIST_CATEGORY_PARAM,
} from 'containers/strategyCategory';
import { buildStrategyDesignNavState } from 'containers/strategyDesign';
import { notifyTaskSuccess } from '../../service/feedbackPromptBus';
import { formatDateTime } from '../../service/format/formatDateTime';
import { readPresenterHistory, readPresenterScanUi } from './presenterScanReport';
import {
  formatScanDate,
  formatStrategyVersionLabel,
  readOpportunityCount,
  readWorkbenchVersion,
  scanVersionStaleTip,
  scanSettingsStaleTip,
} from './scanHelpers';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import ScanSettingsSection from './scanSettingsSection';
import ScanStrategyListSection from './scanStrategyListSection';
import ScanReportSection from './scanReportSection';
import ScanDetailDialog from './scanDetailDialog';
import './style.scss';

const LOCALE_PREFIX = 'ui.scan.';

function Scan() {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const [searchParams, setSearchParams] = useSearchParams();
  const [mode, setMode] = useState('');
  const modeTouched = useRef(false);
  const [dataEnd, setDataEnd] = useState({});
  const [demoScanCutoffDate, setDemoScanCutoffDate] = useState('');
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [pageReady, setPageReady] = useState(false);
  const [contextLoading, setContextLoading] = useState(true);
  const [readinessLoading, setReadinessLoading] = useState(false);
  const [loadError, setLoadError] = useState('');
  const [readinessError, setReadinessError] = useState('');
  const [nameQuery, setNameQuery] = useState('');

  const [runningStrategyId, setRunningStrategyId] = useState('');
  const [runningJobId, setRunningJobId] = useState('');
  const [runError, setRunError] = useState('');
  const [progress, setProgress] = useState({
    pct: 0,
    label: t('ui.scan.progress.prepare', '准备扫描…'),
  });

  const [results, setResults] = useState({});
  const [postProcessors, setPostProcessors] = useState([]);
  const [runPostProcess, setRunPostProcess] = useState(true);
  const [reportVisible, setReportVisible] = useState(false);
  const [reportStrategyId, setReportStrategyId] = useState('');
  const [reportStrategyName, setReportStrategyName] = useState('');
  const [scanTriggeredAt, setScanTriggeredAt] = useState('');
  const [reportGeneratedAt, setReportGeneratedAt] = useState('');
  const [reportDemo, setReportDemo] = useState(null);

  const [scanPrimaryById, setScanPrimaryById] = useState({});
  const [scanGateById, setScanGateById] = useState({});
  const [strictBlockReason, setStrictBlockReason] = useState('');

  const [detailOpen, setDetailOpen] = useState(false);
  const [detailStrategyId, setDetailStrategyId] = useState('');

  const pollRef = useRef({ timeoutId: null });
  const readinessReqRef = useRef(0);
  const selectedChipRef = useRef(null);
  const running = Boolean(runningStrategyId) && Boolean(runningJobId);

  const categoryQuery = readStrategyListCategoryQuery(searchParams);

  const reportPayload = useMemo(() => results?.[reportStrategyId] || null, [results, reportStrategyId]);
  const detailPayload = useMemo(() => results?.[detailStrategyId] || null, [results, detailStrategyId]);
  const detailPresenterUi = useMemo(() => {
    if (!runPostProcess || detailPayload?.post_process?.skipped) return null;
    return readPresenterScanUi(detailPayload);
  }, [detailPayload, runPostProcess]);
  const detailStrategyName = useMemo(() => {
    if (!detailStrategyId) return '';
    const row = rows.find((r) => r.id === detailStrategyId);
    return getStrategyDisplayLabel(row) || detailStrategyId;
  }, [detailStrategyId, rows]);
  const detailPresenterHistory = useMemo(() => {
    const key = String(
      detailPayload?.strategy_key
      || detailPayload?.strategyKey
      || detailStrategyId
      || '',
    ).trim();
    return readPresenterHistory(detailPresenterUi, key);
  }, [detailPresenterUi, detailPayload, detailStrategyId]);

  const catalogGroups = useMemo(() => groupStrategiesByCategory(rows), [rows]);

  const categoryFilteredRows = useMemo(() => {
    if (!categoryQuery) return rows;
    const match = catalogGroups.find((g) => g.queryValue === categoryQuery);
    return match ? match.rows : [];
  }, [rows, categoryQuery, catalogGroups]);

  const catalogHasSelectedCategory = Boolean(
    !categoryQuery || catalogGroups.some((g) => g.queryValue === categoryQuery),
  );

  const displayRows = useMemo(() => {
    const q = nameQuery.trim().toLowerCase();
    if (!q) return categoryFilteredRows;
    return categoryFilteredRows.filter((r) => {
      const id = String(r.name || '').toLowerCase();
      const path = String(r.path || '').toLowerCase();
      const key = String(r.key || '').toLowerCase();
      const label = String(r.display_name || getStrategyDisplayLabel(r) || '').toLowerCase();
      const desc = String(r.description || '').toLowerCase();
      const category = String(r.category || '').toLowerCase();
      return (
        id.includes(q)
        || path.includes(q)
        || key.includes(q)
        || label.includes(q)
        || desc.includes(q)
        || category.includes(q)
      );
    });
  }, [categoryFilteredRows, nameQuery]);

  const groupedRows = useMemo(
    () => groupStrategiesByCategory(displayRows),
    [displayRows],
  );

  const setCategoryQuery = useCallback((nextQuery) => {
    const q = String(nextQuery || '').trim();
    if (q === categoryQuery) return;
    setSearchParams((prev) => {
      const next = new URLSearchParams(prev);
      if (q) next.set(STRATEGY_LIST_CATEGORY_PARAM, q);
      else next.delete(STRATEGY_LIST_CATEGORY_PARAM);
      return next;
    });
  }, [categoryQuery, setSearchParams]);

  const toggleCategoryQuery = useCallback((queryValue) => {
    const q = String(queryValue || '').trim();
    setCategoryQuery(q && q === categoryQuery ? '' : q);
  }, [categoryQuery, setCategoryQuery]);

  const load = useCallback(() => {
    setLoading(true);
    setContextLoading(true);
    setReadinessLoading(true);
    readinessReqRef.current += 1;
    setLoadError('');
    setScanPrimaryById({});
    setScanGateById({});

    fetchStrategyList()
      .then((listRes) => {
        setRows(Array.isArray(listRes?.data) ? listRes.data : []);
      })
      .catch((e) => {
        setRows([]);
        setLoadError(e?.message || t('ui.scan.load_failed', '加载策略列表失败'));
      })
      .finally(() => {
        setLoading(false);
        setPageReady(true);
      });

    fetchStrategyScanContext()
      .then((ctxRes) => {
        setDataEnd(ctxRes?.dataEnd && typeof ctxRes.dataEnd === 'object' ? ctxRes.dataEnd : {});
        setDemoScanCutoffDate(String(ctxRes?.demoScanCutoffDate || '').trim());
        setRunPostProcess(ctxRes?.enablePostProcess !== false);
        if (!modeTouched.current) {
          setMode(ctxRes?.defaultDemo === true ? 'demo' : 'strict');
        }
      })
      .catch(() => {
        setDataEnd({});
        setDemoScanCutoffDate('');
        if (!modeTouched.current) setMode('demo');
      })
      .finally(() => setContextLoading(false));

    fetchPostProcessProcessors()
      .then((res) => {
        const items = Array.isArray(res?.data) ? res.data : [];
        setPostProcessors(items);
      })
      .catch(() => {
        setPostProcessors([]);
      });
  }, [t]);

  const enabledPostProcessors = useMemo(
    () => postProcessors.filter((row) => row.is_enabled),
    [postProcessors],
  );

  const demoCutoffLabel = useMemo(() => {
    const formatted = formatScanDate(demoScanCutoffDate);
    if (formatted) return formatted;
    const effective = formatScanDate(dataEnd?.effective_end_date);
    if (effective) return effective;
    return '—';
  }, [demoScanCutoffDate, dataEnd?.effective_end_date]);

  const refreshScanPrimaryActions = useCallback((options = {}) => {
    const silent = Boolean(options.silent);
    if (mode !== 'demo' && mode !== 'strict') return;
    const demo = mode === 'demo';
    const list = Array.isArray(rows) ? rows.filter((r) => r?.name) : [];
    const reqId = readinessReqRef.current + 1;
    readinessReqRef.current = reqId;
    if (!silent) setReadinessLoading(true);
    setReadinessError('');

    if (list.length === 0) {
      if (readinessReqRef.current !== reqId) return;
      setScanPrimaryById({});
      setScanGateById({});
      setStrictBlockReason('');
      if (!silent) setReadinessLoading(false);
      return;
    }

    Promise.all(
      list.map((r) => fetchStrategyScanReadiness(r.name, { demo }).then((x) => ({
        id: r.id,
        action: x.primary_action === 'rerun' ? 'rerun' : 'run',
        report: x.report,
        canScan: x.can_scan === true,
        blockReason: String(x.block_reason || '').trim(),
        settingsStale: Boolean(x.settings_stale),
        versionStale: Boolean(x.version_stale),
        currentVersion: Number(x.current_workbench_version) || 0,
        scannedVersion: readWorkbenchVersion(x.report),
      }))),
    )
      .then((pairs) => {
        if (readinessReqRef.current !== reqId) return;
        const next = {};
        const gates = {};
        let sharedBlock = '';
        pairs.forEach(({
          id,
          action,
          canScan,
          blockReason,
          settingsStale,
          versionStale,
          currentVersion,
          scannedVersion,
        }) => {
          next[id] = action;
          gates[id] = {
            canScan,
            blockReason,
            settingsStale,
            versionStale,
            currentVersion,
            scannedVersion,
          };
          if (!sharedBlock && blockReason) sharedBlock = blockReason;
        });
        setScanPrimaryById(next);
        setScanGateById(gates);
        setStrictBlockReason(sharedBlock);
        setReadinessError('');
        if (sharedBlock) setRunError('');
        setResults((prev) => {
          const o = { ...(prev || {}) };
          pairs.forEach(({ id, action, report }) => {
            if (report && typeof report === 'object' && readOpportunityCount(report) != null) {
              o[id] = report;
            } else if (action === 'run') {
              if (readOpportunityCount(o[id]) == null) delete o[id];
            }
          });
          return o;
        });
      })
      .catch(() => {
        if (readinessReqRef.current !== reqId) return;
        setScanPrimaryById({});
        setScanGateById({});
        setStrictBlockReason('');
        setReadinessError(t('ui.scan.readiness_failed', '无法读取扫描就绪状态，部分操作可能不可用。'));
      })
      .finally(() => {
        if (readinessReqRef.current !== reqId) return;
        if (!silent) setReadinessLoading(false);
      });
  }, [rows, mode, t]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (loading) return undefined;
    refreshScanPrimaryActions();
    return undefined;
  }, [loading, refreshScanPrimaryActions]);

  useEffect(() => {
    selectedChipRef.current?.scrollIntoView({
      behavior: 'smooth',
      inline: 'nearest',
      block: 'nearest',
    });
  }, [categoryQuery]);

  useEffect(() => () => {
    if (pollRef.current.timeoutId) window.clearTimeout(pollRef.current.timeoutId);
  }, []);

  const openDetail = useCallback((strategyId) => {
    if (!strategyId) return;
    if (!results?.[strategyId]) return;
    setDetailStrategyId(strategyId);
    setDetailOpen(true);
  }, [results]);

  const closeDetail = () => {
    setDetailOpen(false);
    setDetailStrategyId('');
  };

  const columns = useMemo(() => ([
    {
      field: 'display_name',
      headerName: t('ui.scan.col.strategy', '策略'),
      minWidth: 200,
      flex: 0.6,
      valueGetter: (params) => getStrategyDisplayLabel(params.row),
      renderCell: (params) => {
        const label = params.value || params.row.name;
        const description = String(params.row.description || '').trim();
        return (
          <div className="scan-cell-strategy">
            <span className="scan-cell-strategy__name">{label}</span>
            {description ? (
              <span
                className="scan-cell-strategy__tip"
                onClick={(e) => e.stopPropagation()}
                onKeyDown={(e) => e.stopPropagation()}
              >
                <HelpTooltip
                  title={description}
                  shine
                  ariaLabel={t('ui.scan.col.desc_aria', '{name} 简介', { name: label })}
                />
              </span>
            ) : null}
          </div>
        );
      },
    },
    {
      field: 'is_enabled',
      headerName: t('ui.scan.col.enabled', '可用'),
      width: 100,
      renderCell: (params) => (
        <Tag
          status={params.value ? 'success' : 'error'}
          variant="solid"
          tooltip={t('ui.scan.enabled_tip', '可在「制定策略」列表页或策略调试页中修改可用状态')}
        >
          {params.value ? t('ui.scan.enabled', '可用') : t('ui.scan.disabled', '不可用')}
        </Tag>
      ),
    },
    {
      field: 'opportunities',
      headerName: t('ui.scan.col.opportunities', '机会数量'),
      width: 140,
      sortable: false,
      filterable: false,
      headerAlign: 'center',
      align: 'center',
      renderCell: (params) => {
        const id = params.row.id;
        const enabled = Boolean(params.row.is_enabled);
        const pending = readinessLoading && scanPrimaryById[id] == null;
        const isThisRunning = running && id === runningStrategyId;
        if (pending || isThisRunning) {
          return <span className="ntq-muted">…</span>;
        }
        const pack = results?.[id];
        if (!enabled || !pack) {
          return <span className="ntq-muted">—</span>;
        }
        const n = readOpportunityCount(pack);
        if (n == null) {
          return <span className="ntq-muted">—</span>;
        }
        const gate = scanGateById[id] || {};
        const versionStale = Boolean(gate.versionStale);
        const settingsStale = Boolean(gate.settingsStale);
        const staleTip = versionStale
          ? scanVersionStaleTip(t)
          : settingsStale
            ? scanSettingsStaleTip(t)
            : '';
        return (
          <div className="scan-opp-cell">
            {staleTip ? (
              <span
                className="scan-opp-cell__warn"
                onClick={(e) => e.stopPropagation()}
                onKeyDown={(e) => e.stopPropagation()}
              >
                <HelpTooltip
                  title={staleTip}
                  variant="warning"
                  shine
                  ariaLabel={staleTip}
                />
              </span>
            ) : null}
            <Button
              variant="ghost"
              className="scan-opp-count"
              onClick={(e) => {
                e.stopPropagation();
                openDetail(id);
              }}
            >
              {n}
            </Button>
          </div>
        );
      },
    },
    {
      field: 'actions',
      headerName: t('ui.scan.col.actions', '操作'),
      // EN「Start scan」+「Tune strategy」并排比中文更宽，260 会 wrap 成错位两行
      minWidth: 300,
      width: 300,
      sortable: false,
      filterable: false,
      renderCell: (params) => {
        const enabled = Boolean(params.row.is_enabled);
        const id = params.row.id;
        const pending = readinessLoading && scanPrimaryById[id] == null;
        const isThisRunning = running && id === runningStrategyId;
        const hasResult = readOpportunityCount(results?.[id]) != null;
        const gate = scanGateById[id] || {};
        const settingsStale = Boolean(gate.settingsStale);
        const versionStale = Boolean(gate.versionStale);
        const isStale = settingsStale || versionStale;
        const isRerun = scanPrimaryById[id] === 'rerun' || hasResult || isStale;
        const blocked = gate.canScan === false;
        const disableRun = pending || !enabled || running || blocked;
        const scannedLabel = formatStrategyVersionLabel(gate.scannedVersion);
        const currentLabel = formatStrategyVersionLabel(gate.currentVersion);
        let runTooltip = t('ui.scan.run.tip', '在当前最新数据中用该策略扫描机会');
        if (blocked) {
          runTooltip = gate.blockReason || t('ui.scan.run.blocked', '严格模式数据未就绪，无法扫描');
        } else if (versionStale) {
          runTooltip = scannedLabel && currentLabel
            ? t('ui.scan.run.version_mismatch', '扫描结果对应 {scanned}，工作台已是 {current}，请重新扫描', {
              scanned: scannedLabel,
              current: currentLabel,
            })
            : t('ui.scan.run.version_stale', '策略已有更新的工作台版本，当前扫描结果可能过时，请重新扫描');
        } else if (settingsStale) {
          runTooltip = t('ui.scan.run.settings_stale', '策略设置或环境已变更，当前结果可能过时，请重新扫描');
        } else if (isRerun) {
          runTooltip = t('ui.scan.run.rerun_tip', '已有扫描结果，点击将重新全量扫描');
        }
        return (
          <div className="scan-cell-actions" data-ntq-help="scan-start">
            {pending ? (
              <Loading variant="inlineRow" message={t('ui.scan.run.checking', '校验中…')} className="scan-cell-actions__loading" />
            ) : (
              <Button
                variant="primary"
                icon="play"
                iconSize="sm"
                disabled={disableRun}
                tooltip={runTooltip}
                onClick={(e) => {
                  e.stopPropagation();
                  if (!enabled || running || blocked) return;
                  setRunError('');
                  setReportVisible(false);
                  setReportStrategyId('');
                  setScanTriggeredAt(formatDateTime(new Date(), { style: 'absolute' }));
                  setProgress({ pct: 0, label: t('ui.scan.progress.prepare', '准备扫描…') });
                  setResults((prev) => {
                    const next = { ...(prev || {}) };
                    delete next[id];
                    return next;
                  });
                  startStrategyScan(params.row.name, {
                    demo: mode === 'demo',
                    force: isRerun,
                    runPostProcess,
                  })
                    .then((res) => {
                      const jobId = String(res?.job_id || '').trim();
                      if (!jobId) throw new Error(t('ui.scan.start_no_job', '启动失败：未返回 job_id'));
                      setRunningStrategyId(id);
                      setRunningJobId(jobId);
                      setReportDemo(Boolean(res?.demo));
                    })
                    .catch((err) => {
                      const msg = err?.message || t('ui.scan.start_failed', '启动扫描失败');
                      if (mode === 'strict' && (gate.blockReason || msg.includes('严格模式'))) {
                        if (msg.includes('严格模式')) setStrictBlockReason(msg);
                        setRunError('');
                        return;
                      }
                      setRunError(msg);
                    });
                }}
              >
                {isRerun ? t('ui.scan.run.rerun', '重新扫描') : t('ui.scan.run.start', '开始扫描')}
              </Button>
            )}
            <Button
              variant="glass"
              icon="chevronRight"
              iconPlacement="end"
              iconSize="sm"
              component={RouterLink}
              to={getStrategyDesignPath(params.row.name, 'enum')}
              state={buildStrategyDesignNavState(params.row)}
              onClick={(e) => e.stopPropagation()}
              className="scan-design-btn"
            >
              {t('ui.scan.run.debug', '调试策略')}
            </Button>
            {isThisRunning ? (
              <span className="ntq-muted scan-cell-actions__pct">
                {Math.round(progress.pct)}%
              </span>
            ) : null}
          </div>
        );
      },
    },
  ]), [mode, openDetail, progress.pct, readinessLoading, results, runPostProcess, running, runningStrategyId, scanGateById, scanPrimaryById, t]);

  useEffect(() => {
    if (!running) return undefined;
    const runningRow = rows.find((r) => r.id === runningStrategyId);
    const strategyName = runningRow?.name || '';
    if (!strategyName) return undefined;

    let cancelled = false;
    const pollSlot = pollRef.current;

    const pollOnce = () => {
      fetchStrategyScanProgress(strategyName, runningJobId)
        .then((p) => {
          if (cancelled) return;
          const pct = Number(p?.progress ?? 0);
          const status = String(p?.status || '');
          const total = p?.total_jobs != null ? Number(p.total_jobs) : null;
          const done = p?.done_jobs != null ? Number(p.done_jobs) : null;
          const label = total != null && done != null
            ? t('ui.scan.progress.scanning_count', '扫描中…（{done}/{total}）', { done, total })
            : status === 'completed'
              ? t('ui.scan.progress.writing', '写入报告…')
              : t('ui.scan.progress.scanning', '扫描中…');
          setProgress({ pct: Number.isFinite(pct) ? pct : 0, label });

          if (status === 'completed') {
            const report = p?.report && typeof p.report === 'object' ? p.report : null;
            if (report && readOpportunityCount(report) != null) {
              setResults((prev) => ({ ...(prev || {}), [runningStrategyId]: report }));
            }
            setReportStrategyId(runningStrategyId);
            setReportStrategyName(getStrategyDisplayLabel(runningRow) || strategyName);
            setReportGeneratedAt(formatDateTime(new Date(), { style: 'absolute' }));
            if (typeof p?.demo === 'boolean') setReportDemo(p.demo);
            setReportVisible(true);
            setRunningStrategyId('');
            setRunningJobId('');
            window.setTimeout(() => {
              refreshScanPrimaryActions({ silent: true });
            }, 0);
            notifyTaskSuccess('scan');
            return;
          }
          if (status === 'failed') {
            setRunError(String(p?.reason || t('ui.scan.failed', '扫描失败')));
            setRunningStrategyId('');
            setRunningJobId('');
            return;
          }

          pollSlot.timeoutId = window.setTimeout(pollOnce, 600);
        })
        .catch((err) => {
          if (cancelled) return;
          setRunError(err?.message || t('ui.scan.poll_failed', '轮询扫描进度失败'));
          setRunningStrategyId('');
          setRunningJobId('');
        });
    };

    pollOnce();
    return () => {
      cancelled = true;
      if (pollSlot.timeoutId) window.clearTimeout(pollSlot.timeoutId);
    };
  }, [mode, rows, running, runningJobId, runningStrategyId, refreshScanPrimaryActions, t]);

  const statusTag = running
    ? { label: t('ui.scan.status.scanning', '扫描中…'), status: 'warning', variant: 'solid' }
    : loading
      ? { label: t('ui.scan.status.loading', '加载中…'), status: 'neutral', variant: 'outline' }
      : readinessLoading
        ? { label: t('ui.scan.status.checking', '校验就绪…'), status: 'neutral', variant: 'outline' }
        : { label: t('ui.scan.status.ready', '就绪'), status: 'success', variant: 'solid' };

  const assumedPin = String(dataEnd?.assumed_latest_completed_trading_date || '').trim();
  const demoDesc = contextLoading
    ? t('ui.scan.demo.cutoff_checking', '正在确认演示扫描日…')
    : assumedPin
      ? t('ui.scan.demo.cutoff_label', '演示扫描日： {date}', { date: demoCutoffLabel })
      : t('ui.scan.demo.last_data_day', '最后有行情的交易日： {date}', { date: demoCutoffLabel });

  const demoModeHint = contextLoading
    ? ''
    : assumedPin
      ? t(
        'ui.scan.demo.mode_hint',
        '不超过设置里的假定截止日。行情没到那一天时，用最后完整的数据日（{date}）。',
        { date: demoCutoffLabel },
      )
      : t(
        'ui.scan.demo.mode_hint_open',
        '没有假定截止日，演示扫描用最后有行情的交易日（{date}）。',
        { date: demoCutoffLabel },
      );

  const reportCount = readOpportunityCount(reportPayload);

  return (
    <PageLayout
      className="scan-page"
      breadcrumbsItems={[{
        label: t('ui.scan.page.breadcrumb_strategy', '制定策略'),
        to: '/strategy-design',
      }]}
      breadcrumbsCurrent={t('ui.scan.page.breadcrumb_current', '策略选股')}
      bannerTitle={t('ui.scan.page.banner_title', '策略选股')}
      bannerDescription={t('ui.scan.page.banner_description', '用您的策略在市场中扫描投资机会。')}
      bannerRightSlot={(
        <Tag status={statusTag.status} variant={statusTag.variant}>
          {statusTag.label}
        </Tag>
      )}
      localePrefix={LOCALE_PREFIX}
      loading={!pageReady}
      loadingMessage={t('ui.scan.page.loading', '正在加载策略选股…')}
    >
      <Section className="scan-page__stack" gap="md">
        <ScanSettingsSection
          t={t}
          mode={mode}
          running={running}
          demoDesc={demoDesc}
          runPostProcess={runPostProcess}
          enabledPostProcessors={enabledPostProcessors}
          onModeChange={(e) => {
            modeTouched.current = true;
            setMode(e.target.value);
            setRunError('');
            setStrictBlockReason('');
            setScanPrimaryById({});
            setScanGateById({});
            setReadinessLoading(true);
          }}
          onRunPostProcessChange={(e) => {
            const next = e.target.checked;
            const prev = runPostProcess;
            setRunPostProcess(next);
            setPostProcessRunEnabled({ enablePostProcess: next })
              .then((res) => {
                setRunPostProcess(res?.enablePostProcess !== false);
              })
              .catch(() => {
                setRunPostProcess(prev);
                setRunError(t('ui.scan.post_pref_failed', '无法保存「执行扫描后处理」偏好'));
              });
          }}
        />

        <ScanStrategyListSection
          t={t}
          nameQuery={nameQuery}
          onNameQueryChange={(e) => setNameQuery(e.target.value)}
          running={running}
          loading={loading}
          onRefresh={load}
          catalogGroups={catalogGroups}
          rows={rows}
          categoryQuery={categoryQuery}
          setCategoryQuery={setCategoryQuery}
          toggleCategoryQuery={toggleCategoryQuery}
          selectedChipRef={selectedChipRef}
          loadError={loadError}
          readinessError={readinessError}
          onClearReadinessError={() => setReadinessError('')}
          readinessLoading={readinessLoading}
          mode={mode}
          demoModeHint={demoModeHint}
          contextLoading={contextLoading}
          strictBlockReason={strictBlockReason}
          runError={runError}
          progress={progress}
          catalogHasSelectedCategory={catalogHasSelectedCategory}
          groupedRows={groupedRows}
          columns={columns}
        />

        {reportVisible ? (
          <ScanReportSection
            scanTriggeredAt={scanTriggeredAt}
            reportGeneratedAt={reportGeneratedAt}
            reportStrategyName={reportStrategyName}
            reportStrategyId={reportStrategyId}
            reportCount={reportCount}
            onOpenDetail={openDetail}
            reportPayload={reportPayload}
            reportDemo={reportDemo}
            enabledPostProcessors={enabledPostProcessors}
          />
        ) : null}
      </Section>

      <ScanDetailDialog
        open={detailOpen}
        onClose={closeDetail}
        detailPresenterUi={detailPresenterUi}
        detailPayload={detailPayload}
        detailStrategyName={detailStrategyName}
        detailPresenterHistory={detailPresenterHistory}
      />
    </PageLayout>
  );
}

export default Scan;
