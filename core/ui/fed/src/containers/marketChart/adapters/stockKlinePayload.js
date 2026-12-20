import { formatMarketChartDateLabel, normalizeMarketChartDateToken } from '../dateFormat';
import {
  MARKET_MARKER_PIN_DOWN,
  MARKET_MARKER_PIN_OFFSET_DOWN,
  MARKET_MARKER_PIN_OFFSET_UP,
  MARKET_MARKER_PIN_SIZE,
  MARKET_MARKER_PIN_UP,
  marketMarkerPinStyle,
} from '../markers';
import { buildMarketChartOption } from '../buildMarketChartOption';
import {
  DEFAULT_MARKET_PNL_PALETTE,
  resolveMarketPnlPalette,
} from 'styles/marketPnlColors';

const MARKER_BELOW = MARKET_MARKER_PIN_UP;
const MARKER_ABOVE = MARKET_MARKER_PIN_DOWN;

function pinStyle(color, shadowRgb) {
  return marketMarkerPinStyle(color, shadowRgb);
}

/** @param {(key: string, fallback?: string, vars?: object) => string} [t] */
function chartT(t, key, fallback, vars) {
  if (typeof t === 'function') return t(key, fallback, vars);
  if (!vars || typeof vars !== 'object') return fallback;
  let text = String(fallback || '');
  Object.keys(vars).forEach((name) => {
    text = text.split(`{${name}}`).join(String(vars[name]));
  });
  return text;
}

/** 按 market profile 调色的图例定义。 */
function markerLegendDefs(palette, t) {
  const p = palette || DEFAULT_MARKET_PNL_PALETTE;
  const buyStyle = () => pinStyle(p.buy, p.shadow.buy);
  return {
    opportunity: {
      label: chartT(t, 'ui.chart.marker.opportunity', '机会'),
      symbol: MARKER_BELOW,
      y: 'low',
      symbolOffset: [0, MARKET_MARKER_PIN_OFFSET_UP],
      style: buyStyle,
    },
    buy: {
      label: chartT(t, 'ui.chart.marker.buy', '买入'),
      symbol: MARKER_BELOW,
      y: 'low',
      symbolOffset: [0, MARKET_MARKER_PIN_OFFSET_UP],
      style: buyStyle,
    },
    current_day: {
      label: chartT(t, 'ui.chart.marker.current_day', '当前日'),
      symbol: MARKER_BELOW,
      y: 'low',
      symbolOffset: [0, MARKET_MARKER_PIN_OFFSET_UP],
      style: () => pinStyle(p.neutral, p.shadow.neutral),
    },
    take_profit: {
      label: chartT(t, 'ui.chart.marker.take_profit', '止盈'),
      symbol: MARKER_ABOVE,
      y: 'high',
      symbolOffset: [0, MARKET_MARKER_PIN_OFFSET_DOWN],
      style: () => pinStyle(p.profit, p.shadow.profit),
    },
    dynamic_loss: {
      label: chartT(t, 'ui.chart.marker.dynamic_loss', '动态止损'),
      symbol: MARKER_ABOVE,
      y: 'high',
      symbolOffset: [0, MARKET_MARKER_PIN_OFFSET_DOWN],
      style: () => pinStyle(p.profitMuted, p.shadow.profitMuted),
    },
    stop_loss: {
      label: chartT(t, 'ui.chart.marker.stop_loss', '止损'),
      symbol: MARKER_ABOVE,
      y: 'high',
      symbolOffset: [0, MARKET_MARKER_PIN_OFFSET_DOWN],
      style: () => pinStyle(p.loss, p.shadow.loss),
    },
    protect_loss: {
      label: chartT(t, 'ui.chart.marker.protect_loss', '保护止损'),
      symbol: MARKER_ABOVE,
      y: 'high',
      symbolOffset: [0, MARKET_MARKER_PIN_OFFSET_DOWN],
      style: () => pinStyle(p.lossMuted, p.shadow.lossMuted),
    },
    exit_end: {
      label: chartT(t, 'ui.chart.marker.exit_end', '交易完成'),
      symbol: MARKER_ABOVE,
      y: 'high',
      symbolOffset: [0, MARKET_MARKER_PIN_OFFSET_DOWN],
      style: (item) => {
        const profit = item?.detail?.is_profit === true;
        return profit
          ? pinStyle(p.profit, p.shadow.profit)
          : pinStyle(p.loss, p.shadow.loss);
      },
    },
    expired: {
      label: chartT(t, 'ui.chart.marker.expired', '到期'),
      symbol: MARKER_ABOVE,
      y: 'high',
      symbolOffset: [0, MARKET_MARKER_PIN_OFFSET_DOWN],
      style: () => pinStyle(p.neutral, p.shadow.neutral),
    },
    simulate_end: {
      label: chartT(t, 'ui.chart.marker.simulate_end', '回测结束'),
      symbol: MARKER_ABOVE,
      y: 'high',
      symbolOffset: [0, MARKET_MARKER_PIN_OFFSET_DOWN],
      style: () => pinStyle(p.neutral, p.shadow.neutral),
    },
    period_end: {
      label: chartT(t, 'ui.chart.marker.period_end', '换仓清仓'),
      symbol: MARKER_ABOVE,
      y: 'high',
      symbolOffset: [0, MARKET_MARKER_PIN_OFFSET_DOWN],
      style: () => pinStyle(p.sell, p.shadow.sell),
    },
    sell: {
      label: chartT(t, 'ui.chart.marker.sell', '卖出'),
      symbol: MARKER_ABOVE,
      y: 'high',
      symbolOffset: [0, MARKET_MARKER_PIN_OFFSET_DOWN],
      style: () => pinStyle(p.sell, p.shadow.sell),
    },
  };
}

const MARKER_DETAIL_KEY_MAP = {
  investment_id: ['ui.chart.detail.investment_id', '投资 ID'],
  opportunity_id: ['ui.chart.detail.opportunity_id', '机会 ID'],
  trigger_date: ['ui.chart.detail.trigger_date', '触发日'],
  chart_close: ['ui.chart.detail.chart_close', '图上收盘价'],
  engine_trigger_price: ['ui.chart.detail.engine_trigger_price', '引擎记录价'],
  entry_date: ['ui.chart.detail.entry_date', '入场日'],
  entry_price: ['ui.chart.detail.entry_price', '入场价'],
  signal_price: ['ui.chart.detail.signal_price', '信号价'],
  fill_price: ['ui.chart.detail.fill_price', '成交价'],
  shares: ['ui.chart.detail.shares', '成交股数'],
  cost: ['ui.chart.detail.cost', '成本'],
  exit_date: ['ui.chart.detail.exit_date', '出场日'],
  exit_price: ['ui.chart.detail.exit_price', '出场价'],
  lifecycle: ['ui.chart.detail.lifecycle', '生命周期'],
  result: ['ui.chart.detail.result', '结果'],
  exit_reason: ['ui.chart.detail.exit_reason', '出场原因'],
  goal_name: ['ui.chart.detail.goal_name', '目标'],
  exit_ratio: ['ui.chart.detail.exit_ratio', '卖出比例'],
  roi: ['ui.chart.detail.roi', '收益率'],
  is_final: ['ui.chart.detail.is_final', '是否平仓'],
  is_profit: ['ui.chart.detail.is_profit', '是否盈利'],
};

/** pandas-ta 辅助列：方向/长短轨副本、加速因子、反转标记 — 不进图 */
function shouldSkipChartIndicatorSeries(row) {
  const blob = `${row?.key || ''}|${row?.label || ''}`.toLowerCase();
  if (/supertd|supertl|superts/.test(blob)) return true;
  if (/psaraf|(^|[^a-z])psarr([^a-z]|$)/.test(blob)) return true;
  return false;
}

const MARKER_DETAIL_ORDER = [
  'fill_price',
  'shares',
  'cost',
  'signal_price',
  'entry_price',
  'exit_price',
  'roi',
];

const MARKER_DETAIL_DATE_KEYS = new Set([
  'trigger_date',
  'entry_date',
  'exit_date',
]);

function fmtPrice(value) {
  const n = Number(value);
  if (!Number.isFinite(n)) return '—';
  return n.toFixed(2);
}

function uniqueDetailParts(values) {
  const out = [];
  values.forEach((value) => {
    if (value == null || value === '') return;
    const text = String(value).trim();
    if (text && !out.includes(text)) out.push(text);
  });
  return out;
}

function mergeMarkerDetail(base, extra) {
  const a = base && typeof base === 'object' ? { ...base } : {};
  const b = extra && typeof extra === 'object' ? extra : {};
  const names = uniqueDetailParts([a.goal_name, b.goal_name]);
  if (names.length) a.goal_name = names.join('、');
  const ra = Number(a.exit_ratio);
  const rb = Number(b.exit_ratio);
  if (Number.isFinite(ra) && ra > 0 && Number.isFinite(rb) && rb > 0) {
    a.exit_ratio = Math.min(1, ra + rb);
  } else if (!(Number.isFinite(ra) && ra > 0) && Number.isFinite(rb) && rb > 0) {
    a.exit_ratio = rb;
  }
  const rois = uniqueDetailParts([
    typeof a.roi === 'number' ? fmtPrice(a.roi) : a.roi,
    typeof b.roi === 'number' ? fmtPrice(b.roi) : b.roi,
  ]);
  if (rois.length) a.roi = rois.join('、');
  if (b.exit_price != null && b.exit_price !== '') a.exit_price = b.exit_price;
  const reasons = uniqueDetailParts([a.exit_reason, b.exit_reason]);
  if (reasons.length) a.exit_reason = reasons.join('、');
  return a;
}

/** 同日同类型只留一个点（两档同日止盈会叠在一起）。 */
function collapseOverlappingMarkers(markers) {
  const kept = new Map();
  const order = [];
  (markers || []).forEach((item) => {
    const type = String(item?.type || '').trim();
    const date = String(item?.date || '').trim();
    if (!type || !date) return;
    const lot = String(
      item?.detail?.investment_id || item?.detail?.opportunity_id || '',
    ).trim();
    const key = lot ? `${type}|${date}|${lot}` : `${type}|${date}`;
    if (!kept.has(key)) {
      const copy = {
        ...item,
        detail: item.detail && typeof item.detail === 'object' ? { ...item.detail } : {},
      };
      kept.set(key, copy);
      order.push(copy);
      return;
    }
    const existing = kept.get(key);
    existing.detail = mergeMarkerDetail(existing.detail, item.detail);
  });
  return order;
}

function formatMarkerDetailValue(key, value) {
  if (MARKER_DETAIL_DATE_KEYS.has(key)) {
    return formatMarketChartDateLabel(String(value));
  }
  if (key === 'shares') {
    const n = Number(value);
    if (!Number.isFinite(n)) return String(value);
    return String(Math.round(n));
  }
  if (key === 'exit_ratio') {
    const n = Number(value);
    if (!Number.isFinite(n)) return String(value);
    return `${(n * 100).toFixed(n * 100 % 1 === 0 ? 0 : 1)}%`;
  }
  if (typeof value === 'number') return fmtPrice(value);
  return String(value);
}

function formatMarkerTooltipHtml(marker, t) {
  const lines = [
    marker.label
    || marker.type
    || chartT(t, 'ui.chart.marker.fallback', '标记'),
  ];
  const detail = marker.detail && typeof marker.detail === 'object' ? marker.detail : {};
  const keys = Object.keys(detail).sort((a, b) => {
    const ia = MARKER_DETAIL_ORDER.indexOf(a);
    const ib = MARKER_DETAIL_ORDER.indexOf(b);
    const ra = ia === -1 ? MARKER_DETAIL_ORDER.length : ia;
    const rb = ib === -1 ? MARKER_DETAIL_ORDER.length : ib;
    return ra - rb;
  });
  keys.forEach((k) => {
    const v = detail[k];
    if (v == null || v === '') return;
    if (k === 'planned_levels') return;
    if (k === 'is_final' || k === 'is_profit') return;
    const mapped = MARKER_DETAIL_KEY_MAP[k];
    const label = mapped
      ? chartT(t, mapped[0], mapped[1])
      : k;
    lines.push(`${label}: ${formatMarkerDetailValue(k, v)}`);
  });
  if (marker.date) lines.unshift(formatMarketChartDateLabel(marker.date));
  return lines.filter(Boolean).join('<br/>');
}

function normalizeCandleRow(item) {
  const open = Number(item.open);
  const close = Number(item.close);
  let low = Number(item.low);
  let high = Number(item.high);
  if (![open, close, low, high].every(Number.isFinite)) return null;
  if (high < low) {
    const tmp = high;
    high = low;
    low = tmp;
  }
  const volumeRaw = item.volume;
  const volume = volumeRaw == null || volumeRaw === ''
    ? null
    : Number(volumeRaw);
  const preClose = Number(item.pre_close);
  const raw = item.raw && typeof item.raw === 'object' ? item.raw : null;
  const rawClose = raw ? Number(raw.close) : NaN;
  const rawPreClose = raw ? Number(raw.pre_close) : NaN;
  const useRawChange = Number.isFinite(rawClose) && Number.isFinite(rawPreClose);
  return {
    date: item.date,
    ohlc: [open, close, low, high],
    volume: Number.isFinite(volume) ? volume : null,
    preClose: Number.isFinite(preClose) ? preClose : null,
    // 涨跌幅必须同一套不复权价；前复权带加减项，不能拿来去除
    changeClose: useRawChange ? rawClose : close,
    changePreClose: useRawChange
      ? rawPreClose
      : (Number.isFinite(preClose) ? preClose : null),
  };
}

/** 相对昨收（没有则相对上一根同尺度收盘）的涨跌幅，小数，如 0.012 表示 +1.2%。 */
function barChangeRatio(close, preClose) {
  const base = Number(preClose);
  const px = Number(close);
  if (!Number.isFinite(base) || base === 0 || !Number.isFinite(px)) return null;
  return (px - base) / base;
}

/** 日期轴、K 线、指标必须同索引。 */
export function prepareAlignedChartRows(candles, indicatorSeries) {
  const dates = [];
  const candleData = [];
  const volumes = [];
  const changePct = [];
  const validIndexes = [];
  let prevClose = null;
  (candles || []).forEach((item, index) => {
    const row = normalizeCandleRow(item);
    if (!row) return;
    validIndexes.push(index);
    dates.push(row.date);
    candleData.push(row.ohlc);
    volumes.push(row.volume);
    changePct.push(barChangeRatio(
      row.changeClose,
      row.changePreClose != null ? row.changePreClose : prevClose,
    ));
    prevClose = row.changeClose;
  });
  const alignedIndicators = (indicatorSeries || []).map((row) => ({
    ...row,
    data: validIndexes.map((i) => {
      const values = Array.isArray(row.data) ? row.data : [];
      return i < values.length ? values[i] : null;
    }),
  }));
  return { dates, candleData, volumes, changePct, indicatorSeries: alignedIndicators };
}

function paneIdForIndicator(row) {
  const panel = String(row?.panel || 'overlay');
  if (panel === 'overlay') return 'price';
  if (panel === 'volume') return 'volume';
  if (panel === 'macd') {
    return row.pane_group || row.paneGroup || `macd:${row.key || 'macd'}`;
  }
  // oscillator / other sub-panes
  return row.pane_group || row.paneGroup || 'oscillator';
}

function mergeYAxis(into, from) {
  if (!from || typeof from !== 'object') return into;
  const next = { ...(into || {}) };
  if (from.min != null && next.min == null) next.min = from.min;
  if (from.max != null && next.max == null) next.max = from.max;
  if (from.scale != null && next.scale == null) next.scale = from.scale;
  return next;
}

function defaultYAxisForPane(paneId, sampleRows) {
  if (paneId === 'price' || paneId === 'volume') {
    return { scale: true };
  }
  let yAxis = { scale: true };
  (sampleRows || []).forEach((row) => {
    const conf = row.y_axis || row.yAxis;
    yAxis = mergeYAxis(yAxis, conf);
  });
  // 经典 0–100 振荡器：同 pane 内若无人声明，且全是 oscillator 无 macd，保持旧行为
  if (
    paneId === 'oscillator'
    && yAxis.min == null
    && yAxis.max == null
    && (sampleRows || []).every((row) => String(row.panel) === 'oscillator')
  ) {
    const wantsFixed = (sampleRows || []).some((row) => {
      const key = String(row.key || row.label || '').toLowerCase();
      return /^(rsi|stoch|mfi|cmo|uo|aroon)/.test(key);
    });
    if (wantsFixed || !(sampleRows || []).length) {
      yAxis.min = 0;
      yAxis.max = 100;
    }
  }
  return yAxis;
}

function heightRatiosForPanes(paneIds) {
  const ratios = new Map();
  const subs = paneIds.filter((id) => id !== 'price');
  if (subs.length === 0) {
    ratios.set('price', 0.78);
    return ratios;
  }
  // 主图至少 4× 附图，再抬高约 30% → 约 5.2×；附图等高均分
  const mainToSub = 4 * 1.3;
  const priceRatio = mainToSub / (mainToSub + subs.length);
  const subEach = 1 / (mainToSub + subs.length);
  ratios.set('price', priceRatio);
  subs.forEach((id) => ratios.set(id, subEach));
  return ratios;
}

function titleForPane(paneId, rows, t) {
  const id = String(paneId || '');
  if (id === 'price') return '';
  if (id === 'volume') return chartT(t, 'ui.chart.pane.volume', '成交量');
  if (id.startsWith('macd')) return 'MACD';
  if (id === 'osc:bbp') return 'BB %B';
  if (id === 'osc:bbb') return chartT(t, 'ui.chart.pane.bb_bandwidth', 'BB 带宽');
  if (id.startsWith('volind:')) return id.slice('volind:'.length).toUpperCase();
  if (id.startsWith('osc:')) return id.slice('osc:'.length).toUpperCase();
  const labels = [...new Set(
    (rows || []).map((row) => String(row.label || row.key || '').trim()).filter(Boolean),
  )];
  if (labels.length === 1) return labels[0];
  if (labels.length > 1) {
    const roots = [...new Set(labels.map((label) => label.split(/[\s(]/)[0]).filter(Boolean))];
    if (roots.length === 1) return roots[0];
    return labels.slice(0, 3).join(' · ');
  }
  return chartT(t, 'ui.chart.pane.sub', '副图');
}

function businessMarkersToSpecs(markers, palette, t) {
  const defs = markerLegendDefs(palette, t);
  const out = [];
  collapseOverlappingMarkers(markers).forEach((item) => {
    const type = String(item?.type || '').trim();
    const def = defs[type];
    const date = String(item?.date || '').trim();
    if (!def || !date) return;
    const fallbackLabel = type === 'exit_end'
      ? (item?.detail?.is_profit === true
        ? chartT(t, 'ui.chart.marker.exit_profit', '交易完成·盈利')
        : chartT(t, 'ui.chart.marker.exit_loss', '交易完成·亏损'))
      : def.label;
    out.push({
      key: type === 'exit_end'
        ? (item?.detail?.is_profit ? 'exit_end_profit' : 'exit_end_loss')
        : type,
      label: item.label || fallbackLabel,
      date,
      paneId: 'price',
      y: def.y,
      symbol: def.symbol,
      symbolSize: MARKET_MARKER_PIN_SIZE,
      symbolOffset: def.symbolOffset,
      itemStyle: typeof def.style === 'function' ? def.style(item) : def.style,
      tooltipHtml: formatMarkerTooltipHtml(
        { ...item, label: item.label || def.label },
        t,
      ),
      tooltipKey: item.detail?.opportunity_id || item.detail?.investment_id
        || item.opportunity_id || `${type}|${date}`,
      groupId: String(
        item.detail?.opportunity_id
        || item.detail?.investment_id
        || item.opportunity_id
        || item.investment_id
        || '',
      ).trim(),
      plannedLevels: Array.isArray(item?.detail?.planned_levels)
        ? item.detail.planned_levels
        : undefined,
    });
  });
  return out;
}

function normDate(value) {
  return String(value || '').trim();
}

/** 稀疏点 → 与 categories 等长；仅命中日有值。 */
function sparseAlign(categories, points, valueKey) {
  const map = new Map();
  (points || []).forEach((p) => {
    const d = normDate(p?.date);
    const v = Number(p?.[valueKey]);
    if (d && Number.isFinite(v)) map.set(d, v);
  });
  return (categories || []).map((d) => (map.has(d) ? map.get(d) : null));
}

/** 阶梯：按 categories 前向填充（发布后保持到下一次）。 */
function forwardFillAlign(categories, points, valueKey) {
  const sorted = [...(points || [])]
    .map((p) => ({ date: normDate(p?.date), value: Number(p?.[valueKey]) }))
    .filter((p) => p.date && Number.isFinite(p.value))
    .sort((a, b) => (a.date < b.date ? -1 : 1));
  const out = [];
  let i = 0;
  let cur = null;
  (categories || []).forEach((d) => {
    while (i < sorted.length && sorted[i].date <= d) {
      cur = sorted[i].value;
      i += 1;
    }
    out.push(cur);
  });
  return out;
}

/** 时段 segments → 0/1 序列（落在 [start,end] 内为 1）。 */
function segmentsToMask(categories, segments) {
  const segs = (segments || [])
    .map((s) => ({ start: normDate(s.start), end: normDate(s.end) }))
    .filter((s) => s.start);
  return (categories || []).map((d) => {
    const on = segs.some((s) => d >= s.start && (!s.end || d <= s.end));
    return on ? 1 : 0;
  });
}

function applyChartLayers(model, layers, baseMarkers, palette, t) {
  const categories = model.categories || [];
  const series = [...(model.series || [])];
  const panes = [...(model.panes || [])];
  const markers = [...(baseMarkers || [])];
  const financeEvents = [];

  (layers || []).forEach((layer) => {
    const role = String(layer?.role || '');
    const label = String(layer?.label || layer?.data_key || role);
    const key = String(layer?.data_key || role);

    if (role === 'linked_ohlcv') {
      const data = sparseAlign(categories, layer.points, 'close');
      if (!data.some((v) => v != null)) return;
      series.push({
        type: 'line',
        paneId: 'price',
        key: `layer:${key}`,
        label,
        color: '#4FC3F7',
        data,
        lineDash: [6, 4],
        lineWidth: 1.6,
        showSymbol: true,
        symbolSize: 5,
        connectNulls: true,
      });
      return;
    }

    if (role === 'macro_step') {
      const data = forwardFillAlign(categories, layer.points, 'value');
      if (!data.some((v) => v != null)) return;
      const paneId = `macro:${key}`;
      if (!panes.some((p) => p.id === paneId)) {
        panes.push({
          id: paneId,
          title: label,
          heightRatio: 0.12,
          yAxis: { scale: true },
        });
      }
      series.push({
        type: 'line',
        paneId,
        key: `layer:${key}`,
        label,
        color: '#FFB74D',
        data,
        step: 'end',
        lineWidth: 1.4,
        areaStyle: { color: 'rgba(255, 183, 77, 0.18)' },
        connectNulls: true,
      });
      return;
    }

    if (role === 'state_lane') {
      (layer.lanes || []).forEach((lane) => {
        const laneKey = String(lane?.key || 'lane');
        const laneLabel = String(lane?.label || laneKey);
        const data = segmentsToMask(categories, lane.segments);
        if (!data.some((v) => v === 1)) return;
        const paneId = `lane:${key}:${laneKey}`;
        if (!panes.some((p) => p.id === paneId)) {
          panes.push({
            id: paneId,
            title: laneLabel,
            heightRatio: 0.06,
            yAxis: { min: 0, max: 1, scale: false },
          });
        }
        series.push({
          type: 'line',
          paneId,
          key: `layer:${paneId}`,
          label: laneLabel,
          color: lane.color || '#EF9A9A',
          data,
          step: 'end',
          lineWidth: 0,
          areaStyle: { color: lane.color || '#EF9A9A' },
          connectNulls: true,
          showSymbol: false,
        });
      });
      return;
    }

    if (role === 'event_pins') {
      // 财报等事件：只收集日期供竖线 + PIT 卡，不占 pin（pin 留给机会/买卖）
      (layer.events || []).forEach((ev) => {
        const date = normDate(ev?.date);
        if (!date) return;
        financeEvents.push(ev);
      });
    }
  });

  // 按插入顺序重算 heightRatio：主图仍最大，lane/macro 更矮
  const ids = panes.map((p) => p.id);
  const weights = ids.map((id) => {
    if (id === 'price') return 5.2;
    if (String(id).startsWith('lane:')) return 0.45;
    if (String(id).startsWith('macro:')) return 0.9;
    return 1;
  });
  const sum = weights.reduce((a, b) => a + b, 0) || 1;
  const nextPanes = panes.map((p, i) => ({
    ...p,
    heightRatio: weights[i] / sum,
  }));

  const financeDates = [...new Set(
    financeEvents.map((ev) => normDate(ev?.date)).filter(Boolean),
  )];

  return {
    ...model,
    panes: nextPanes,
    series,
    markers: businessMarkersToSpecs(markers, palette, t),
    financeEvents,
    financeDates,
  };
}

function chartCopyFromT(t) {
  return {
    seriesKline: chartT(t, 'ui.chart.series.kline', 'K线'),
    seriesVolume: chartT(t, 'ui.chart.series.volume', '成交量'),
    finance: chartT(t, 'ui.chart.layer.finance', '财报'),
    takeProfit: chartT(t, 'ui.chart.goal.take_profit', '止盈'),
    stopLoss: chartT(t, 'ui.chart.goal.stop_loss', '止损'),
    ohlcLine: chartT(
      t,
      'ui.chart.ohlc.line',
      '开盘 {open}　收盘 {close}　最低 {low}　最高 {high}　涨跌 {change}',
    ),
  };
}

/**
 * 报告 / 决策 K 线 payload → 中性 MarketChartModel。
 * @param {object} payload
 * @param {{ t?: (key: string, fallback?: string, vars?: object) => string }} [options]
 */
export function stockKlinePayloadToMarketChartModel(payload, options = {}) {
  if (!payload || !Array.isArray(payload.candles) || payload.candles.length === 0) {
    return null;
  }
  const t = typeof options?.t === 'function' ? options.t : undefined;
  const palette = resolveMarketPnlPalette(payload.pnl_color_rule);
  const {
    dates,
    candleData,
    volumes,
    changePct,
    indicatorSeries,
  } = prepareAlignedChartRows(payload.candles, payload.indicator_series);
  if (!candleData.length) return null;

  const chartIndicators = indicatorSeries.filter((row) => !shouldSkipChartIndicatorSeries(row));
  const overlayRows = chartIndicators.filter((row) => String(row.panel || 'overlay') === 'overlay');
  const subRows = chartIndicators.filter((row) => String(row.panel || 'overlay') !== 'overlay');

  const paneOrder = ['price'];
  const hasVolume = volumes.some((v) => v != null && Number.isFinite(Number(v)));
  if (hasVolume) paneOrder.push('volume');

  const rowsByPane = new Map();
  subRows.forEach((row) => {
    const paneId = paneIdForIndicator(row);
    if (!rowsByPane.has(paneId)) rowsByPane.set(paneId, []);
    rowsByPane.get(paneId).push(row);
    if (!paneOrder.includes(paneId)) paneOrder.push(paneId);
  });

  const ratios = heightRatiosForPanes(paneOrder);
  const panes = paneOrder.map((id) => ({
    id,
    title: titleForPane(id, rowsByPane.get(id) || [], t),
    heightRatio: ratios.get(id) || 0.2,
    yAxis: defaultYAxisForPane(id, rowsByPane.get(id) || []),
  }));

  const copy = chartCopyFromT(t);
  const series = [
    {
      type: 'candlestick',
      paneId: 'price',
      key: 'kline',
      label: copy.seriesKline,
      data: candleData,
      changePct,
    },
  ];

  overlayRows.forEach((row) => {
    series.push({
      type: row.kind === 'bar' ? 'bar' : 'line',
      paneId: 'price',
      key: row.key,
      label: row.label || row.key,
      color: row.kind === 'bar' && (row.color === 'signed' || row.signed) ? 'signed' : (row.color || undefined),
      data: Array.isArray(row.data) ? row.data : [],
    });
  });

  if (hasVolume) {
    series.push({
      type: 'bar',
      paneId: 'volume',
      key: 'volume',
      label: copy.seriesVolume,
      color: 'candle',
      data: volumes,
    });
  }

  subRows.forEach((row) => {
    const paneId = paneIdForIndicator(row);
    const isBar = row.kind === 'bar';
    let color = row.color || undefined;
    if (isBar && (row.color === 'signed' || row.signed || !row.color)) {
      color = 'signed';
    }
    series.push({
      type: isBar ? 'bar' : 'line',
      paneId,
      key: row.key,
      label: row.label || row.key,
      color,
      data: Array.isArray(row.data) ? row.data : [],
    });
  });

  const baseModel = {
    categories: dates,
    panes,
    series,
    markers: [],
    palette,
    copy,
    hoverGoalLevels: Array.isArray(payload.hoverGoalLevels)
      ? payload.hoverGoalLevels
      : null,
    highlightGroupId: String(payload.highlightGroupId || '').trim() || null,
    zoomFocusDate: String(payload.zoomFocusDate || '').trim() || null,
    interaction: { dataZoom: true },
  };

  return applyChartLayers(
    baseModel,
    payload.chart_layers,
    payload.markers || [],
    palette,
    t,
  );
}

/** 报告 / 决策 K 线 payload → ECharts option。 */
export function buildMarketChartOptionFromStockPayload(payload, options = {}) {
  const model = stockKlinePayloadToMarketChartModel(payload, options);
  if (!model) return {};
  return buildMarketChartOption(model);
}

/** PIT 财报快照：取 asOf（含）之前最近一次公告；asOf 非法则无快照。 */
export function pickFinanceSnapshot(events, asOf) {
  const limit = normalizeMarketChartDateToken(asOf);
  if (!limit) return null;
  const sorted = [...(events || [])]
    .filter((e) => {
      const d = normalizeMarketChartDateToken(e?.date);
      return d && d <= limit;
    })
    .sort((a, b) => (
      normalizeMarketChartDateToken(a.date) < normalizeMarketChartDateToken(b.date) ? -1 : 1
    ));
  return sorted.length ? sorted[sorted.length - 1] : null;
}
