import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import ReactECharts from 'echarts-for-react';
import { Loading } from 'ui';
import { Button, Dialog } from 'ui';
import './style.scss';
import { fetchStrategyStockDetail } from 'api/strategyApi';
import BacktestPeriodBanner from '../backtestPeriodBanner';
import {
  buildMarketChartOptionFromStockPayload,
  FinancePitCard,
  pickFinanceSnapshot,
  resolveAxisPointerDate,
  stockKlinePayloadToMarketChartModel,
} from 'containers/marketChart';
import {
  buildStockKlineCacheKey,
  findStockKlineCacheByStock,
  getStockKlineMemoryCache,
  setStockKlineMemoryCache,
} from '../lib/stockKlineMemoryCache';
import { normalizeEnumMetricsFromSummary } from '../reportMetrics/strategyReportMetricsNormalize';
import StockEnumDetailReport from '../stockEnumDetailReport';
import { stockNavIndex } from 'service/stockNav';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import { pickFirstEventMarker } from './pickFirstEventMarker';

/**
 * 逐股 K 线审阅：全屏弹窗，尽量占满视口以便看清主图 / 附图。
 */
function ReportStockDetailView({
  open,
  strategyName,
  versionId,
  stock,
  navRows = [],
  onSelectStock,
  initialStep = 'enum',
  stepStatus = {},
  onClose,
}) {
  const { t } = useLocaleMessages('ui.strategy.');
  const { t: tChart } = useLocaleMessages('ui.chart.');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [payload, setPayload] = useState(null);
  /** 财报 PIT：仅十字线悬停时填数；未悬停方块常驻显示 — */
  const [pointerAsOf, setPointerAsOf] = useState('');
  const zoomEndDateRef = useRef('');
  const chartRef = useRef(null);
  const payloadRef = useRef(null);
  const hoverGoalLevelsRef = useRef(null);
  const highlightGroupIdRef = useRef(null);
  const syncRafRef = useRef(null);
  const clearHighlightTimerRef = useRef(null);

  const stockCode = stock?.stockCode || '';
  const stockName = stock?.stockName || stockCode;
  const navIndex = stockNavIndex(navRows, stockCode);
  const canPrevStock = navIndex > 0 && typeof onSelectStock === 'function';
  const canNextStock = navIndex >= 0
    && navIndex < navRows.length - 1
    && typeof onSelectStock === 'function';
  const activeLayer = initialStep;

  const layerEnabled = useCallback((key) => stepStatus?.[key] === 'done', [stepStatus]);

  const loadDetail = useCallback(async (stepKey) => {
    if (!strategyName || !versionId || !stockCode) return;
    if (!layerEnabled(stepKey)) return;

    setLoading(true);
    setError('');

    try {
      const json = await fetchStrategyStockDetail(strategyName, stepKey, versionId, stockCode);
      const bp = json?.backtest_period || {};
      const params = json?.kline_params || {};
      const cacheKey = buildStockKlineCacheKey({
        strategyName,
        versionId,
        stockId: stockCode,
        term: params.term,
        startDate: bp.start_date,
        endDate: bp.end_date,
      });

      let candles = json?.candles;
      let indicatorSeries = json?.indicator_series;
      let backtestPeriod = bp;
      let klineParams = params;
      const markers = json?.markers;
      const apiHasIndicators = Array.isArray(json?.indicator_series)
        && json.indicator_series.length > 0;
      let cached = getStockKlineMemoryCache(cacheKey);
      if (!cached?.candles?.length) {
        cached = findStockKlineCacheByStock({
          strategyName,
          versionId,
          stockId: stockCode,
        });
      }
      if (Array.isArray(json?.candles) && json.candles.length > 0) {
        candles = json.candles;
        setStockKlineMemoryCache(cacheKey, {
          candles,
          indicator_series: indicatorSeries,
          backtest_period: bp,
          kline_params: params,
        });
      } else if (cached && Array.isArray(cached.candles) && cached.candles.length > 0) {
        candles = cached.candles;
        // 指标配置常变：优先用接口最新 series，避免缓存里旧 bbands 等盖住新指标
        if (!apiHasIndicators) {
          indicatorSeries = cached.indicator_series || indicatorSeries;
        }
        backtestPeriod = cached.backtest_period || backtestPeriod;
        klineParams = cached.kline_params || klineParams;
      }

      setPayload({
        ...json,
        backtest_period: backtestPeriod,
        kline_params: klineParams,
        candles: candles || [],
        indicator_series: indicatorSeries || [],
        markers: markers || [],
      });
      if (!json?.detail_available && json?.message && !(candles && candles.length > 0)) {
        setError(json.message);
      }
    } catch (e) {
      setPayload(null);
      setError(e?.message || t('ui.strategy.report.detail.load_fail', '加载单股详情失败'));
    } finally {
      setLoading(false);
    }
  }, [layerEnabled, stockCode, strategyName, versionId, t]);

  useEffect(() => {
    if (!open) return;
    if (!layerEnabled(activeLayer)) return;
    loadDetail(activeLayer);
  }, [open, activeLayer, loadDetail, layerEnabled]);

  useEffect(() => {
    if (!open) {
      setPayload(null);
      setPointerAsOf('');
      hoverGoalLevelsRef.current = null;
      highlightGroupIdRef.current = null;
      if (clearHighlightTimerRef.current) {
        clearTimeout(clearHighlightTimerRef.current);
        clearHighlightTimerRef.current = null;
      }
    }
  }, [open]);

  const firstEventFocus = useMemo(
    () => pickFirstEventMarker(payload?.markers),
    [payload],
  );

  useEffect(() => {
    setPointerAsOf('');
    hoverGoalLevelsRef.current = null;
    if (clearHighlightTimerRef.current) {
      clearTimeout(clearHighlightTimerRef.current);
      clearHighlightTimerRef.current = null;
    }
    const dates = (payload?.candles || [])
      .map((c) => String(c?.date || '').trim())
      .filter(Boolean);
    const focusDate = firstEventFocus?.date || '';
    const focusGid = firstEventFocus?.groupId || null;
    highlightGroupIdRef.current = focusGid;
    // 有首个 event 时视窗落在该日附近；否则仍落在序列末段
    zoomEndDateRef.current = focusDate || (dates.length ? dates[dates.length - 1] : '');
  }, [payload, firstEventFocus]);

  useEffect(() => {
    payloadRef.current = payload;
  }, [payload]);

  useEffect(() => () => {
    if (syncRafRef.current != null) cancelAnimationFrame(syncRafRef.current);
    if (clearHighlightTimerRef.current) clearTimeout(clearHighlightTimerRef.current);
  }, []);

  const buyLevelsByDate = useMemo(() => {
    const map = new Map();
    (payload?.markers || []).forEach((m) => {
      if (String(m?.type || '') !== 'buy') return;
      const date = String(m?.date || '').trim();
      const levels = m?.detail?.planned_levels;
      if (!date || !Array.isArray(levels) || !levels.length) return;
      map.set(date, levels);
    });
    return map;
  }, [payload]);

  // 基础 option 跟 payload + 首个 event focus；hover 叠加用 setOption 合并，避免 mousemove 中 notMerge 拆 series
  const chartOption = useMemo(
    () => buildMarketChartOptionFromStockPayload(
      payload
        ? {
          ...payload,
          zoomFocusDate: firstEventFocus?.date || undefined,
          highlightGroupId: firstEventFocus?.groupId || undefined,
        }
        : payload,
      { t: tChart },
    ),
    [payload, tChart, firstEventFocus],
  );

  const syncHoverOverlay = useCallback(() => {
    const instance = chartRef.current?.getEchartsInstance?.();
    if (!instance || instance.isDisposed?.() || !payloadRef.current) return;
    const nextOption = buildMarketChartOptionFromStockPayload({
      ...payloadRef.current,
      hoverGoalLevels: hoverGoalLevelsRef.current,
      highlightGroupId: highlightGroupIdRef.current,
    }, { t: tChart });
    const candle = (nextOption.series || []).find((row) => row?.type === 'candlestick');
    const series = [];
    if (candle) {
      series.push({
        name: candle.name || t('ui.strategy.report.detail.candle', 'K线'),
        type: 'candlestick',
        markLine: candle.markLine || { symbol: 'none', data: [] },
      });
    }
    (nextOption.series || []).forEach((row) => {
      if (row?.type !== 'scatter') return;
      series.push({
        name: row.name,
        type: 'scatter',
        symbolSize: row.symbolSize,
      });
    });
    try {
      instance.setOption({ series }, { lazyUpdate: true, silent: true });
    } catch (_err) {
      // mousemove 途中偶发；下一帧可再试
    }
  }, [t, tChart]);

  const scheduleHoverOverlaySync = useCallback(() => {
    if (syncRafRef.current != null) cancelAnimationFrame(syncRafRef.current);
    syncRafRef.current = requestAnimationFrame(() => {
      syncRafRef.current = null;
      syncHoverOverlay();
    });
  }, [syncHoverOverlay]);

  const setHighlightGroup = useCallback((groupId) => {
    const nextId = String(groupId || '').trim() || null;
    if (highlightGroupIdRef.current === nextId) return;
    highlightGroupIdRef.current = nextId;
    scheduleHoverOverlaySync();
  }, [scheduleHoverOverlaySync]);

  const chartModel = useMemo(
    () => stockKlinePayloadToMarketChartModel(payload, { t: tChart }),
    [payload, tChart],
  );

  const candleDates = useMemo(
    () => (payload?.candles || []).map((c) => String(c?.date || '').trim()).filter(Boolean),
    [payload],
  );

  const hasFinanceLayer = useMemo(() => {
    if ((chartModel?.financeEvents || []).length > 0) return true;
    return (payload?.chart_layers || []).some((l) => String(l?.role || '') === 'event_pins');
  }, [chartModel, payload]);

  const financeSnapshot = useMemo(() => {
    const events = chartModel?.financeEvents;
    if (!pointerAsOf || !events?.length) return null;
    return pickFinanceSnapshot(events, pointerAsOf);
  }, [chartModel, pointerAsOf]);

  const financeLive = Boolean(pointerAsOf && financeSnapshot);

  const resolveDateFromAxisEvent = useCallback((params) => (
    resolveAxisPointerDate(params, candleDates)
  ), [candleDates]);

  const resolveDateFromDataZoom = useCallback((params) => {
    const batch = Array.isArray(params?.batch) && params.batch.length
      ? params.batch[0]
      : params;
    if (!candleDates.length) return '';
    const n = candleDates.length;
    const endPct = Number(batch?.end);
    const pct = Number.isFinite(endPct) ? endPct : 100;
    const idx = Math.min(n - 1, Math.max(0, Math.round((pct / 100) * (n - 1))));
    return candleDates[idx] || '';
  }, [candleDates]);

  const chartEvents = useMemo(() => ({
    updateAxisPointer: (params) => {
      const d = resolveDateFromAxisEvent(params);
      if (!d) return;
      setPointerAsOf(d);
      const levels = buyLevelsByDate.get(d) || null;
      const prev = hoverGoalLevelsRef.current;
      const same = (prev == null && levels == null)
        || (Array.isArray(prev) && Array.isArray(levels)
          && prev.length === levels.length
          && prev.every((row, i) => row?.price === levels[i]?.price && row?.kind === levels[i]?.kind));
      if (!same) {
        hoverGoalLevelsRef.current = levels;
        scheduleHoverOverlaySync();
      }
    },
    mouseover: (params) => {
      if (params?.seriesType !== 'scatter') return;
      if (clearHighlightTimerRef.current) {
        clearTimeout(clearHighlightTimerRef.current);
        clearHighlightTimerRef.current = null;
      }
      const gid = String(params?.data?._markerMeta?.groupId || '').trim();
      setHighlightGroup(gid || null);
    },
    mouseout: (params) => {
      if (params?.seriesType !== 'scatter') return;
      // 多段止盈同 series 点间移动会先 out 再 over；延迟清除避免拆 series
      if (clearHighlightTimerRef.current) clearTimeout(clearHighlightTimerRef.current);
      clearHighlightTimerRef.current = setTimeout(() => {
        clearHighlightTimerRef.current = null;
        setHighlightGroup(null);
      }, 80);
    },
    datazoom: (params) => {
      const d = resolveDateFromDataZoom(params);
      if (d) zoomEndDateRef.current = d;
      setPointerAsOf('');
      hoverGoalLevelsRef.current = null;
      if (clearHighlightTimerRef.current) {
        clearTimeout(clearHighlightTimerRef.current);
        clearHighlightTimerRef.current = null;
      }
      setHighlightGroup(null);
    },
    globalout: () => {
      setPointerAsOf('');
      hoverGoalLevelsRef.current = null;
      if (clearHighlightTimerRef.current) {
        clearTimeout(clearHighlightTimerRef.current);
        clearHighlightTimerRef.current = null;
      }
      setHighlightGroup(null);
    },
  }), [
    buyLevelsByDate,
    resolveDateFromAxisEvent,
    resolveDateFromDataZoom,
    scheduleHoverOverlaySync,
    setHighlightGroup,
  ]);

  const layerHints = useMemo(() => {
    const layers = payload?.chart_layers || [];
    if (!layers.length) return '';
    return layers.map((l) => l.label || l.role).filter(Boolean).join(' · ');
  }, [payload]);

  const periodSlot = useMemo(() => {
    if (!payload?.backtest_period) return null;
    return { backtest_period: payload.backtest_period };
  }, [payload]);

  const enumMetrics = useMemo(() => {
    if (activeLayer !== 'enum' || !payload?.report?.available) return null;
    const raw = payload?.report?.enumMetrics;
    if (!raw || typeof raw !== 'object') return null;
    return normalizeEnumMetricsFromSummary({ enumMetrics: raw });
  }, [activeLayer, payload]);

  const subPanelSummary = (() => {
    const panels = new Set(
      (payload?.indicator_series || [])
        .map((s) => s?.panel)
        .filter((p) => p && p !== 'overlay'),
    );
    const names = [];
    if (panels.has('macd')) names.push('MACD');
    if (panels.has('oscillator')) names.push(t('ui.strategy.report.detail.osc', '振荡指标'));
    if ([...panels].some((p) => p !== 'macd' && p !== 'oscillator' && p !== 'volume')) {
      names.push(t('ui.strategy.report.detail.other_panel', '其它副图'));
    }
    return names.join(' / ');
  })();

  const hasVolume = (payload?.candles || []).some(
    (c) => c?.volume != null && Number.isFinite(Number(c.volume)),
  );

  const hasChart = Object.keys(chartOption).length > 0;

  return (
    <Dialog
      open={Boolean(open && stock)}
      onClose={onClose}
      fullScreen
      className="ntq-report-stock-detail-dialog"
      title={(
        <span className="ntq-report-dialog-title">
          <span className="ntq-report-dialog-title__main">
            {stockCode}
            {stockName && stockName !== stockCode ? ` · ${stockName}` : ''}
            <span className="ntq-report-dialog-title__sub ntq-muted">{t('ui.strategy.report.detail.review', '逐股审阅')}</span>
          </span>
          <span className="ntq-report-dialog-title__actions">
            <Button
              className="ntq-report-dialog-title__prev"
              variant="glass"
              icon="chevronRight"
              disabled={!canPrevStock}
              onClick={() => onSelectStock(navRows[navIndex - 1])}
            >
              {t('ui.strategy.report.detail.prev_stock', '上一个股票')}
            </Button>
            <Button
              variant="glass"
              icon="chevronRight"
              iconPlacement="end"
              disabled={!canNextStock}
              onClick={() => onSelectStock(navRows[navIndex + 1])}
            >
              {t('ui.strategy.report.detail.next_stock', '下一个股票')}
            </Button>
            <Button variant="ghost" icon="close" aria-label={t('ui.strategy.report.close', '关闭')} onClick={onClose} />
          </span>
        </span>
      )}
    >
        <BacktestPeriodBanner slot={periodSlot} />
        {payload?.candles?.length ? (
          <div className="ntq-report-stock-detail__hints ntq-muted">
            <p>
              {t('ui.strategy.report.detail.main_k', '主图：K线（前复权）')}
              {hasVolume ? t('ui.strategy.report.detail.vol_suffix', ' · 成交量') : ''}
              {layerHints ? t('ui.strategy.report.detail.layer_suffix', ' · 分层：{layers}', { layers: layerHints }) : ''}
            </p>
            <p>
              {subPanelSummary ? t('ui.strategy.report.detail.sub_prefix', '副图：{summary} · ', { summary: subPanelSummary }) : ''}
              {t('ui.strategy.report.detail.zoom_hint', '拖动底部滑块缩放；Y 轴随可见区间自适应')}
            </p>
          </div>
        ) : null}

        {loading ? (
          <Loading variant="inline" message={t('ui.strategy.report.detail.loading', '正在加载 K 线与标注…')} className="is-block" />
        ) : (
          <>
            {error ? (
              <p className="ntq-report-stock-detail__error">{error}</p>
            ) : null}
            <div className="ntq-report-stock-detail__chart">
              {hasChart ? (
                <ReactECharts
                  ref={chartRef}
                  option={chartOption}
                  style={{ height: '100%', width: '100%' }}
                  notMerge
                  lazyUpdate
                  onEvents={chartEvents}
                />
              ) : (
                <p className="ntq-muted">{t('ui.strategy.report.detail.no_kline', '暂无 K 线数据')}</p>
              )}
            </div>
            {hasFinanceLayer ? (
              <FinancePitCard
                visible
                live={financeLive}
                pointerAsOf={pointerAsOf}
                snapshot={financeSnapshot}
              />
            ) : null}
            {hasChart && activeLayer === 'enum' ? (
              <p className="ntq-caption ntq-muted">
                {t(
                  'ui.strategy.report.detail.enum_marks',
                  '标注：青 pin 为机会触发日；淡紫虚竖线为财报公告日（详情见下方 PIT 卡）。',
                )}
              </p>
            ) : null}
            {hasChart && activeLayer === 'price' ? (
              <p className="ntq-caption ntq-muted">
                {t(
                  'ui.strategy.report.detail.price_marks',
                  '标注：青 pin 买入；中间止盈/止损/保护/动态分色；交易完成按盈亏红绿（随 market profile）；到期/回测结束为中性。十字线停在买入日时显示计划止盈/止损虚线；淡紫竖线为财报日。',
                )}
              </p>
            ) : null}
            {hasChart && activeLayer === 'portfolio' ? (
              <p className="ntq-caption ntq-muted">
                {t(
                  'ui.strategy.report.detail.portfolio_marks',
                  'K 线是前复权。青 pin 买入，卖出在 K 线上方。悬停标注成交价、成交股数和成本：成交价是投资模拟入账价，不是图上的复权价；成本是这笔买入花的钱（含费用），卖出点沿用同一笔。信号价来自机会盘点。',
                )}
              </p>
            ) : null}
          </>
        )}

        {activeLayer === 'enum' ? (
          <StockEnumDetailReport metrics={enumMetrics} />
        ) : payload?.report?.message ? (
          <div className="ntq-report-stock-detail__report-placeholder">
            <h3 className="ntq-report-stock-detail__report-title">{t('ui.strategy.report.detail.stock_report', '单股报告')}</h3>
            <p className="ntq-muted">{payload.report.message}</p>
          </div>
        ) : null}
    </Dialog>
  );
}

export default ReportStockDetailView;
