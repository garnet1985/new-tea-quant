import React, { useCallback, useMemo } from 'react';
import { ChartPanel, MetricCard, MetricGrid, useGridApiRef } from 'ui';
import ReportBlock from 'ntq-ui/reportBlock';
import '../reportBlock.scss';
import {
  buildPriceChartTips,
  buildPriceMetricTips,
  buildPriceSectionTips,
  buildReportStockGridTips,
} from '../reportMetricTips';
import { formatReportMoney } from '../lib/formatReportMoney';
import ReportUnavailableHint from '../reportUnavailableHint';
import ReportStockGridSection from '../reportStockGridSection';
import ExecutionSkipCards from '../executionSkipCards';
import OpenAtEndBlock from '../openAtEndBlock';
import { useReportStockSearch } from '../hooks/useReportStockSearch';
import { stockCodeColumn, stockNameColumn } from '../lib/reportStockColumns';
import { stockNavRowsFromGrid } from 'service/stockNav';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import {
  REPORT_CHART_AXIS_LABEL,
  REPORT_CHART_AXIS_LABEL_SM,
  REPORT_CHART_AXIS_LINE,
  REPORT_CHART_GRID_BASE,
  REPORT_CHART_GRID_ROI_BUCKET,
  REPORT_CHART_SPLIT_LINE,
  REPORT_CHART_TOOLTIP,
  reportChartSignedBarData,
  reportChartRoiBucketBarData,
} from '../lib/reportChartsTheme';

function tooltipPrimaryValue(point) {
  const raw = point?.data;
  if (raw != null && typeof raw === 'object' && Object.prototype.hasOwnProperty.call(raw, 'value')) {
    return raw.value;
  }
  return raw;
}

function buildRoiDistributionOption(metrics, t) {
  const scopeNote = `<br/><span style="font-size:11px;opacity:.85">${t(
    'ui.strategy.report.price.roi_scope_note',
    '仅含按持仓目标规则退出的交易',
  )}</span>`;

  return {
    animation: false,
    grid: { ...REPORT_CHART_GRID_BASE, left: 30 },
    xAxis: {
      type: 'category',
      data: metrics.roiPercentileLabels,
      axisTick: { show: false },
      axisLine: REPORT_CHART_AXIS_LINE,
      axisLabel: REPORT_CHART_AXIS_LABEL,
    },
    yAxis: {
      type: 'value',
      splitNumber: 3,
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { ...REPORT_CHART_AXIS_LABEL, formatter: '{value}%' },
      splitLine: REPORT_CHART_SPLIT_LINE,
    },
    series: [
      {
        type: 'bar',
        data: reportChartSignedBarData(metrics.roiPercentileValues),
        barMaxWidth: 28,
      },
    ],
    tooltip: {
      ...REPORT_CHART_TOOLTIP,
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      formatter: (params) => {
        const point = params?.[0];
        if (!point) return '';
        const val = tooltipPrimaryValue(point);
        return t(
          'ui.strategy.report.price.roi_tip',
          '{axis}<br/>收益率（ROI）：{val}%{scope}',
          { axis: point.axisValue, val, scope: scopeNote },
        );
      },
    },
  };
}

function buildRoiBucketOption(metrics, t) {
  const sampleCount = metrics.roiDistributionSampleCount;
  const scopeNote = `<br/><span style="font-size:11px;opacity:.85">${t(
    'ui.strategy.report.price.roi_scope_note',
    '仅含按持仓目标规则退出的交易',
  )}</span>`;

  return {
    animation: false,
    grid: REPORT_CHART_GRID_ROI_BUCKET,
    xAxis: {
      type: 'category',
      data: metrics.roiBucketLabels,
      axisTick: { show: false },
      axisLine: REPORT_CHART_AXIS_LINE,
      axisLabel: { ...REPORT_CHART_AXIS_LABEL_SM, interval: 0, rotate: 25 },
    },
    yAxis: {
      type: 'value',
      splitNumber: 3,
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: REPORT_CHART_AXIS_LABEL,
      splitLine: REPORT_CHART_SPLIT_LINE,
    },
    series: [
      {
        type: 'bar',
        data: reportChartRoiBucketBarData(metrics.roiBucketCounts, metrics.roiBucketLabels),
        barMaxWidth: 24,
      },
    ],
    tooltip: {
      ...REPORT_CHART_TOOLTIP,
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      formatter: (params) => {
        const point = params?.[0];
        if (!point) return '';
        const count = Number(tooltipPrimaryValue(point)) || 0;
        const pct = ((count / sampleCount) * 100).toFixed(1);
        return t(
          'ui.strategy.report.price.bucket_tip',
          '{axis}<br/>投资次数：{count} ({pct}%){scope}',
          { axis: point.axisValue, count, pct, scope: scopeNote },
        );
      },
    },
  };
}

function PriceFactorReport({
  metrics,
  stockRows,
  title,
  showStockGrid = true,
  stockGridOverlay = null,
  priceRefStockTotal,
  stockGridLoading = false,
  hideTitle = false,
  onStockSelect,
  stockLinkEnabled = false,
}) {
  const { t } = useLocaleMessages('ui.strategy.');
  const resolvedTitle = title != null && title !== ''
    ? title
    : t('ui.strategy.report.price.title', '价格回测报告');
  const gridTips = useMemo(() => buildReportStockGridTips(t), [t]);
  const sectionTips = useMemo(() => buildPriceSectionTips(t), [t]);
  const metricTips = useMemo(() => buildPriceMetricTips(t), [t]);
  const chartTips = useMemo(() => buildPriceChartTips(t), [t]);
  const { stockSearch, setStockSearch, filteredRows } = useReportStockSearch(stockRows);
  const gridApiRef = useGridApiRef();
  const handleStockSelect = useCallback((row) => {
    if (typeof onStockSelect !== 'function') return;
    onStockSelect(row, stockNavRowsFromGrid(gridApiRef, filteredRows));
  }, [filteredRows, gridApiRef, onStockSelect]);

  const avail = metrics?._availability ?? {
    overview: false,
    sampleCoverage: false,
    profitBasics: false,
    roiPercentileViz: false,
    roiBucketViz: false,
    executionSkips: false,
  };

  const roiTruncatedCount = Number(metrics?.roiTruncatedExitCount) || 0;
  const roiSampleCount = Number(metrics?.roiDistributionSampleCount) || 0;
  const roiAllTruncated = roiTruncatedCount > 0 && roiSampleCount <= 0;
  const roiTruncatedNote = roiTruncatedCount > 0
    ? chartTips.roiBucketTruncatedNote(roiTruncatedCount)
    : null;

  const stockColumns = useMemo(() => [
    stockCodeColumn({ onStockSelect: handleStockSelect, stockLinkEnabled, t }),
    stockNameColumn(t),
    {
      field: 'avgRoi',
      headerName: t('ui.strategy.report.price.col_avg_roi', '平均收益（ROI）'),
      width: 140,
      valueFormatter: (params) => {
        const v = Number(params.value);
        if (!Number.isFinite(v)) return '—';
        const signed = v > 0 ? '+' : '';
        return `${signed}${v.toFixed(2)}%`;
      },
    },
    {
      field: 'winRate',
      headerName: t('ui.strategy.report.price.col_win_rate', '胜率'),
      width: 110,
      valueFormatter: (params) => `${params.value}%`,
    },
    {
      field: 'totalInvestments',
      headerName: t('ui.strategy.report.price.col_total_inv', '机会总数'),
      width: 110,
      valueFormatter: (params) => t('ui.strategy.report.fmt.count_unit', '{n} 个', { n: params.value }),
    },
    {
      field: 'avgDurationDays',
      headerName: t('ui.strategy.report.price.col_avg_dur', '平均交易时长'),
      width: 130,
      valueFormatter: (params) => t('ui.strategy.report.fmt.days', '{n} 天', { n: params.value }),
    },
    {
      field: 'expirationRatio',
      headerName: t('ui.strategy.report.price.col_exp_ratio', '过期比例'),
      width: 110,
      valueFormatter: (params) => `${params.value}%`,
    },
  ], [handleStockSelect, stockLinkEnabled, t]);

  const stockGridTip = [
    gridTips.price,
    typeof priceRefStockTotal === 'number' && priceRefStockTotal > 0
      ? t('ui.strategy.report.stock_total', '当前共 {n} 只股票。', { n: priceRefStockTotal })
      : '',
  ].filter(Boolean).join(' ');

  if (!metrics || typeof metrics !== 'object') {
    return <ReportUnavailableHint />;
  }

  const volCardHint = (() => {
    if (!avail.roiPercentileViz) return '';
    if (Number.isFinite(metrics.roiStdPct)) {
      return [
        Number.isFinite(metrics.roiP50) ? `P50 ${metrics.roiP50}%` : '',
        Number.isFinite(metrics.roiIqr) ? `IQR ${metrics.roiIqr}%` : '',
      ].filter(Boolean).join(' · ');
    }
    return [
      Number.isFinite(metrics.roiIqr) ? `IQR ${metrics.roiIqr}%` : '',
      metrics.roiConclusion || '',
    ].filter(Boolean).join(' · ');
  })();

  return (
    <div className="ntq-report-step-stack">
      {!hideTitle ? (
        <h3 className="ntq-report-step-stack__title">{resolvedTitle}</h3>
      ) : null}

      {showStockGrid ? (
        <ReportStockGridSection
          loading={stockGridLoading}
          overlay={stockGridOverlay}
          filteredRows={filteredRows}
          title={t('ui.strategy.report.stock_sample', '逐股样本')}
          tip={stockGridTip}
          searchValue={stockSearch}
          onSearchChange={setStockSearch}
          columns={stockColumns}
          apiRef={gridApiRef}
          sortingMode="client"
          initialSortModel={[{ field: 'avgRoi', sort: 'desc' }]}
        />
      ) : null}

      <ReportBlock
        title={t('ui.strategy.report.price.sec_overview', '回测总体')}
        tip={sectionTips.overview}
      >
        {avail.overview ? (
          <MetricGrid>
            <MetricCard title={t('ui.strategy.report.price.win_rate', '胜率')} titleTip={metricTips.winRate} value={`${metrics.winRate}%`} />
            <MetricCard
              title={t('ui.strategy.report.price.avg_roi', '平均每笔收益率（ROI）')}
              titleTip={metricTips.avgRoi}
              value={`${metrics.avgRoi}%`}
            />
            <MetricCard
              title={t('ui.strategy.report.price.avg_hold', '平均持有时长')}
              titleTip={metricTips.avgDurationDays}
              value={t('ui.strategy.report.fmt.days', '{n} 天', { n: metrics.avgDurationDays })}
            />
            <MetricCard
              title={t('ui.strategy.report.price.annual', '年化收益（自然日）')}
              titleTip={metricTips.annualReturn}
              value={`${metrics.annualReturn}%`}
            />
          </MetricGrid>
        ) : <ReportUnavailableHint />}
      </ReportBlock>

      <ReportBlock
        title={t('ui.strategy.report.price.sec_sample', '样本与覆盖')}
        tip={sectionTips.sampleCoverage}
      >
        {avail.sampleCoverage ? (
          <MetricGrid>
            <MetricCard
              title={t('ui.strategy.report.price.total_inv', '总投资次数')}
              titleTip={metricTips.totalInvestments}
              value={metrics.totalInvestments.toLocaleString()}
            />
            <MetricCard
              title={t('ui.strategy.report.price.stocks_with_ops', '产生机会股票数')}
              titleTip={metricTips.stocksWithOpportunities}
              value={metrics.stocksWithOpportunities.toLocaleString()}
            />
            <MetricCard
              title={t('ui.strategy.report.price.avg_inv_per_stock', '每股平均投资次数')}
              titleTip={metricTips.avgInvestmentsPerStock}
              value={metrics.avgInvestmentsPerStock.toFixed(2)}
            />
          </MetricGrid>
        ) : <ReportUnavailableHint />}
      </ReportBlock>

      <OpenAtEndBlock book={metrics.openAtEnd} kind="price" t={t} />

      <ReportBlock
        title={t('ui.strategy.report.sec_skips', '成交跳过统计')}
        tip={sectionTips.executionSkips}
      >
        {avail.executionSkips ? (
          <ExecutionSkipCards metrics={metrics} tips={metricTips} />
        ) : <ReportUnavailableHint />}
      </ReportBlock>

      <ReportBlock
        title={t('ui.strategy.report.price.sec_pnl', '盈亏结构（含收益率分位）')}
        tip={sectionTips.profitStructure}
      >
        {avail.profitBasics ? (
          <MetricGrid>
            <MetricCard
              title={t('ui.strategy.report.price.win_loss_count', '盈亏次数')}
              titleTip={metricTips.winLossCount}
              value={`${metrics.totalWinInvestments} / ${metrics.totalLossInvestments}`}
              hint={t('ui.strategy.report.price.win_loss_hint', '赢单 / 亏单')}
            />
            <MetricCard
              title={t('ui.strategy.report.price.avg_profit_inv', '每笔平均盈利')}
              titleTip={metricTips.avgProfitPerInvestment}
              value={formatReportMoney(metrics.avgProfitPerInvestment)}
            />
            <MetricCard
              title={t('ui.strategy.report.price.avg_profit_stock', '每股平均盈利')}
              titleTip={metricTips.avgProfitPerStock}
              value={formatReportMoney(metrics.avgProfitPerStock)}
            />
            {avail.roiPercentileViz ? (
              <MetricCard
                title={t('ui.strategy.report.price.roi_vol', '收益率（ROI）波动')}
                titleTip={metricTips.roiVolatility}
                value={
                  Number.isFinite(metrics.roiStdPct)
                    ? t('ui.strategy.report.price.roi_std', '标准差 {n}%（样本）', { n: metrics.roiStdPct })
                    : t(
                      'ui.strategy.report.price.roi_quartiles',
                      'P25 {p25}% · P50 {p50}% · P75 {p75}%',
                      { p25: metrics.roiP25, p50: metrics.roiP50, p75: metrics.roiP75 },
                    )
                }
                hint={volCardHint}
              />
            ) : null}
          </MetricGrid>
        ) : <ReportUnavailableHint />}
        {!avail.roiPercentileViz ? (
          <div className={[
            'ntq-report-step-stack__chart-fallback',
            avail.profitBasics ? 'ntq-report-step-stack__chart-fallback--spaced' : '',
          ].filter(Boolean).join(' ')}
          >
            <p className="ntq-caption ntq-muted">
              {roiAllTruncated
                ? chartTips.roiPercentileUnavailableAllTruncated(roiTruncatedCount)
                : chartTips.roiPercentileUnavailable}
            </p>
            {roiAllTruncated ? null : <ReportUnavailableHint />}
          </div>
        ) : (
          <ChartPanel
            title={t('ui.strategy.report.price.roi_pct_chart', '收益率（ROI）分位图')}
            tip={chartTips.roiPercentileCaption}
            option={buildRoiDistributionOption(metrics, t)}
            height={170}
            note={roiTruncatedNote}
            spaced
          />
        )}
        {!avail.roiBucketViz ? (
          <div className="ntq-report-step-stack__chart-fallback ntq-report-step-stack__chart-fallback--spaced">
            <p className="ntq-caption ntq-muted">
              {roiAllTruncated
                ? chartTips.roiBucketUnavailableAllTruncated(roiTruncatedCount)
                : chartTips.roiBucketUnavailable}
            </p>
            {roiAllTruncated ? null : <ReportUnavailableHint />}
          </div>
        ) : (
          <ChartPanel
            title={t('ui.strategy.report.price.roi_bucket_chart', '收益率（ROI）分布')}
            tip={chartTips.roiBucketCaption}
            option={buildRoiBucketOption(metrics, t)}
            height={190}
            note={roiTruncatedNote}
            spaced
          />
        )}
      </ReportBlock>
    </div>
  );
}

export default PriceFactorReport;
