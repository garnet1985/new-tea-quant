import React, { useCallback, useMemo, useState } from 'react';
import ReactECharts from 'echarts-for-react';
import { Button, Dialog, useGridApiRef } from 'ui';
import ReportStockSampleGrid from '../reportStockSampleGrid';
import ReportBlock from 'ntq-ui/reportBlock';
import { resolveMarketPnlPalette } from 'styles/marketPnlColors';
import { buildCapitalChartTips } from '../reportMetricTips';
import ReportUnavailableHint from '../reportUnavailableHint';
import { formatReportMoney } from '../lib/formatReportMoney';
import { formatReportChartDateLabel } from '../lib/reportDateFormat';
import { stockCodeColumn, stockNameColumn } from '../lib/reportStockColumns';
import { stockNavRowsFromGrid } from 'service/stockNav';
import {
  buildPortfolioTradeOverviewChartOption,
  buildTradeLifecycleTableRows,
} from '../lib/portfolioTradeLifecycle';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import './style.scss';

function outcomeColor(row, palette) {
  if (row.open) return undefined;
  return row.outcome === 'loss' ? palette.loss : palette.profit;
}

function emptyLastComparator(a, b) {
  const aEmpty = a == null || a === '';
  const bEmpty = b == null || b === '';
  if (aEmpty && bEmpty) return 0;
  if (aEmpty) return 1;
  if (bEmpty) return -1;
  if (typeof a === 'number' && typeof b === 'number') return a - b;
  return String(a).localeCompare(String(b));
}

function TradeChartOpenButton({ onClick, disabled = false, t }) {
  const label = t('ui.strategy.report.trade.open_chart', '打开逐笔事件图');
  return (
    <Button
      variant="glass"
      icon="monitoring"
      disabled={disabled}
      aria-label={label}
      tooltip={label}
      className="ntq-report-trade-chart-btn"
      data-ntq-help="strategy-report-portfolio-chart"
      onClick={onClick}
    />
  );
}

/**
 * 逐笔投资表；主报告可打开整表事件图（对比窗不显示入口）。
 * 股票列复用机会盘点 / 价格回测的代码链接 + 名称。
 */
function PortfolioTradeLifecycleTable({
  metrics,
  showChartAction = true,
  onStockSelect,
  stockLinkEnabled = false,
}) {
  const { t } = useLocaleMessages('ui.strategy.');
  const chartTips = useMemo(() => buildCapitalChartTips(t), [t]);
  const openLabel = t('ui.strategy.report.trade.open', '未平仓');
  const [search, setSearch] = useState('');
  const [chartOpen, setChartOpen] = useState(false);
  const [openOnly, setOpenOnly] = useState(false);
  const gridApiRef = useGridApiRef();

  const palette = useMemo(
    () => resolveMarketPnlPalette(metrics?.pnlColorRule || metrics?.pnl_color_rule),
    [metrics],
  );

  const rows = useMemo(
    () => buildTradeLifecycleTableRows(metrics?.tradeEvents).map((row) => ({
      ...row,
      stockCode: row.entityId || '',
    })),
    [metrics?.tradeEvents],
  );

  const filteredRows = useMemo(() => {
    const q = String(search || '').trim().toLowerCase();
    return rows.filter((row) => {
      if (openOnly && !row.open) return false;
      if (!q) return true;
      const name = String(row.stockName || '').toLowerCase();
      const code = String(row.entityId || '').toLowerCase();
      return name.includes(q) || code.includes(q);
    });
  }, [openOnly, rows, search]);

  const handleStockSelect = useCallback((row) => {
    if (typeof onStockSelect !== 'function') return;
    onStockSelect(row, stockNavRowsFromGrid(gridApiRef, filteredRows));
  }, [filteredRows, gridApiRef, onStockSelect]);

  const overviewOption = useMemo(() => {
    if (!chartOpen || !metrics) return null;
    return buildPortfolioTradeOverviewChartOption(metrics, t);
  }, [chartOpen, metrics, t]);

  const columns = useMemo(() => [
    stockCodeColumn({ onStockSelect: handleStockSelect, stockLinkEnabled, t }),
    stockNameColumn(t),
    {
      field: 'startDate',
      headerName: t('ui.strategy.report.trade.col_buy', '买入时间'),
      width: 112,
      valueFormatter: (params) => formatReportChartDateLabel(params.value) || '—',
    },
    {
      field: 'endDate',
      headerName: t('ui.strategy.report.trade.col_sell', '卖出时间'),
      width: 112,
      valueGetter: (params) => params.row.endDate || '',
      sortComparator: emptyLastComparator,
      renderCell: (params) => {
        if (params.row.open || !params.row.endDate) {
          return <span className="ntq-report-trade-cell ntq-muted">{openLabel}</span>;
        }
        return (
          <span className="ntq-report-trade-cell">
            {formatReportChartDateLabel(params.row.endDate)}
          </span>
        );
      },
    },
    {
      field: 'holdingDays',
      headerName: t('ui.strategy.report.trade.col_hold', '持有天数'),
      width: 96,
      sortComparator: emptyLastComparator,
      renderCell: (params) => {
        const days = params.row.holdingDays;
        // null/undefined 不能走 Number()：Number(null)===0，会拼出「null天」
        if (days == null || !Number.isFinite(Number(days))) {
          return <span className="ntq-report-trade-cell ntq-muted">—</span>;
        }
        return (
          <span className="ntq-report-trade-cell">
            {t('ui.strategy.report.trade.days_unit', '{n}天', { n: days })}
          </span>
        );
      },
    },
    {
      field: 'cost',
      headerName: t('ui.strategy.report.trade.col_cost', '投资'),
      width: 148,
      valueGetter: (params) => {
        const n = Number(params.row.cost);
        return Number.isFinite(n) ? n : null;
      },
      sortComparator: emptyLastComparator,
      renderCell: (params) => {
        const shares = Number(params.row.shares);
        const cost = params.row.cost;
        const costText = Number.isFinite(Number(cost)) ? formatReportMoney(cost) : '—';
        const shareText = Number.isFinite(shares)
          ? t('ui.strategy.report.trade.shares', '{n}股', { n: shares.toLocaleString() })
          : t('ui.strategy.report.trade.shares_na', '—股');
        return (
          <span className="ntq-report-trade-cell">
            {costText}
            <span className="ntq-muted">
              {t('ui.strategy.report.trade.shares_wrap', ' （{text}）', { text: shareText })}
            </span>
          </span>
        );
      },
    },
    {
      field: 'buyPrice',
      headerName: t('ui.strategy.report.trade.col_buy_price', '买入价'),
      width: 92,
      valueFormatter: (params) => (
        Number.isFinite(Number(params.value)) ? formatReportMoney(params.value) : '—'
      ),
    },
    {
      field: 'returnPct',
      headerName: 'ROI',
      width: 96,
      sortComparator: emptyLastComparator,
      renderCell: (params) => {
        if (params.row.open) {
          return <span className="ntq-report-trade-cell ntq-muted">{openLabel}</span>;
        }
        const pct = Number(params.row.returnPct);
        if (!Number.isFinite(pct)) {
          return <span className="ntq-report-trade-cell ntq-muted">—</span>;
        }
        const color = outcomeColor(params.row, palette);
        return (
          <span className="ntq-report-trade-cell ntq-report-trade-cell--emph" style={{ color }}>
            {`${pct >= 0 ? '+' : ''}${pct.toFixed(2)}%`}
          </span>
        );
      },
    },
    {
      field: 'profit',
      headerName: t('ui.strategy.report.trade.col_pnl', '盈亏'),
      width: 112,
      sortComparator: emptyLastComparator,
      renderCell: (params) => {
        if (params.row.open) {
          return <span className="ntq-report-trade-cell ntq-muted">{openLabel}</span>;
        }
        const profit = Number(params.row.profit);
        if (!Number.isFinite(profit)) {
          return <span className="ntq-report-trade-cell ntq-muted">—</span>;
        }
        const color = outcomeColor(params.row, palette);
        return (
          <span className="ntq-report-trade-cell ntq-report-trade-cell--emph" style={{ color }}>
            {`${profit >= 0 ? '+' : ''}${formatReportMoney(profit)}`}
          </span>
        );
      },
    },
  ], [handleStockSelect, openLabel, palette, stockLinkEnabled, t]);

  const openOnlyButton = (
    <Button
      variant={openOnly ? 'primary' : 'glass'}
      onClick={() => setOpenOnly((on) => !on)}
    >
      {t('ui.strategy.report.trade.only_open', '只看未平仓')}
    </Button>
  );
  const chartAction = (
    <span className="ntq-report-trade-actions">
      {openOnlyButton}
      {showChartAction ? (
        <TradeChartOpenButton
          t={t}
          disabled={!rows.length}
          onClick={() => setChartOpen(true)}
        />
      ) : null}
    </span>
  );

  const chartDialog = showChartAction ? (
    <Dialog
      open={chartOpen}
      onClose={() => setChartOpen(false)}
      fullScreen
      className="ntq-report-trade-overview-dialog"
      title={(
        <span className="ntq-report-dialog-title">
          <span className="ntq-report-dialog-title__main">
            {t('ui.strategy.report.trade.chart_title', '逐笔投资事件图')}
            <span className="ntq-report-dialog-title__sub ntq-muted">
              {t(
                'ui.strategy.report.trade.chart_sub',
                '净值曲线 · 仅标开仓起点（同日合并 · 赚红亏绿 · 按金额分三档大小）',
              )}
            </span>
          </span>
          <Button
            variant="ghost"
            icon="close"
            aria-label={t('ui.strategy.report.close', '关闭')}
            onClick={() => setChartOpen(false)}
          />
        </span>
      )}
    >
      <p className="ntq-caption ntq-muted">
        {t(
          'ui.strategy.report.trade.chart_help',
          '与表格同源。同日多笔开仓合并为一点：总盈亏金额为正红、为负绿；点大小按 |金额| 分小/中/大。悬停看当日明细。底部滑条缩放。',
        )}
      </p>
      {overviewOption ? (
        <ReactECharts
          option={overviewOption}
          style={{ height: 'min(72vh, 640px)', width: '100%' }}
          notMerge
          lazyUpdate
        />
      ) : (
        <p className="ntq-muted">
          {t('ui.strategy.report.trade.chart_empty', '暂无曲线或成交数据，无法绘制事件图。')}
        </p>
      )}
    </Dialog>
  ) : null;

  const blockTitle = t('ui.strategy.report.trade.title', '逐笔投资');

  if (!rows.length) {
    return (
      <>
        <ReportBlock
          title={blockTitle}
          tip={chartTips.tradeLifecycle}
          action={chartAction}
        >
          <div className="ntq-report-trade-empty">
            <ReportUnavailableHint
              message={t('ui.strategy.report.trade.no_fills', '暂无成交记录')}
            />
          </div>
        </ReportBlock>
        {chartDialog}
      </>
    );
  }

  return (
    <>
      <ReportStockSampleGrid
        title={blockTitle}
        tip={chartTips.tradeLifecycle}
        headerAction={chartAction}
        searchValue={search}
        onSearchChange={setSearch}
        rows={filteredRows}
        columns={columns}
        apiRef={gridApiRef}
        gridHeight={360}
        defaultPageSize={10}
        initialSortModel={[{ field: 'startDate', sort: 'desc' }]}
      />
      {chartDialog}
    </>
  );
}

export default PortfolioTradeLifecycleTable;
