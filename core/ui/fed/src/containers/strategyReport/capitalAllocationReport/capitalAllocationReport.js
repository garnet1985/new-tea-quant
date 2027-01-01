import React, { useCallback, useMemo } from 'react';
import { ChartPanel, MetricCard, MetricGrid, useGridApiRef } from 'ui';
import ReportBlock from 'ntq-ui/reportBlock';
import '../reportBlock.scss';
import {
  buildCapitalChartTips,
  buildCapitalMetricTips,
  buildCapitalSectionTips,
  buildReportStockGridTips,
} from '../reportMetricTips';
import ReportUnavailableHint from '../reportUnavailableHint';
import ReportStockGridSection from '../reportStockGridSection';
import ExecutionSkipCards from '../executionSkipCards';
import { useReportStockSearch } from '../hooks/useReportStockSearch';
import { stockCodeColumn, stockNameColumn } from '../lib/reportStockColumns';
import { stockNavRowsFromGrid } from 'service/stockNav';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import { formatReportMoney } from '../lib/formatReportMoney';
import { buildPortfolioEventChartOption } from '../lib/portfolioEventChart';
import PortfolioTradeLifecycleTable from '../portfolioTradeLifecycleTable';
import OpenAtEndBlock from '../openAtEndBlock';

function formatRiskRatio(value) {
  if (!Number.isFinite(value)) return '—';
  return Number(value).toFixed(2);
}

function CapitalAllocationReport({
  metrics,
  stockRows,
  title,
  showStockGrid = true,
  showTradeChart = true,
  hideTitle = false,
  onStockSelect,
  stockLinkEnabled = false,
}) {
  const { t } = useLocaleMessages('ui.strategy.');
  const resolvedTitle = title != null && title !== ''
    ? title
    : t('ui.strategy.report.capital.title', '投资模拟报告');
  const gridTips = useMemo(() => buildReportStockGridTips(t), [t]);
  const sectionTips = useMemo(() => buildCapitalSectionTips(t), [t]);
  const metricTips = useMemo(() => buildCapitalMetricTips(t), [t]);
  const chartTips = useMemo(() => buildCapitalChartTips(t), [t]);
  const { stockSearch, setStockSearch, derivedStockRows, filteredRows } = useReportStockSearch(stockRows);
  const sampleApiRef = useGridApiRef();
  const handleSampleSelect = useCallback((row) => {
    if (typeof onStockSelect !== 'function') return;
    onStockSelect(row, stockNavRowsFromGrid(sampleApiRef, filteredRows));
  }, [filteredRows, onStockSelect, sampleApiRef]);

  const stockColumns = useMemo(() => [
    stockCodeColumn({ onStockSelect: handleSampleSelect, stockLinkEnabled, t }),
    stockNameColumn(t),
    {
      field: 'tradeCount',
      headerName: t('ui.strategy.report.capital.col_trades', '交易次数'),
      width: 110,
      valueFormatter: (params) => t('ui.strategy.report.fmt.trades', '{n} 次', { n: params.value }),
    },
    {
      field: 'pnl',
      headerName: t('ui.strategy.report.capital.col_pnl', '累计盈亏'),
      width: 130,
      valueFormatter: (params) => `${params.value >= 0 ? '+' : ''}${formatReportMoney(params.value)}`,
    },
    {
      field: 'winRate',
      headerName: t('ui.strategy.report.capital.col_win_rate', '胜率'),
      width: 110,
      valueFormatter: (params) => `${params.value}%`,
    },
  ], [handleSampleSelect, stockLinkEnabled, t]);

  if (!metrics || typeof metrics !== 'object') {
    return <ReportUnavailableHint />;
  }

  const executionSkipsAvail = metrics?._availability?.executionSkips ?? false;

  const showStockSampleGrid = Boolean(showStockGrid && derivedStockRows.length > 0);

  return (
    <div className="ntq-report-step-stack">
      {!hideTitle ? (
        <h3 className="ntq-report-step-stack__title">{resolvedTitle}</h3>
      ) : null}

      <PortfolioTradeLifecycleTable
        metrics={metrics}
        showChartAction={showTradeChart}
        onStockSelect={onStockSelect}
        stockLinkEnabled={stockLinkEnabled}
      />

      {showStockSampleGrid ? (
        <ReportStockGridSection
          filteredRows={filteredRows}
          hideWhenEmpty={false}
          title={t('ui.strategy.report.stock_sample', '逐股样本')}
          tip={gridTips.portfolio}
          searchValue={stockSearch}
          onSearchChange={setStockSearch}
          columns={stockColumns}
          apiRef={sampleApiRef}
        />
      ) : null}

      <ReportBlock
        title={t('ui.strategy.report.capital.sec_overview', '投资模拟总览')}
        tip={sectionTips.overview}
      >
        <MetricGrid columns={3}>
          <MetricCard
            title={t('ui.strategy.report.capital.initial', '初始资金')}
            titleTip={metricTips.initialCapital}
            value={formatReportMoney(metrics.initialCapital)}
          />
          <MetricCard
            title={t('ui.strategy.report.capital.final_equity', '最终总资产')}
            titleTip={metricTips.finalEquity}
            value={formatReportMoney(metrics.finalEquity)}
          />
          <MetricCard
            title={t('ui.strategy.report.capital.total_return', '总收益率')}
            titleTip={metricTips.totalReturnPct}
            value={`${metrics.totalReturnPct}%`}
            hint={t('ui.strategy.report.capital.return_includes_open', '含未实现')}
          />
          <MetricCard
            title={t('ui.strategy.report.capital.calmar', '卡玛比率')}
            titleTip={metricTips.calmarRatio}
            value={formatRiskRatio(metrics.calmarRatio)}
          />
          <MetricCard
            title={t('ui.strategy.report.capital.sharpe', '夏普比率')}
            titleTip={metricTips.sharpeRatio}
            value={formatRiskRatio(metrics.sharpeRatio)}
          />
          <MetricCard
            title={t('ui.strategy.report.capital.sortino', '索提诺比率')}
            titleTip={metricTips.sortinoRatio}
            value={formatRiskRatio(metrics.sortinoRatio)}
          />
        </MetricGrid>
        <ChartPanel
          title={t('ui.strategy.report.capital.equity_chart', '资产与回撤')}
          note={t('ui.strategy.report.capital.equity_note', '上：总资产 · 下：回撤（相对历史最高净值，不是本金）')}
          tip={chartTips.equityEventCurve}
          option={buildPortfolioEventChartOption(metrics, t)}
          height={380}
        />
      </ReportBlock>

      <ReportBlock
        title={t('ui.strategy.report.capital.sec_quality', '交易质量')}
        tip={sectionTips.tradeQuality}
      >
        <MetricGrid>
          <MetricCard
            title={t('ui.strategy.report.capital.total_trades', '总交易次数')}
            titleTip={metricTips.totalTrades}
            value={metrics.totalTrades.toLocaleString()}
            hint={t('ui.strategy.report.capital.buy_sell_hint', '买入 {buy} / 卖出 {sell}', { buy: metrics.buyTrades, sell: metrics.sellTrades })}
          />
          <MetricCard
            title={t('ui.strategy.report.capital.win_rate', '胜率')}
            titleTip={metricTips.winRate}
            value={`${metrics.winRatePct}%`}
            hint={t('ui.strategy.report.capital.win_loss_hint', '盈利 {win} / 亏损 {loss}', { win: metrics.winTrades, loss: metrics.lossTrades })}
          />
          <MetricCard
            title={t('ui.strategy.report.capital.total_profit', '总盈亏金额')}
            titleTip={metricTips.totalProfit}
            value={formatReportMoney(metrics.totalProfit)}
          />
          <MetricCard
            title={t('ui.strategy.report.capital.avg_pnl', '单笔平均盈亏')}
            titleTip={metricTips.avgPnlPerTrade}
            value={formatReportMoney(metrics.avgPnlPerTrade)}
          />
        </MetricGrid>
      </ReportBlock>

      <ReportBlock
        title={t('ui.strategy.report.sec_skips', '成交跳过统计')}
        tip={sectionTips.executionSkips}
      >
        {executionSkipsAvail ? (
          <ExecutionSkipCards
            metrics={metrics}
            tips={metricTips}
            includeParticipation
          />
        ) : <ReportUnavailableHint />}
      </ReportBlock>

      <ReportBlock
        title={t('ui.strategy.report.capital.sec_util', '仓位与资金利用率')}
        tip={sectionTips.utilization}
      >
        <MetricGrid>
          <MetricCard
            title={t('ui.strategy.report.capital.avg_positions', '平均持仓数')}
            titleTip={metricTips.avgOpenPositions}
            value={`${metrics.avgOpenPositions} / ${metrics.peakPositions}`}
          />
          <MetricCard
            title={t('ui.strategy.report.capital.full_exposure', '满仓天数占比')}
            titleTip={metricTips.fullExposureDaysRatio}
            value={`${metrics.fullExposureDaysRatio}%`}
          />
          <MetricCard
            title={t('ui.strategy.report.capital.avg_cash', '平均现金占比')}
            titleTip={metricTips.avgCashRatio}
            value={`${metrics.avgCashRatio}%`}
          />
          <MetricCard
            title={t('ui.strategy.report.capital.avg_util', '平均资金利用率')}
            titleTip={metricTips.capitalUtilization}
            value={`${metrics.capitalUtilizationRatio}%`}
          />
          <MetricCard
            title={t('ui.strategy.report.capital.peak_util', '最高资金利用率')}
            titleTip={metricTips.peakCapitalUtilization}
            value={`${metrics.peakCapitalUtilizationRatio}%`}
          />
        </MetricGrid>
      </ReportBlock>

      <ReportBlock
        title={t('ui.strategy.report.capital.sec_risk', '风险结构')}
        tip={sectionTips.risk}
      >
        <MetricGrid>
          <MetricCard
            title={t('ui.strategy.report.capital.max_dd', '最大回撤')}
            titleTip={metricTips.maxDrawdown}
            value={`${metrics.maxDrawdownPct}%`}
          />
          <MetricCard
            title={t('ui.strategy.report.capital.max_dd_days', '最大回撤持续天数')}
            titleTip={metricTips.maxDrawdownDuration}
            value={t('ui.strategy.report.fmt.days', '{n} 天', { n: metrics.maxDrawdownDurationDays })}
          />
          <MetricCard
            title={t('ui.strategy.report.capital.max_loss_streak', '最长连续亏损')}
            titleTip={metricTips.maxLossStreak}
            value={t('ui.strategy.report.fmt.streak', '{n} 笔', { n: metrics.maxLossStreak })}
          />
          <MetricCard
            title={t('ui.strategy.report.capital.worst3', 'Top3 最低盈亏')}
            titleTip={metricTips.worstTradePnls}
            value={metrics.worstTradePnls.map((value) => formatReportMoney(value)).join(' / ')}
          />
        </MetricGrid>
      </ReportBlock>

      <ReportBlock
        title={t('ui.strategy.report.capital.sec_conc', '股票集中度')}
        tip={sectionTips.concentration}
      >
        <MetricGrid>
          <MetricCard
            title={t('ui.strategy.report.capital.stock_count', '触发股票数')}
            titleTip={metricTips.stockCount}
            value={metrics.stockCount.toLocaleString()}
          />
          <MetricCard
            title={t('ui.strategy.report.capital.avg_trades_stock', '每股平均交易次数')}
            titleTip={metricTips.avgTradesPerStock}
            value={metrics.avgTradesPerStock.toFixed(2)}
          />
          <MetricCard
            title={t('ui.strategy.report.capital.top5', '前 5 股票收益贡献占比')}
            titleTip={metricTips.top5ContributionRatio}
            value={t('ui.strategy.report.capital.top5_val', '{pct}%（共 {n} 股）', { pct: metrics.top5ContributionRatio, n: metrics.stockCount.toLocaleString() })}
          />
          <MetricCard
            title={t('ui.strategy.report.capital.pnl_cv', '股票收益离散系数（CV）')}
            titleTip={metricTips.stockPnlCv}
            value={metrics.stockPnlCv}
          />
        </MetricGrid>
      </ReportBlock>

      <OpenAtEndBlock book={metrics.openAtEnd} kind="portfolio" t={t} />
    </div>
  );
}

export default CapitalAllocationReport;
