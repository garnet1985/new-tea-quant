import React, { useCallback, useMemo } from 'react';
import { ChartPanel, MetricCard, MetricGrid, useGridApiRef } from 'ui';
import ReportBlock from 'ntq-ui/reportBlock';
import '../reportBlock.scss';
import {
  buildEnumChartTips,
  buildEnumMetricTips,
  buildEnumSectionTips,
  buildReportStockGridTips,
} from '../reportMetricTips';
import ReportUnavailableHint from '../reportUnavailableHint';
import ReportStockGridSection from '../reportStockGridSection';
import OpenAtEndBlock from '../openAtEndBlock';
import { useReportStockSearch } from '../hooks/useReportStockSearch';
import { stockCodeColumn, stockNameColumn } from '../lib/reportStockColumns';
import { stockNavRowsFromGrid } from 'service/stockNav';
import {
  REPORT_CHART_AXIS_LABEL,
  REPORT_CHART_AXIS_LINE,
  REPORT_CHART_DATA_LABEL,
  REPORT_CHART_GRID_BASE,
  REPORT_CHART_SPLIT_LINE,
  REPORT_CHART_TOOLTIP,
  reportChartSignedBarData,
} from '../lib/reportChartsTheme';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';

function buildStockDistributionOption(metrics, t) {
  const xData = Array.isArray(metrics?.opportunityCountLabels) ? metrics.opportunityCountLabels : [];
  const countData = Array.isArray(metrics?.opportunityCountStockCounts)
    ? metrics.opportunityCountStockCounts
    : [];
  const yData = Array.isArray(metrics?.opportunityCountStockRatios)
    ? metrics.opportunityCountStockRatios
    : [];
  return {
    animation: false,
    grid: { ...REPORT_CHART_GRID_BASE, left: 30 },
    xAxis: {
      type: 'category',
      data: xData,
      axisTick: { show: false },
      axisLine: REPORT_CHART_AXIS_LINE,
      axisLabel: REPORT_CHART_AXIS_LABEL,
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
        data: reportChartSignedBarData(yData),
        barMaxWidth: 28,
        label: {
          show: true,
          position: 'top',
          ...REPORT_CHART_DATA_LABEL,
          formatter: (params) => {
            const idx = Number(params?.dataIndex ?? -1);
            const count = idx >= 0 ? Number(countData[idx] ?? 0) : 0;
            const ratio = Number(params?.value ?? params?.data?.value ?? params?.data ?? 0);
            return t(
              'ui.strategy.report.enum.chart_bar_label',
              '{count}（{ratio}%）',
              { count, ratio },
            );
          },
        },
      },
    ],
    tooltip: {
      ...REPORT_CHART_TOOLTIP,
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      formatter: (params) => {
        const point = params?.[0];
        if (!point) return '';
        const idx = Number(point?.dataIndex ?? -1);
        const count = idx >= 0 ? Number(countData[idx] ?? 0) : 0;
        const ratio = Number(point?.value ?? point?.data?.value ?? point?.data ?? 0);
        return t(
          'ui.strategy.report.enum.chart_tooltip',
          '{axis} 次机会<br/>股票数：{count}（{ratio}%）',
          { axis: point.axisValue, count, ratio },
        );
      },
    },
  };
}

function OpportunityEnumrateReport({
  metrics,
  stockRows,
  title,
  showStockGrid = true,
  stockGridOverlay = null,
  enumRefStockTotal,
  stockGridLoading = false,
  hideTitle = false,
  onStockSelect,
  stockLinkEnabled = false,
}) {
  const { t } = useLocaleMessages('ui.strategy.');
  const resolvedTitle = title != null && title !== ''
    ? title
    : t('ui.strategy.report.enum.title', '机会盘点报告');
  const gridTips = useMemo(() => buildReportStockGridTips(t), [t]);
  const sectionTips = useMemo(() => buildEnumSectionTips(t), [t]);
  const metricTips = useMemo(() => buildEnumMetricTips(t), [t]);
  const chartTips = useMemo(() => buildEnumChartTips(t), [t]);
  const { stockSearch, setStockSearch, filteredRows } = useReportStockSearch(stockRows);
  const gridApiRef = useGridApiRef();
  const handleStockSelect = useCallback((row) => {
    if (typeof onStockSelect !== 'function') return;
    onStockSelect(row, stockNavRowsFromGrid(gridApiRef, filteredRows));
  }, [filteredRows, gridApiRef, onStockSelect]);

  const avail = metrics?._availability ?? {
    overview: false,
    stockStats: false,
    distribution: false,
    timing: false,
    tradability: false,
  };

  const stockColumns = useMemo(() => [
    stockCodeColumn({ onStockSelect: handleStockSelect, stockLinkEnabled, t }),
    stockNameColumn(t),
    {
      field: 'opportunities',
      headerName: t('ui.strategy.report.enum.col_ops', '机会数'),
      width: 110,
      valueFormatter: (params) => t(
        'ui.strategy.report.fmt.count_unit',
        '{n} 个',
        { n: params.value },
      ),
    },
    {
      field: 'completionRate',
      headerName: t('ui.strategy.report.enum.col_completeness', '完整度'),
      width: 110,
      valueFormatter: (params) => `${params.value}%`,
    },
    {
      field: 'triggerSpanDays',
      headerName: t('ui.strategy.report.enum.col_gap', '平均机会间隔'),
      width: 130,
      valueFormatter: (params) => t(
        'ui.strategy.report.fmt.days',
        '{n} 天',
        { n: params.value },
      ),
    },
  ], [handleStockSelect, stockLinkEnabled, t]);

  const stockGridTip = [
    gridTips.enum,
    typeof enumRefStockTotal === 'number' && enumRefStockTotal > 0
      ? t('ui.strategy.report.stock_total', '当前共 {n} 只股票。', { n: enumRefStockTotal })
      : '',
  ].filter(Boolean).join(' ');

  const distributionOption = useMemo(
    () => (avail.distribution ? buildStockDistributionOption(metrics, t) : null),
    [avail.distribution, metrics, t],
  );

  if (!metrics || typeof metrics !== 'object') {
    return <ReportUnavailableHint />;
  }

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
          initialSortModel={[{ field: 'opportunities', sort: 'desc' }]}
        />
      ) : null}

      <ReportBlock
        title={t('ui.strategy.report.enum.sec_overview', '机会总体统计')}
        tip={sectionTips.overview}
      >
        {avail.overview ? (
          <MetricGrid>
            <MetricCard
              title={t('ui.strategy.report.enum.total_ops', '机会总数')}
              titleTip={metricTips.totalOpportunities}
              value={t(
                'ui.strategy.report.enum.total_ops_val',
                '{ops}（共 {stocks} 只股票）',
                {
                  ops: metrics.totalOpportunities.toLocaleString(),
                  stocks: metrics.totalStocks.toLocaleString(),
                },
              )}
            />
          </MetricGrid>
        ) : <ReportUnavailableHint />}
      </ReportBlock>

      <OpenAtEndBlock book={metrics.openAtEnd} kind="enum" t={t} />

      <ReportBlock
        title={t('ui.strategy.report.enum.sec_stock_stats', '股票机会统计')}
        tip={sectionTips.stockStats}
      >
        {avail.stockStats ? (
          <MetricGrid>
            <MetricCard
              title={t('ui.strategy.report.enum.trigger_ratio', '触发机会的股票占比')}
              titleTip={metricTips.triggerStocksRatio}
              value={`${metrics.triggerStocks} / ${metrics.totalStocks} (${metrics.triggerRatio}%)`}
            />
            <MetricCard
              title={t('ui.strategy.report.enum.avg_per_stock', '平均每股产生机会数')}
              titleTip={metricTips.avgPerStock}
              value={Number(metrics.avgPerStock).toFixed(2)}
            />
          </MetricGrid>
        ) : <ReportUnavailableHint />}
        <ChartPanel
          title={t('ui.strategy.report.enum.chart_dist', '每股机会数分布')}
          tip={chartTips.opportunityDistribution}
          option={distributionOption}
          height={170}
          fallback={<ReportUnavailableHint />}
          spaced={Boolean(avail.stockStats)}
        />
      </ReportBlock>

      <ReportBlock
        title={t('ui.strategy.report.enum.sec_tradability', '涨跌停可成交性')}
        tip={sectionTips.tradability}
      >
        {avail.tradability ? (
          <MetricGrid>
            <MetricCard
              title={t('ui.strategy.report.enum.limit_up_buy', '涨停无法买入')}
              titleTip={metricTips.limitUpBuy}
              value={`${metrics.buyAtLimitUpCount.toLocaleString()} / ${metrics.buyTradabilitySampleCount.toLocaleString()}`}
              hint={t(
                'ui.strategy.report.fmt.ratio_pct',
                '占比 {n}%',
                { n: metrics.limitUpBuyRatio },
              )}
            />
            <MetricCard
              title={t('ui.strategy.report.enum.limit_down_sell', '跌停无法卖出')}
              titleTip={metricTips.limitDownSell}
              value={`${metrics.sellAtLimitDownCount.toLocaleString()} / ${metrics.sellTradabilitySampleCount.toLocaleString()}`}
              hint={t(
                'ui.strategy.report.fmt.ratio_pct',
                '占比 {n}%',
                { n: metrics.limitDownSellRatio },
              )}
            />
          </MetricGrid>
        ) : <ReportUnavailableHint />}
      </ReportBlock>

      <ReportBlock
        title={t('ui.strategy.report.enum.sec_timing', '机会出现')}
        tip={sectionTips.timing}
      >
        {avail.timing ? (
          <div className="ntq-report-step-stack__group">
            <MetricGrid>
              <MetricCard
                title={t('ui.strategy.report.enum.mean_gap', '平均每股机会间隔')}
                titleTip={metricTips.meanGap}
                value={t('ui.strategy.report.fmt.days', '{n} 天', { n: metrics.meanGap })}
              />
              <MetricCard
                title={t('ui.strategy.report.enum.mean_duration', '平均每股机会持续（天）')}
                titleTip={metricTips.meanDuration}
                value={t('ui.strategy.report.fmt.days', '{n} 天', { n: metrics.meanDuration })}
              />
            </MetricGrid>
            <MetricCard
              title={t('ui.strategy.report.enum.dispersion', '机会分散度')}
              titleTip={metricTips.dispersion}
              value={Number.isFinite(Number(metrics.stdGap))
                ? t('ui.strategy.report.enum.std_gap', '标准差 {n} 天', { n: metrics.stdGap })
                : '—'}
              hint={[
                Number.isFinite(Number(metrics.cv))
                  ? t('ui.strategy.report.enum.cv', '变异系数 {n}', { n: metrics.cv })
                  : null,
                (metrics.dispersionConclusion && String(metrics.dispersionConclusion).trim()) || null,
              ].filter(Boolean).join(' · ') || undefined}
            />
          </div>
        ) : <ReportUnavailableHint />}
      </ReportBlock>
    </div>
  );
}

export default OpportunityEnumrateReport;
