import React, { useCallback, useEffect, useMemo, useState } from 'react';
import ReactECharts from 'echarts-for-react';
import { Button, Dialog, Loading, Select, Tabs, Tag } from 'ui';
import { showToast } from 'ui/message/toast';
import {
  buildMarketChartOptionFromStockPayload,
} from 'containers/marketChart';
import { fetchDashboardChart } from 'api/dashboardApi';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import {
  attachDashboardHover,
  prepareDashboardChartPayload,
} from './dashboardChartHover';
import { stockNavIndex } from 'service/stockNav';
import './dashboardPage.scss';

function DashboardChartDialog({
  open,
  stock,
  navRows = [],
  onSelectStock,
  indicatorOptions,
  maxIndicators,
  onClose,
}) {
  const { t } = useLocaleMessages('ui.dashboard.');
  const { t: tChart } = useLocaleMessages('ui.chart.');
  const [term, setTerm] = useState('daily');
  const [indicators, setIndicators] = useState([]);
  const [payload, setPayload] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const stockId = stock?.id || '';
  const stockName = stock?.name || stockId;
  const navIndex = stockNavIndex(navRows, stockId, (row) => row?.id);
  const canPrevStock = navIndex > 0 && typeof onSelectStock === 'function';
  const canNextStock = navIndex >= 0
    && navIndex < navRows.length - 1
    && typeof onSelectStock === 'function';

  useEffect(() => {
    if (!open) return;
    setTerm('daily');
    setIndicators([]);
  }, [open]);

  useEffect(() => {
    if (!open) return;
    setPayload(null);
    setError('');
  }, [open, stockId]);

  const load = useCallback(async () => {
    if (!open || !stockId) return;
    setLoading(true);
    setError('');
    try {
      const next = await fetchDashboardChart(stockId, { term, indicators });
      setPayload(next);
    } catch (err) {
      setPayload(null);
      setError(err?.message || t('ui.dashboard.chart.load_failed', '加载 K 线失败'));
    } finally {
      setLoading(false);
    }
  }, [open, stockId, term, indicators, t]);

  useEffect(() => {
    load();
  }, [load]);

  const periods = Array.isArray(payload?.periods) ? payload.periods : [];
  const tabItems = periods.map((row) => ({
    id: row.term,
    label: row.label || row.term,
    content: null,
  }));

  const chartOption = useMemo(() => {
    const prepared = prepareDashboardChartPayload(payload, t);
    const option = buildMarketChartOptionFromStockPayload(prepared, { t: tChart });
    return attachDashboardHover(option, payload, t, tChart);
  }, [payload, t, tChart]);
  const hasChart = Boolean(chartOption && Object.keys(chartOption).length);

  const indicatorLabel = (key) => {
    const hit = (indicatorOptions || []).find((row) => row.key === key);
    return hit?.label || key;
  };

  const onAddIndicator = (event) => {
    const key = String(event?.target?.value || '').trim();
    if (!key || indicators.includes(key)) return;
    if (indicators.length >= maxIndicators) {
      showToast({
        status: 'error',
        content: t('ui.dashboard.chart.indicator_limit', '指标最多 {n} 个', { n: maxIndicators }),
      });
      return;
    }
    setIndicators((current) => (current.includes(key) ? current : [...current, key]));
  };

  const onRemoveIndicator = (key) => {
    setIndicators((current) => current.filter((item) => item !== key));
  };

  return (
    <Dialog
      open={Boolean(open && stock)}
      onClose={onClose}
      fullScreen
      className="ntq-dashboard-chart-dialog"
      title={(
        <span className="ntq-dashboard-chart-title">
          <span>
            {stockId}
            {stockName && stockName !== stockId ? ` · ${stockName}` : ''}
          </span>
          <span className="ntq-dashboard-chart-title__actions">
            <Button
              className="ntq-dashboard-chart-title__prev"
              variant="glass"
              icon="chevronRight"
              disabled={!canPrevStock}
              onClick={() => onSelectStock(navRows[navIndex - 1])}
            >
              {t('ui.dashboard.chart.prev_stock', '上一个股票')}
            </Button>
            <Button
              variant="glass"
              icon="chevronRight"
              iconPlacement="end"
              disabled={!canNextStock}
              onClick={() => onSelectStock(navRows[navIndex + 1])}
            >
              {t('ui.dashboard.chart.next_stock', '下一个股票')}
            </Button>
            <Button
              variant="ghost"
              icon="close"
              aria-label={t('ui.dashboard.chart.close', '关闭')}
              onClick={onClose}
            />
          </span>
        </span>
      )}
    >
      <div className="ntq-dashboard-chart-toolbar">
        {tabItems.length ? (
          <Tabs
            variant="top"
            items={tabItems}
            value={term}
            onChange={setTerm}
          />
        ) : null}
        <Select
          label={t('ui.dashboard.chart.indicators', '指标')}
          labelPlacement="none"
          value=""
          onChange={onAddIndicator}
          options={(indicatorOptions || []).map((row) => ({
            value: row.key,
            label: row.label,
            disabled: indicators.includes(row.key),
          }))}
          placeholder={t('ui.dashboard.chart.indicators_ph', '选择指标')}
          maxWidth={false}
        />
        {indicators.length ? (
          <div className="ntq-dashboard-chart-tags">
            {indicators.map((key) => (
              <Tag
                key={key}
                status="info"
                onDelete={() => onRemoveIndicator(key)}
              >
                {indicatorLabel(key)}
              </Tag>
            ))}
          </div>
        ) : null}
      </div>
      <p className="ntq-muted ntq-dashboard-chart-hint">
        {t('ui.dashboard.chart.hint', '主图：K线（前复权） · 成交量 · 淡紫虚线是财报披露日')}
      </p>
      {loading ? (
        <Loading variant="inline" message={t('ui.dashboard.chart.loading', '正在加载 K 线…')} />
      ) : null}
      {error ? <p className="ntq-dashboard-chart-error">{error}</p> : null}
      <div className="ntq-dashboard-chart-canvas">
        {hasChart ? (
          <ReactECharts
            option={chartOption}
            style={{ height: '100%', width: '100%' }}
            notMerge
            lazyUpdate
          />
        ) : (
          !loading && !error ? (
            <p className="ntq-muted">{t('ui.dashboard.chart.empty', '暂无 K 线数据')}</p>
          ) : null
        )}
      </div>
    </Dialog>
  );
}

export default DashboardChartDialog;
