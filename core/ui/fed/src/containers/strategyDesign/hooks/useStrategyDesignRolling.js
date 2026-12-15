import { useCallback, useEffect, useRef, useState } from 'react';
import {
  fetchRollingReport,
  fetchRollingRunStatus,
  fetchRollingStatus,
  startRollingRun,
} from '../../../api/strategyApi';
import { showToast } from 'ui';
import { notifyTaskSuccess } from '../../../service/feedbackPromptBus';
import logClientError from '../../../service/logClientError';

const EMPTY_STATUS = {
  enabled: false,
  reason: '',
  tooltip: '',
  has_report: false,
  parent_version_id: '',
  window_count: 0,
};

/**
 * 「投资模拟」步骤的滚动对照：按钮状态、进度和报告。
 */
export function useStrategyDesignRolling({
  strategyName,
  isLoadingSettings,
  executionBusy = false,
  attributeBusy = false,
  stepStatus = null,
  versionId = '',
  settingsApplied = true,
  setReportViewTab,
  t = (key, fallback, vars) => {
    let text = String(fallback || '');
    if (vars && typeof vars === 'object') {
      Object.keys(vars).forEach((name) => {
        text = text.split(`{${name}}`).join(String(vars[name]));
      });
    }
    return text;
  },
}) {
  const SETTINGS_CHANGED = t(
    'ui.strategy.wb.rolling_settings_changed',
    '设置已变更。恢复设置或版本后，才能开始滚动对照。',
  );
  const [status, setStatus] = useState(EMPTY_STATUS);
  const [rollingError, setRollingError] = useState('');
  const [activeJobId, setActiveJobId] = useState('');
  const [rollingStarting, setRollingStarting] = useState(false);
  const [progressDetail, setProgressDetail] = useState({
    label: '',
    stageLabel: '',
    counterText: '',
  });
  const [progressPct, setProgressPct] = useState(0);
  const [report, setReport] = useState(null);
  const [reportLoading, setReportLoading] = useState(false);
  const pctHighWaterRef = useRef(0);
  const startLockRef = useRef(false);

  const rollingBusy = Boolean(activeJobId) || rollingStarting;
  const stepsKey = [
    stepStatus?.enum,
    stepStatus?.price,
    stepStatus?.portfolio,
  ].join('|');

  const loadReport = useCallback(async () => {
    if (!strategyName) {
      setReport(null);
      return;
    }
    setReportLoading(true);
    try {
      const payload = await fetchRollingReport(strategyName);
      setReport(payload && typeof payload === 'object' ? payload : null);
    } catch (err) {
      logClientError('design.rollingReport', err);
      setReport(null);
    } finally {
      setReportLoading(false);
    }
  }, [strategyName]);

  const refreshStatus = useCallback(async () => {
    if (!settingsApplied) {
      setStatus({ ...EMPTY_STATUS, tooltip: SETTINGS_CHANGED });
      setReport(null);
      return;
    }
    if (!strategyName || isLoadingSettings) {
      setStatus(EMPTY_STATUS);
      setReport(null);
      return;
    }
    try {
      const next = await fetchRollingStatus(strategyName);
      setStatus(next);
      if (next.has_report) {
        await loadReport();
      } else {
        setReport(null);
      }
    } catch (err) {
      logClientError('design.rollingStatus', err);
      setStatus(EMPTY_STATUS);
      setReport(null);
    }
  }, [SETTINGS_CHANGED, isLoadingSettings, loadReport, settingsApplied, strategyName]);

  useEffect(() => {
    setReport(null);
    setStatus(EMPTY_STATUS);
    if (typeof setReportViewTab === 'function') {
      setReportViewTab('backtest');
    }
  }, [setReportViewTab, settingsApplied, versionId]);

  useEffect(() => {
    refreshStatus();
  }, [refreshStatus, stepsKey, versionId, settingsApplied]);

  const handleRollingRun = useCallback(async () => {
    if (startLockRef.current) return;
    if (!strategyName || rollingBusy || executionBusy || attributeBusy) return;
    if (!settingsApplied || !status.enabled) return;
    startLockRef.current = true;
    setRollingStarting(true);
    setRollingError('');
    pctHighWaterRef.current = 0;
    setProgressPct(0);
    setProgressDetail({ label: '', stageLabel: '', counterText: '' });
    try {
      const started = await startRollingRun(strategyName, {
        force_refresh: Boolean(status.has_report || report),
      });
      if (started?.queued) {
        showToast({
          status: 'info',
          duration: 5000,
          content: started.reason || t('ui.strategy.wb.queued', '已加入管道队列，当前任务结束后将自动执行'),
        });
        setActiveJobId('');
        return;
      }
      const jobId = started?.job_id || started?.run_id;
      if (!jobId) throw new Error(t('ui.strategy.wb.rolling_missing_job', '启动滚动对照失败：缺少 job_id'));
      setActiveJobId(jobId);
      if (typeof setReportViewTab === 'function') {
        setReportViewTab('rolling');
      }
    } catch (err) {
      setRollingError(err?.message || t('ui.strategy.wb.rolling_start_failed', '启动滚动对照失败'));
      setActiveJobId('');
    } finally {
      startLockRef.current = false;
      setRollingStarting(false);
    }
  }, [
    attributeBusy,
    executionBusy,
    report,
    rollingBusy,
    setReportViewTab,
    settingsApplied,
    status.enabled,
    status.has_report,
    strategyName,
    t,
  ]);

  useEffect(() => {
    if (!strategyName || !activeJobId) return undefined;
    let stopped = false;

    const applyStatus = (mapped) => {
      setProgressDetail({
        label: String(mapped?.progress_label || '').trim(),
        stageLabel: String(mapped?.progress_stage_label || '').trim(),
        counterText: String(mapped?.progress_counter_text || '').trim(),
      });
      let nextPct = Number(mapped?.progress_pct || 0);
      if (mapped?.state === 'done') {
        nextPct = 100;
        pctHighWaterRef.current = 0;
      } else {
        nextPct = Math.min(100, Math.max(0, nextPct));
        nextPct = Math.max(pctHighWaterRef.current, nextPct);
        pctHighWaterRef.current = nextPct;
      }
      setProgressPct(nextPct);

      if (mapped?.state === 'done') {
        setActiveJobId('');
        notifyTaskSuccess('strategy_rolling');
        refreshStatus();
      } else if (mapped?.state === 'failed' || mapped?.state === 'cancelled') {
        setActiveJobId('');
        setRollingError(mapped?.fail_reason || t('ui.strategy.wb.rolling_failed', '滚动对照失败，请检查后端日志。'));
      }
    };

    let failCount = 0;
    const MAX_POLL_FAILS = 5;

    const poll = async () => {
      try {
        const mapped = await fetchRollingRunStatus(strategyName, activeJobId);
        if (stopped) return;
        failCount = 0;
        setRollingError((prev) => (
          prev === t('ui.strategy.wb.poll_soft', '进度读取暂缓，任务仍在后台执行…') ? '' : prev
        ));
        applyStatus(mapped);
      } catch (err) {
        if (stopped) return;
        failCount += 1;
        if (failCount < MAX_POLL_FAILS) {
          setRollingError(t('ui.strategy.wb.poll_soft', '进度读取暂缓，任务仍在后台执行…'));
          return;
        }
        setRollingError(err?.message || t('ui.strategy.wb.rolling_poll_failed', '读取滚动进度失败'));
        setActiveJobId('');
      }
    };

    let timer = null;
    const scheduleNext = () => {
      timer = window.setTimeout(runPoll, 800);
    };
    const runPoll = async () => {
      await poll();
      if (!stopped && failCount < MAX_POLL_FAILS) {
        scheduleNext();
      }
    };
    runPoll();
    return () => {
      stopped = true;
      if (timer != null) window.clearTimeout(timer);
    };
  }, [activeJobId, refreshStatus, strategyName, t]);

  return {
    rollingEnabled: Boolean(settingsApplied && status.enabled),
    rollingTooltip: String(status.tooltip || ''),
    rollingHasReport: Boolean(settingsApplied && (status.has_report || report)),
    rollingBusy,
    rollingError,
    rollingProgressDetail: progressDetail,
    rollingProgressPct: progressPct,
    rollingReport: settingsApplied ? report : null,
    rollingReportLoading: reportLoading,
    handleRollingRun,
  };
}
