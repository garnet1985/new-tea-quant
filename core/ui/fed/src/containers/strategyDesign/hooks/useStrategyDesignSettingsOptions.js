import { useEffect, useState } from 'react';
import {
  fetchCapitalAllocationModeConfig,
  fetchSamplingStrategyConfig,
  fetchSimulationTemplateConfig,
  fetchSkipInvestmentWhenOptions,
} from '../../../api/strategyApi';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';

const LOCALE_PREFIX = 'ui.strategy.';

/** 制定策略设置面板：下拉/模板等选项。 */
export function useStrategyDesignSettingsOptions() {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const [allocationModeOptions, setAllocationModeOptions] = useState([]);
  const [samplingStrategyOptions, setSamplingStrategyOptions] = useState([]);
  const [simulationTemplateOptions, setSimulationTemplateOptions] = useState([]);
  const [simulationTemplateProfiles, setSimulationTemplateProfiles] = useState({});
  const [skipInvestmentWhenOptions, setSkipInvestmentWhenOptions] = useState([]);
  const [optionsError, setOptionsError] = useState('');

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      fetchCapitalAllocationModeConfig(),
      fetchSamplingStrategyConfig(),
      fetchSimulationTemplateConfig(),
      fetchSkipInvestmentWhenOptions(),
    ])
      .then(([allocationConfig, samplingConfig, simulationConfig, skipWhenOptions]) => {
        if (cancelled) return;
        setAllocationModeOptions(allocationConfig?.options || []);
        setSamplingStrategyOptions(samplingConfig?.options || []);
        setSimulationTemplateOptions(simulationConfig?.options || []);
        setSimulationTemplateProfiles(simulationConfig?.profiles || {});
        setSkipInvestmentWhenOptions(skipWhenOptions || []);
        setOptionsError('');
      })
      .catch((err) => {
        if (cancelled) return;
        setOptionsError(
          err?.message || t('ui.strategy.settings.options_failed', '读取设置选项失败'),
        );
        setAllocationModeOptions([]);
        setSamplingStrategyOptions([]);
        setSimulationTemplateOptions([]);
        setSimulationTemplateProfiles({});
        setSkipInvestmentWhenOptions([]);
      });
    return () => {
      cancelled = true;
    };
  }, [t]);

  return {
    allocationModeOptions,
    samplingStrategyOptions,
    simulationTemplateOptions,
    simulationTemplateProfiles,
    skipInvestmentWhenOptions,
    optionsError,
  };
}
