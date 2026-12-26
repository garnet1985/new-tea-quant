import React from 'react';
import { Loading } from 'ui';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import ReportStockSampleGrid from '../reportStockSampleGrid';
import ReportUnavailableHint from '../reportUnavailableHint';
import {
  REPORT_EMPTY_MATCH_KEY,
  REPORT_EMPTY_MATCH_ZH,
} from '../reportMetrics/strategyReportMetricsNormalize';

/** 逐股表：加载 / 遮罩 / 空态包一层，列与排序仍由调用方传入。 */
function ReportStockGridSection({
  loading = false,
  overlay = null,
  filteredRows,
  loadingMessage,
  hideWhenEmpty = true,
  emptyFallback,
  ...gridProps
}) {
  const { t } = useLocaleMessages('ui.strategy.');
  const resolvedLoading = loadingMessage != null && loadingMessage !== ''
    ? loadingMessage
    : t('ui.strategy.report.stock_loading', '正在加载逐股数据…');

  if (loading) {
    return (
      <div className="ntq-report-stock-grid-section">
        <Loading variant="inline" message={resolvedLoading} className="is-block" />
      </div>
    );
  }

  const hasRows = Array.isArray(filteredRows) && filteredRows.length > 0;
  const searchActive = String(gridProps.searchValue ?? '').trim() !== '';
  const showTable = Boolean(overlay || hasRows || !hideWhenEmpty || searchActive);
  if (!showTable) {
    return emptyFallback === undefined
      ? (
        <ReportUnavailableHint
          message={t(REPORT_EMPTY_MATCH_KEY, REPORT_EMPTY_MATCH_ZH)}
        />
      )
      : emptyFallback;
  }

  return (
    <div
      className="ntq-report-stock-grid-section"
      data-ntq-help={hasRows ? 'strategy-report-stock' : undefined}
    >
      {overlay}
      <ReportStockSampleGrid rows={filteredRows} {...gridProps} />
    </div>
  );
}

export default ReportStockGridSection;
