import React, { useCallback, useMemo } from 'react';
import { Message, ProgressBar } from 'ui';
import { RainbowButton } from 'ntq-ui';
import { useLocation, useNavigate } from 'react-router-dom';
import { getStrategyDesignPath } from '../../../api/strategyApi';
import {
  STRATEGY_DESIGN_RUN_STEP_KEYS,
  STRATEGY_DESIGN_STEPS,
  strategyStepExecutionTitle,
  strategyStepLabel,
} from '../constants/strategyDesignSteps';
import { EXECUTION_PANEL_TITLE } from 'containers/strategyExecution';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import { useStrategyDesignWorkbenchContext } from '../strategyDesignWorkbenchContext';
import './style.scss';

const LOCALE_PREFIX = 'ui.strategy.';

function resolveExecutionStatusCopy({
  activeStep,
  stepStatus,
  executionBusy,
  attributeBusy,
  rollingBusy,
  runningStep,
  stepProgress,
  progressDetail,
  attributeProgressDetail,
  attributeProgressPct,
  rollingProgressDetail,
  rollingProgressPct,
  t,
}) {
  const stepLabel = strategyStepLabel(activeStep, t);
  const pctText = (pct) => (pct > 0
    ? t('ui.strategy.design.exec.progress_pct', '进度 {pct}%', { pct })
    : t('ui.strategy.design.exec.preparing', '准备中…'));

  if (rollingBusy) {
    const detailText = [
      rollingProgressDetail?.label,
      rollingProgressDetail?.stageLabel,
      rollingProgressDetail?.counterText,
    ].filter(Boolean).join(' · ');
    const pct = Math.min(100, Math.max(0, Math.round(Number(rollingProgressPct ?? 0))));
    return {
      primary: t('ui.strategy.design.exec.rolling', '正在滚动对照'),
      secondary: detailText || pctText(pct),
      showProgress: true,
      progress: pct,
    };
  }

  if (attributeBusy) {
    const detailText = [
      attributeProgressDetail?.label,
      attributeProgressDetail?.stageLabel,
      attributeProgressDetail?.counterText,
    ].filter(Boolean).join(' · ');
    const pct = Math.min(100, Math.max(0, Math.round(Number(attributeProgressPct ?? 0))));
    return {
      primary: t('ui.strategy.design.exec.attr_running', '正在归因「{step}」', { step: stepLabel }),
      secondary: detailText || pctText(pct),
      showProgress: true,
      progress: pct,
    };
  }

  const status = stepStatus?.[activeStep] || 'idle';
  const pct = Math.min(100, Math.max(0, Math.round(Number(stepProgress?.[activeStep] ?? 0))));
  const isRunning = executionBusy
    && (status === 'running' || runningStep === activeStep || Boolean(runningStep));

  if (isRunning) {
    const detailText = [
      progressDetail?.label,
      progressDetail?.stageLabel,
      progressDetail?.counterText,
    ].filter(Boolean).join(' · ');
    const secondary = detailText || pctText(pct);
    return {
      primary: t('ui.strategy.design.exec.running', '正在执行「{step}」', { step: stepLabel }),
      secondary,
      showProgress: true,
      progress: pct,
    };
  }

  if (status === 'done') {
    return {
      primary: t('ui.strategy.design.exec.done', '「{step}」已完成', { step: stepLabel }),
      secondary: t('ui.strategy.design.exec.done_hint', '可查看下方报告，或进入下一步'),
      showProgress: false,
      progress: 0,
    };
  }

  return {
    primary: t('ui.strategy.design.exec.idle', '当前步骤：{step}', { step: stepLabel }),
    secondary: t('ui.strategy.design.exec.idle_hint', '点击左侧「开始模拟」运行本步回测'),
    showProgress: false,
    progress: 0,
  };
}

function StrategyDesignExecutionPanel() {
  const navigate = useNavigate();
  const location = useLocation();
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const wb = useStrategyDesignWorkbenchContext();

  const prevStep = useMemo(() => {
    const idx = STRATEGY_DESIGN_STEPS.findIndex((step) => step.key === wb.activeStep);
    if (idx <= 0) return null;
    return STRATEGY_DESIGN_STEPS[idx - 1];
  }, [wb.activeStep]);

  const nextStep = useMemo(() => {
    const idx = STRATEGY_DESIGN_STEPS.findIndex((step) => step.key === wb.activeStep);
    if (idx < 0 || idx >= STRATEGY_DESIGN_STEPS.length - 1) return null;
    return STRATEGY_DESIGN_STEPS[idx + 1];
  }, [wb.activeStep]);

  const currentStepDone = wb.stepStatus?.[wb.activeStep] === 'done';
  const attributeDone = Boolean(wb.attributeLastGroupId || wb.attributeReport);
  const rollingDone = Boolean(wb.rollingHasReport);
  const panelBusy = Boolean(wb.panelBusy);

  const statusCopy = useMemo(
    () => resolveExecutionStatusCopy({
      activeStep: wb.activeStep,
      stepStatus: wb.stepStatus,
      executionBusy: wb.executionBusy,
      attributeBusy: wb.attributeBusy,
      rollingBusy: wb.rollingBusy,
      runningStep: wb.runningStep,
      stepProgress: wb.stepProgress,
      progressDetail: wb.progressDetail,
      attributeProgressDetail: wb.attributeProgressDetail,
      attributeProgressPct: wb.attributeProgressPct,
      rollingProgressDetail: wb.rollingProgressDetail,
      rollingProgressPct: wb.rollingProgressPct,
      t,
    }),
    [
      t,
      wb.activeStep,
      wb.attributeBusy,
      wb.attributeProgressDetail,
      wb.attributeProgressPct,
      wb.executionBusy,
      wb.progressDetail,
      wb.rollingBusy,
      wb.rollingProgressDetail,
      wb.rollingProgressPct,
      wb.runningStep,
      wb.stepProgress,
      wb.stepStatus,
    ],
  );

  const handleGoPrevStep = useCallback(() => {
    if (!prevStep || !wb.strategyName || panelBusy) return;
    navigate(getStrategyDesignPath(wb.strategyName, prevStep.key), { state: location.state });
  }, [location.state, navigate, panelBusy, prevStep, wb.strategyName]);

  const handleGoNextStep = useCallback(() => {
    if (!nextStep || !wb.strategyName || !currentStepDone || panelBusy) return;
    navigate(getStrategyDesignPath(wb.strategyName, nextStep.key), { state: location.state });
  }, [currentStepDone, location.state, navigate, nextStep, panelBusy, wb.strategyName]);

  const panelTitle = useMemo(() => {
    const stepTitle = strategyStepExecutionTitle(wb.activeStep, t);
    const base = t('ui.strategy.design.exec.panel_title', EXECUTION_PANEL_TITLE);
    return stepTitle ? `${base} - ${stepTitle}` : base;
  }, [t, wb.activeStep]);

  const attrIdleTip = t(
    'ui.strategy.design.exec.attr_idle_tip',
    '请先完成本层回测。需要在策略目录配置 attribution.py 才能开始归因。',
  );
  const rollingIdleTip = t(
    'ui.strategy.design.exec.rolling_idle_tip',
    '请先完成机会盘点、价格回测与投资模拟。需要在策略目录配置 rolling.py 才能开始滚动对照。',
  );

  const showAttributeButton = STRATEGY_DESIGN_RUN_STEP_KEYS.has(wb.activeStep);
  const attributeHowTo = !wb.attributeEnabled
    ? (wb.attributeTooltip || attrIdleTip)
    : '';
  const attributeControl = showAttributeButton ? (
    <RainbowButton
      shape="pill"
      icon={attributeDone ? 'refresh' : 'play'}
      shimmer
      tooltip={attributeHowTo}
      disabled={wb.disableMetaActions || panelBusy || !wb.attributeEnabled}
      onClick={wb.handleAttributeRun}
      aria-label={attributeDone
        ? t('ui.strategy.design.exec.attr_rerun', '重新归因')
        : t('ui.strategy.design.exec.attr_start', '开始归因')}
      data-ntq-help="start-attribution"
    >
      {attributeDone
        ? t('ui.strategy.design.exec.attr_rerun', '重新归因')
        : t('ui.strategy.design.exec.attr_start', '开始归因')}
    </RainbowButton>
  ) : null;

  const showRollingButton = wb.activeStep === 'portfolio';
  const rollingHowTo = !wb.rollingEnabled
    ? (wb.rollingTooltip || rollingIdleTip)
    : '';
  const rollingControl = showRollingButton ? (
    <RainbowButton
      shape="pill"
      icon={rollingDone ? 'refresh' : 'play'}
      shimmer
      tooltip={rollingHowTo}
      disabled={wb.disableMetaActions || panelBusy || !wb.rollingEnabled}
      onClick={wb.handleRollingRun}
      aria-label={rollingDone
        ? t('ui.strategy.design.exec.rolling_rerun', '重新滚动对照')
        : t('ui.strategy.design.exec.rolling_start', '开始滚动对照')}
      data-ntq-help="start-rolling"
    >
      {rollingDone
        ? t('ui.strategy.design.exec.rolling_rerun', '重新滚动对照')
        : t('ui.strategy.design.exec.rolling_start', '开始滚动对照')}
    </RainbowButton>
  ) : null;

  const progressValue = statusCopy.showProgress
    ? (statusCopy.progress > 0 ? statusCopy.progress : null)
    : null;

  return (
    <section className="ntq-design-exec-panel" data-ntq-help="design-execution">
      <div className="ntq-design-exec-panel__title-row">
        <h3 className="ntq-design-exec-panel__title">{panelTitle}</h3>
      </div>

      {wb.runError ? (
        <Message status="error" className="ntq-design-exec-panel__error">{wb.runError}</Message>
      ) : null}
      {wb.attrError ? (
        <Message status="error" className="ntq-design-exec-panel__error">{wb.attrError}</Message>
      ) : null}
      {wb.rollingError ? (
        <Message status="error" className="ntq-design-exec-panel__error">{wb.rollingError}</Message>
      ) : null}

      <div className="ntq-design-exec-panel__body">
        <div className="ntq-design-exec-panel__actions">
          <RainbowButton
            shape="pill"
            icon={currentStepDone || wb.executionBusy ? 'refresh' : 'play'}
            shimmer
            disabled={
              wb.disableMetaActions
              || wb.attributeBusy
              || wb.rollingBusy
              || (panelBusy && !wb.executionBusy)
            }
            onClick={wb.handleRunCurrentStep}
            aria-label={
              wb.executionBusy
                ? t('ui.strategy.design.exec.queue', '加入队列')
                : (currentStepDone
                  ? t('ui.strategy.design.exec.rerun', '重新模拟')
                  : t('ui.strategy.design.exec.start', '开始模拟'))
            }
            data-ntq-help="start-simulation"
          >
            {wb.executionBusy
              ? t('ui.strategy.design.exec.queue', '加入队列')
              : (currentStepDone
                ? t('ui.strategy.design.exec.rerun', '重新模拟')
                : t('ui.strategy.design.exec.start', '开始模拟'))}
          </RainbowButton>
          {attributeControl}
          {rollingControl}
          {prevStep ? (
            <RainbowButton
              shape="pill"
              ring="plain"
              disabled={wb.disableMetaActions || panelBusy}
              onClick={handleGoPrevStep}
            >
              {t('ui.strategy.design.exec.prev', '上一步')}
            </RainbowButton>
          ) : null}
          {nextStep ? (
            <RainbowButton
              shape="pill"
              ring="plain"
              disabled={!currentStepDone || panelBusy}
              onClick={handleGoNextStep}
            >
              {t('ui.strategy.design.exec.next', '下一步')}
            </RainbowButton>
          ) : null}
        </div>

        <div className="ntq-design-exec-panel__status">
          <div className="ntq-design-exec-panel__status-primary">
            {statusCopy.primary}
          </div>
          <div className="ntq-muted ntq-design-exec-panel__status-secondary">
            {statusCopy.secondary}
          </div>
          <div
            className="ntq-design-exec-panel__progress-slot"
            aria-hidden={!statusCopy.showProgress}
          >
            <ProgressBar
              size="sm"
              value={progressValue}
              className={[
                'ntq-design-exec-panel__progress',
                statusCopy.showProgress ? 'ntq-design-exec-panel__progress--visible' : '',
              ].filter(Boolean).join(' ')}
              aria-label={t('ui.strategy.design.exec.progress_aria', '执行进度')}
            />
          </div>
        </div>
      </div>
    </section>
  );
}

export default StrategyDesignExecutionPanel;
