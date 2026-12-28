import { useCallback, useEffect, useRef, useState } from 'react';
import {
  fetchStrategyRunStatus,
  startStrategyRun,
} from '../../../api/strategyApi';
import { fetchPipelineStatus } from '../../../api/runtimeApi';
import {
  mergeStepStatusFromRunProgress,
  resetDownstreamStepStatus,
  stepStatusFromRunPlanSteps,
} from 'containers/strategyExecution';
import { clearStockKlineMemoryCache } from 'containers/strategyReport';
import {
  clearDesignActiveRun,
  loadDesignActiveRun,
  persistDesignActiveRun,
} from '../lib/strategyDesignActiveRunPersistence';
import { isSettingsConflictError } from '../lib/settingsOccupancy';
import { strategyStepFromJobLabel } from '../../../service/jobPipelineLinks';
import { notifyTaskSuccess } from '../../../service/feedbackPromptBus';
import { showToast } from 'ui';
import logClientError from '../../../service/logClientError';
import { normalizeWorkbenchVersionId } from '../../../service/workbenchVersionId';

const RUN_STEPS = new Set(['enum', 'price', 'portfolio']);

function deepClone(value) {
  return JSON.parse(JSON.stringify(value));
}

/**
 * 制定策略：单步执行 + 轮询 + 刷新后恢复 run（逻辑对齐策略实验室执行面板）。
 */
export function useStrategyDesignExecution({
  strategyName,
  activeStep,
  getDraftSettingsForSubmit,
  getSettingsRev,
  setAppliedSettings,
  isLoadingSettings,
  onRunStarted,
  onSettingsPersisted,
  onSettingsConflict,
  setSession,
  getExecutionState,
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
  const [runError, setRunError] = useState('');
  const [progressDetail, setProgressDetail] = useState({
    label: '',
    stageLabel: '',
    counterText: '',
  });

  const progressPollStepRef = useRef('');
  const progressRunKeyRef = useRef('');
  const progressPctHighWaterRef = useRef(0);

  const activeRunId = String(getExecutionState()?.activeRunId || '').trim();
  const executionBusy = Boolean(activeRunId || getExecutionState()?.runningStep);

  const patchExecutionSession = useCallback((executionPatch, extraPatch = {}) => {
    setSession((prev) => ({
      ...prev,
      ...extraPatch,
      stepProgress: extraPatch.stepProgress
        ? { ...(prev.stepProgress || {}), ...extraPatch.stepProgress }
        : prev.stepProgress,
      executionState: {
        ...prev.executionState,
        ...executionPatch,
      },
      lastUpdatedAt: Date.now(),
    }));
  }, [setSession]);

  const startRun = useCallback(async (target, { isForce = false, forceSettingsWrite = false } = {}) => {
    if (!strategyName || !RUN_STEPS.has(target)) return;
    clearStockKlineMemoryCache();

    const prevStatus = getExecutionState()?.stepStatus
      || { enum: 'idle', price: 'idle', portfolio: 'idle', decision: 'idle' };

    // 本页已有任务在跑：不打断轮询，直接请求后端入队。
    if (executionBusy) {
      try {
        setRunError('');
        const resolvedSettings = getDraftSettingsForSubmit?.();
        if (!resolvedSettings) throw new Error(t('ui.strategy.wb.params_unavailable', '当前参数不可用，无法执行'));
        const started = await startStrategyRun(strategyName, target, resolvedSettings, {
          force_refresh: isForce,
          settings_rev: getSettingsRev?.() ?? null,
          force_settings_write: Boolean(forceSettingsWrite),
        });
        onSettingsPersisted?.(started);
        if (started?.queued) {
          showToast({
            status: 'info',
            duration: 5000,
            content: started.reason || t('ui.strategy.wb.queued', '已加入管道队列，当前任务结束后将自动执行'),
          });
          return;
        }
        if (started?.run_id) {
          showToast({
            status: 'info',
            duration: 4000,
            content: t('ui.strategy.wb.already_running', '已有任务在运行；新请求已提交，请稍后在管道条查看。'),
          });
        }
      } catch (err) {
        if (isSettingsConflictError(err)) {
          onSettingsConflict?.(err, { target, isForce });
          return;
        }
        setRunError(err?.message || t('ui.strategy.wb.queue_failed', '加入队列失败'));
      }
      return;
    }

    try {
      setRunError('');
      progressPollStepRef.current = target;
      progressRunKeyRef.current = '';
      progressPctHighWaterRef.current = 0;
      setProgressDetail({ label: '', stageLabel: '', counterText: '' });

      onRunStarted?.();

      const optimisticStatus = resetDownstreamStepStatus(prevStatus, target);

      patchExecutionSession({
        runningStep: target,
        activeRunId: '',
        runId: '',
        stepStatus: optimisticStatus,
      }, {
        stepProgress: { [target]: 0 },
      });

      const resolvedSettings = getDraftSettingsForSubmit?.();
      if (!resolvedSettings) throw new Error(t('ui.strategy.wb.params_unavailable', '当前参数不可用，无法执行'));

      const started = await startStrategyRun(strategyName, target, resolvedSettings, {
        force_refresh: isForce,
        settings_rev: getSettingsRev?.() ?? null,
        force_settings_write: Boolean(forceSettingsWrite),
      });
      onSettingsPersisted?.(started);
      if (started?.queued) {
        patchExecutionSession({
          runningStep: '',
          activeRunId: '',
          runId: '',
          stepStatus: prevStatus,
        });
        progressPollStepRef.current = '';
        showToast({
          status: 'info',
          duration: 5000,
          content: started.reason || t('ui.strategy.wb.queued', '已加入管道队列，当前任务结束后将自动执行'),
        });
        return;
      }
      const runId = started?.run_id;
      if (!runId) throw new Error(t('ui.strategy.wb.missing_run_id', '启动执行失败：缺少 run_id'));

      persistDesignActiveRun(strategyName, { activeRunId: runId, progressPollStep: target });

      const planSteps = Array.isArray(started?.steps) ? started.steps : [];
      const nextRunning = started?.resolved_chain?.[0] || target;
      const nextStepStatus = resetDownstreamStepStatus(
        stepStatusFromRunPlanSteps(planSteps, optimisticStatus),
        nextRunning,
      );

      patchExecutionSession({
        activeRunId: runId,
        runId,
        runningStep: nextRunning,
        stepStatus: nextStepStatus,
      });
    } catch (err) {
      patchExecutionSession({
        runningStep: '',
        activeRunId: '',
        runId: '',
        stepStatus: prevStatus,
      });
      progressPollStepRef.current = '';
      if (isSettingsConflictError(err)) {
        onSettingsConflict?.(err, { target, isForce });
        return;
      }
      setRunError(err?.message || t('ui.strategy.wb.start_failed', '启动执行失败'));
    }
  }, [
    executionBusy,
    getDraftSettingsForSubmit,
    getSettingsRev,
    onRunStarted,
    onSettingsConflict,
    onSettingsPersisted,
    patchExecutionSession,
    getExecutionState,
    strategyName,
    t,
  ]);

  const handleRunCurrentStep = useCallback(() => {
    const st = getExecutionState()?.stepStatus?.[activeStep];
    const isForce = st === 'done';
    return startRun(activeStep, { isForce });
  }, [activeStep, getExecutionState, startRun]);

  const forceEnumerate = useCallback(() => startRun('enum', { isForce: true }), [startRun]);

  useEffect(() => {
    if (!strategyName || activeRunId || isLoadingSettings) return undefined;

    let cancelled = false;
    (async () => {
      try {
        let activeRunIdToRestore = '';
        let progressPollStep = '';

        const saved = loadDesignActiveRun(strategyName);
        if (saved?.activeRunId) {
          activeRunIdToRestore = saved.activeRunId;
          progressPollStep = saved.progressPollStep || '';
        } else {
          // 跨 tab：sessionStorage 没有时，从 JobPipeline 发现本策略的 strategy_run
          const pipe = await fetchPipelineStatus();
          const job = pipe?.job;
          if (
            job
            && String(job.kind || '') === 'strategy_run'
            && String(job.resource_key || '') === String(strategyName)
            && String(job.job_id || '').trim()
          ) {
            activeRunIdToRestore = String(job.job_id).trim();
            progressPollStep = strategyStepFromJobLabel(job.label) || 'enum';
            persistDesignActiveRun(strategyName, {
              activeRunId: activeRunIdToRestore,
              progressPollStep,
            });
          }
        }

        if (!activeRunIdToRestore || cancelled) return;

        const status = await fetchStrategyRunStatus(strategyName, activeRunIdToRestore);
        if (cancelled) return;
        if (status?.state === 'running') {
          const pollStep = progressPollStep || status?.running_step || 'enum';
          progressPollStepRef.current = pollStep;
          setSession((prev) => {
            const stepStatus = mergeStepStatusFromRunProgress(
              prev.executionState?.stepStatus || { enum: 'idle', price: 'idle', portfolio: 'idle', decision: 'idle' },
              status?.step_status_merge,
            );
            return {
              ...prev,
              stepProgress: {
                ...(prev.stepProgress || {}),
                ...(status?.step_progress && typeof status.step_progress === 'object'
                  ? status.step_progress
                  : {}),
              },
              executionState: {
                ...prev.executionState,
                activeRunId: activeRunIdToRestore,
                runId: activeRunIdToRestore,
                runningStep: status?.running_step || pollStep,
                stepStatus,
              },
              lastUpdatedAt: Date.now(),
            };
          });
          setProgressDetail({
            label: String(status?.progress_label || '').trim(),
            stageLabel: String(status?.progress_stage_label || '').trim(),
            counterText: String(status?.progress_counter_text || '').trim(),
          });
          const nextPct = Number(status?.progress_pct || 0);
          if (Number.isFinite(nextPct) && nextPct > 0) {
            progressPctHighWaterRef.current = nextPct;
          }
          return;
        }
        clearDesignActiveRun(strategyName);
      } catch (error) {
        logClientError('design.restoreActiveRun', error);
        if (!cancelled) {
          clearDesignActiveRun(strategyName);
          setRunError(t('ui.strategy.wb.resume_failed', '无法恢复上次执行状态，请重新运行当前步骤。'));
        }
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [activeRunId, isLoadingSettings, setSession, strategyName, t]);

  useEffect(() => {
    if (!strategyName || !activeRunId) return undefined;

    let stopped = false;
    let failCount = 0;
    const MAX_POLL_FAILS = 5;

    const applyStatus = (status) => {
      const patch = status?.step_status_merge && typeof status.step_status_merge === 'object'
        ? status.step_status_merge
        : {};
      const nextRunningStep = status?.running_step || '';

      setProgressDetail({
        label: String(status?.progress_label || '').trim(),
        stageLabel: String(status?.progress_stage_label || '').trim(),
        counterText: String(status?.progress_counter_text || '').trim(),
      });

      const runKey = `${status?.run_id || activeRunId}:${nextRunningStep}`;
      if (runKey !== progressRunKeyRef.current) {
        progressRunKeyRef.current = runKey;
        progressPctHighWaterRef.current = 0;
      }

      let nextPct = Number(status?.progress_pct || 0);
      if (status?.state === 'done') {
        nextPct = 100;
        progressPctHighWaterRef.current = 0;
      } else if (nextRunningStep) {
        nextPct = Math.min(100, Math.max(0, nextPct));
        nextPct = Math.max(progressPctHighWaterRef.current, nextPct);
        progressPctHighWaterRef.current = nextPct;
      } else {
        nextPct = 0;
        progressPctHighWaterRef.current = 0;
      }

      const progressPatch = status?.step_progress && typeof status.step_progress === 'object'
        ? status.step_progress
        : {};

      setSession((prev) => {
        const nextStepStatus = mergeStepStatusFromRunProgress(
          prev.executionState?.stepStatus || { enum: 'idle', price: 'idle', portfolio: 'idle', decision: 'idle' },
          patch,
        );
        const mergedProgress = { ...(prev.stepProgress || {}), ...progressPatch };
        if (nextRunningStep && RUN_STEPS.has(nextRunningStep)) {
          mergedProgress[nextRunningStep] = nextPct;
        }

        const executionPatch = {
          stepStatus: nextStepStatus,
          runningStep: nextRunningStep,
          runId: status?.run_id || activeRunId,
        };

        if (status?.state === 'done' && status?.version_id) {
          executionPatch.lastCompletedWorkbenchVersionId = normalizeWorkbenchVersionId(
            status.version_id,
          ) || String(status.version_id);
        }

        if (status?.state === 'done' || status?.state === 'cancelled' || status?.state === 'failed') {
          clearDesignActiveRun(strategyName);
          executionPatch.activeRunId = '';
          executionPatch.runningStep = '';
          if (status?.state === 'failed') {
            setRunError(status?.fail_reason || t('ui.strategy.wb.run_failed', '执行失败，请检查后端日志。'));
          }
        }

        return {
          ...prev,
          stepProgress: mergedProgress,
          executionState: {
            ...prev.executionState,
            ...executionPatch,
          },
          lastUpdatedAt: Date.now(),
        };
      });

      if (status?.state === 'done') {
        const finishedStep = (progressPollStepRef.current || '').trim();
        if (RUN_STEPS.has(finishedStep)) {
          const draft = getDraftSettingsForSubmit?.();
          if (draft && typeof draft === 'object') {
            const cloned = deepClone(draft);
            setAppliedSettings(cloned);
            setSession((prev) => ({
              ...prev,
              appliedSettings: cloned,
              lastUpdatedAt: Date.now(),
            }));
          }
          notifyTaskSuccess('strategy_run');
        }
      }
    };

    const poll = async () => {
      try {
        const status = await fetchStrategyRunStatus(strategyName, activeRunId);
        if (stopped) return;
        failCount = 0;
        // 成功读到进度后清掉「暂缓」提示；终态错误由 applyStatus 写入
        const softMsg = t('ui.strategy.wb.poll_soft', '进度读取暂缓，任务仍在后台执行…');
        setRunError((prev) => (prev === softMsg ? '' : prev));
        applyStatus(status);
      } catch (err) {
        if (stopped) return;
        failCount += 1;
        if (failCount < MAX_POLL_FAILS) {
          // 单次超时/瞬断不放弃：后台 daemon 仍在跑
          setRunError(t('ui.strategy.wb.poll_soft', '进度读取暂缓，任务仍在后台执行…'));
          return;
        }
        setRunError(err?.message || t('ui.strategy.wb.poll_failed', '读取执行状态失败'));
        patchExecutionSession({
          activeRunId: '',
          runningStep: '',
        });
        progressPollStepRef.current = '';
        clearDesignActiveRun(strategyName);
      }
    };

    // 串行轮询，避免 interval 在 BFF 忙时叠请求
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
  }, [
    activeRunId,
    getDraftSettingsForSubmit,
    patchExecutionSession,
    setAppliedSettings,
    setSession,
    strategyName,
    t,
  ]);

  useEffect(() => {
    if (!strategyName) {
      setRunError('');
      progressPollStepRef.current = '';
    }
  }, [strategyName]);

  const retryRunAfterOverwrite = useCallback((pending) => {
    const target = pending?.target || activeStep;
    return startRun(target, {
      isForce: Boolean(pending?.isForce),
      forceSettingsWrite: true,
    });
  }, [activeStep, startRun]);

  return {
    runError,
    progressDetail,
    handleRunCurrentStep,
    retryRunAfterOverwrite,
    forceEnumerate,
    executionBusy,
  };
}
