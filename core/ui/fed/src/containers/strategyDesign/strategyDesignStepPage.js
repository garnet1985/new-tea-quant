import React, { useCallback } from 'react';
import { Message } from 'ui';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import StrategyDesignExecutionPanel from './executionPanel';
import StrategyDesignReportPanel from './reportPanel';
import { StrategySettingsContainer } from 'containers/strategySettings';
import StrategyDesignDraftSync from './hooks/draftSync';
import StrategyDesignDraftChangeBridge from './hooks/draftChangeBridge';
import StrategyDesignDecisionStep from './decisionStep';
import StrategyDesignSettingsPanel from './settingsPanel';
import { useStrategyDesignSettingsOptions } from './hooks/useStrategyDesignSettingsOptions';
import { useStrategyDesignWorkbenchContext } from './strategyDesignWorkbenchContext';
import './strategyDesignStepPage.scss';

const LOCALE_PREFIX = 'ui.strategy.';

function StrategyDesignStepPage() {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const wb = useStrategyDesignWorkbenchContext();
  const { setDraftSettings } = wb;
  const options = useStrategyDesignSettingsOptions();

  const handleDraftSync = useCallback((nextDraft) => {
    setDraftSettings(nextDraft);
  }, [setDraftSettings]);

  if (!wb.hasValidSettings) {
    return (
      <div className="ntq-design-step-page">
        <Message status="error">
          {wb.settingsError || t(
            'ui.strategy.settings.unavailable',
            '策略配置不可用，无法打开设置编辑器。',
          )}
        </Message>
      </div>
    );
  }

  if (wb.activeStep === 'decision') {
    return (
      <div className="ntq-design-step-page">
        <StrategyDesignDecisionStep />
      </div>
    );
  }

  return (
    <div className="ntq-design-step-page">
      {options.optionsError ? (
        <Message status="error">{options.optionsError}</Message>
      ) : null}
      <StrategySettingsContainer initialSettings={wb.initialSettings}>
        {({
          draftSettings,
          setDraftSettings,
          coreEditor,
          onGoalChange,
          onSamplingChange,
          onSimulationChange,
          onPriceSimulatorChange,
          onPortfolioChange,
        }) => (
          <>
            <StrategyDesignDraftSync
              draftSettings={draftSettings}
              onDraftSettingsChange={handleDraftSync}
            />
            <StrategyDesignDraftChangeBridge
              draftSettings={draftSettings}
              strategyName={wb.strategyName}
              isLoadingSettings={wb.isLoadingSettings}
              onReset={wb.handleDraftDrivenReset}
              suppressDraftDrivenPanelResetRef={wb.suppressDraftDrivenPanelResetRef}
            />
            <div className="ntq-design-step-page__grid">
              <div
                className="ntq-design-step-page__settings"
                data-ntq-help="design-settings"
                onFocusCapture={wb.handleSettingsFocus}
              >
                <StrategyDesignSettingsPanel
                  activeStep={wb.activeStep}
                  settings={draftSettings}
                  onSettingsChange={setDraftSettings}
                  coreEditor={coreEditor}
                  onGoalChange={onGoalChange}
                  onSamplingChange={onSamplingChange}
                  onSimulationChange={onSimulationChange}
                  onPriceSimulatorChange={onPriceSimulatorChange}
                  onPortfolioChange={onPortfolioChange}
                  allocationModeOptions={options.allocationModeOptions}
                  samplingStrategyOptions={options.samplingStrategyOptions}
                  simulationTemplateOptions={options.simulationTemplateOptions}
                  simulationTemplateProfiles={options.simulationTemplateProfiles}
                  skipInvestmentWhenOptions={options.skipInvestmentWhenOptions}
                />
              </div>
              <div className="ntq-design-step-page__right">
                <StrategyDesignExecutionPanel />
                <StrategyDesignReportPanel />
              </div>
            </div>
          </>
        )}
      </StrategySettingsContainer>
    </div>
  );
}

export default StrategyDesignStepPage;
