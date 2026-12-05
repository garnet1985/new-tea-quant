import React from 'react';
import { HelpTooltip } from 'ui';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import './style.scss';
import {
  backtestPeriodTooltip,
  formatBacktestPeriodLine,
  readBacktestPeriodFromSlot,
} from '../lib/backtestPeriodDisplay';

const LOCALE_PREFIX = 'ui.strategy.report.';

export default function BacktestPeriodBanner({ slot }) {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const period = readBacktestPeriodFromSlot(slot);
  const line = formatBacktestPeriodLine(period, t);
  if (!line) return null;

  return (
    <div className="ntq-backtest-period-banner ntq-muted">
      {line}
      <HelpTooltip title={backtestPeriodTooltip(t)} />
    </div>
  );
}
