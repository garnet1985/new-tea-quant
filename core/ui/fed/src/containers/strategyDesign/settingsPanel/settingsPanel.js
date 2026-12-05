import React, { useCallback, useMemo, useState } from 'react';
import { Accordion } from 'ui';
import Editor from 'containers/editor';
import {
  GoalSettingsEditor,
  SamplingSettingsEditor,
  SettingsSchemaEditor,
  SimulationSettingsEditor,
  buildStrategyCoreSchema,
  buildStrategyDataSchema,
  buildStrategyPortfolioSchema,
  buildStrategySamplingSchema,
  buildStrategySimulationSchema,
  strategyPriceSimulatorSchema,
} from 'containers/strategySettings';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import {
  settingsGlobalTitle,
  settingsGlobalTooltip,
  settingsStepTitle,
} from '../constants/strategyDesignSettingsLayout';
import StrategyDesignPeerStrategies from '../peerStrategies';
import './style.scss';

const LOCALE_PREFIX = 'ui.strategy.';

function CoreSettingsBlock({ showHint, coreEditorContext, settings, schema, t }) {
  return (
    <div className="ntq-design-settings-core-wrap">
      <div className="ntq-design-settings-core-hint" aria-hidden={!showHint}>
        {showHint ? (
          <p className="ntq-muted">
            {t(
              'ui.strategy.settings.core_hint',
              '修改核心参数后请回到「机会盘点」重新运行。',
            )}
          </p>
        ) : null}
      </div>
      <Editor
        schema={schema}
        value={settings}
        onChange={() => {}}
        context={coreEditorContext}
      />
    </div>
  );
}

const hasPriceSimulatorFields = Array.isArray(strategyPriceSimulatorSchema.children)
  && strategyPriceSimulatorSchema.children.length > 0;

function StrategyDesignSettingsPanel({
  activeStep,
  settings,
  onSettingsChange,
  coreEditor,
  onGoalChange,
  onSamplingChange,
  onSimulationChange,
  onPriceSimulatorChange,
  onPortfolioChange,
  allocationModeOptions,
  samplingStrategyOptions,
  simulationTemplateOptions,
  simulationTemplateProfiles,
  skipInvestmentWhenOptions,
}) {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const [simulationEditorErrors, setSimulationEditorErrors] = useState({});

  const coreSchema = useMemo(() => buildStrategyCoreSchema(t), [t]);
  const dataSchema = useMemo(() => buildStrategyDataSchema(t), [t]);
  const portfolioSchema = useMemo(
    () => buildStrategyPortfolioSchema(allocationModeOptions, t),
    [allocationModeOptions, t],
  );
  const samplingSchema = useMemo(
    () => buildStrategySamplingSchema(samplingStrategyOptions, t),
    [samplingStrategyOptions, t],
  );
  const simulationSchema = useMemo(
    () => buildStrategySimulationSchema(
      simulationTemplateOptions,
      skipInvestmentWhenOptions,
      t,
    ),
    [simulationTemplateOptions, skipInvestmentWhenOptions, t],
  );
  const editorContext = useMemo(() => ({ defaultTooltipShine: true }), []);
  const coreEditorContext = useMemo(
    () => ({ ...editorContext, coreEditor }),
    [editorContext, coreEditor],
  );

  const validateSimulationDates = useCallback((nextValue) => {
    const start = nextValue?.start_date || '';
    const end = nextValue?.end_date || '';
    const errors = {};
    if (start && end && end < start) {
      errors.end_date = t(
        'ui.strategy.settings.end_before_start',
        '结束日期不能早于开始日期',
      );
    }
    return errors;
  }, [t]);

  const showCoreHint = activeStep === 'price' || activeStep === 'portfolio';

  const stepSettingsBody = useMemo(() => {
    if (activeStep === 'enum') {
      return (
        <>
          <Accordion title={t('ui.strategy.settings.acc_goal', '目标设置')} variant="nested">
            <GoalSettingsEditor
              goal={settings?.goal}
              onGoalChange={onGoalChange}
              context={editorContext}
            />
          </Accordion>
          <Editor
            schema={coreSchema}
            value={settings}
            onChange={() => {}}
            context={coreEditorContext}
          />
        </>
      );
    }

    if (activeStep === 'price') {
      return (
        <>
          {hasPriceSimulatorFields ? (
            <Accordion title={t('ui.strategy.settings.acc_price', '价格回测参数')} variant="nested">
              <SettingsSchemaEditor
                schema={strategyPriceSimulatorSchema}
                value={settings?.price_simulator}
                onChange={onPriceSimulatorChange}
                context={editorContext}
              />
            </Accordion>
          ) : null}
          <CoreSettingsBlock
            showHint={showCoreHint}
            coreEditorContext={coreEditorContext}
            settings={settings}
            schema={coreSchema}
            t={t}
          />
        </>
      );
    }

    if (activeStep === 'portfolio') {
      return (
        <>
          <Accordion title={t('ui.strategy.settings.acc_portfolio', '投资模拟参数')} variant="nested">
            <SettingsSchemaEditor
              schema={portfolioSchema}
              value={settings?.portfolio}
              onChange={onPortfolioChange}
              context={editorContext}
            />
          </Accordion>
          <CoreSettingsBlock
            showHint={showCoreHint}
            coreEditorContext={coreEditorContext}
            settings={settings}
            schema={coreSchema}
            t={t}
          />
        </>
      );
    }

    return null;
  }, [
    activeStep,
    coreSchema,
    portfolioSchema,
    coreEditorContext,
    editorContext,
    onPortfolioChange,
    onGoalChange,
    onPriceSimulatorChange,
    settings,
    showCoreHint,
    t,
  ]);

  return (
    <div className="ntq-design-settings-panel">
      <Accordion
        title={settingsStepTitle(t)}
        defaultExpanded
        data-ntq-help="design-settings-specific"
      >
        <div className="ntq-design-settings-panel__stack">
          {stepSettingsBody}
        </div>
      </Accordion>
      <Accordion
        title={settingsGlobalTitle(t)}
        tooltip={settingsGlobalTooltip(t)}
        shine={Boolean(editorContext.defaultTooltipShine)}
        defaultExpanded
        data-ntq-help="design-settings-global"
      >
        <div className="ntq-design-settings-panel__stack">
          <Accordion title={t('ui.strategy.settings.acc_data', '数据设置')} variant="nested">
            <SettingsSchemaEditor
              schema={dataSchema}
              value={settings}
              onChange={onSettingsChange}
              context={editorContext}
            />
          </Accordion>
          <Accordion title={t('ui.strategy.settings.acc_sampling', '采样配置')} variant="nested">
            <SamplingSettingsEditor
              sampling={settings?.sampling}
              onSamplingChange={onSamplingChange}
              schema={samplingSchema}
              context={editorContext}
            />
          </Accordion>
          <Accordion title={t('ui.strategy.settings.acc_simulation', '回测设置')} variant="nested">
            <SimulationSettingsEditor
              simulation={settings?.simulation}
              onSimulationChange={onSimulationChange}
              schema={simulationSchema}
              simulationTemplateProfiles={simulationTemplateProfiles}
              errors={simulationEditorErrors}
              onValidate={validateSimulationDates}
              onValidationChange={setSimulationEditorErrors}
              context={editorContext}
            />
          </Accordion>
        </div>
      </Accordion>
      <StrategyDesignPeerStrategies />
    </div>
  );
}

export default StrategyDesignSettingsPanel;
