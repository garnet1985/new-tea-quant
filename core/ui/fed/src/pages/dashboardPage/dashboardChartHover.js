import {
  formatMarketChartDateLabel,
  normalizeMarketChartDateToken,
  pickFinanceSnapshot,
} from 'containers/marketChart';

const FINANCE_HOVER_FIELDS = [
  ['eps', 'ui.dashboard.chart.eps', '每股收益', 'per_share'],
  ['roe', 'ui.dashboard.chart.roe', '净资产收益率', 'pct'],
  ['netprofit_yoy', 'ui.dashboard.chart.netprofit_yoy', '净利润同比', 'pct'],
  ['debt_to_assets', 'ui.dashboard.chart.debt_to_assets', '资产负债率', 'pct'],
];

const DAILY_HOVER_FIELDS = [
  ['pe_ttm', 'ui.dashboard.chart.pe_ttm', '市盈率', 'ratio'],
  ['pb', 'ui.dashboard.chart.pb', '市净率', 'ratio'],
  ['turnover_rate', 'ui.dashboard.chart.turnover_rate', '换手率', 'pct'],
  ['volume_ratio', 'ui.dashboard.chart.volume_ratio', '量比', 'ratio'],
  ['total_market_value', 'ui.dashboard.chart.total_market_value', '总市值', 'market_wan'],
];

function asNumber(raw) {
  if (raw == null || raw === '') return null;
  const value = Number(raw);
  return Number.isFinite(value) ? value : null;
}

function formatHoverValue(raw, unit, t) {
  const value = asNumber(raw);
  if (value == null) return '—';
  if (unit === 'pct') return `${value.toFixed(2)}%`;
  if (unit === 'market_wan') {
    const yi = value / 10000;
    const abs = Math.abs(yi);
    if (abs >= 1) return `${yi.toFixed(2)} ${t('ui.dashboard.finance.yi', '亿')}`;
    return `${value.toFixed(2)} ${t('ui.dashboard.finance.wan', '万')}`;
  }
  return value.toFixed(2);
}

function formatQuarter(raw, t) {
  const match = String(raw || '').trim().match(/^(\d{4})Q([1-4])$/i);
  if (!match) return String(raw || '').trim() || '—';
  return t('ui.dashboard.finance.quarter_label', '{year}年第{n}季度', {
    year: match[1],
    n: match[2],
  });
}

/** 披露日落在非交易日或非本周期 K 线上时，画到其后第一根 K 线。 */
export function snapAnnouncementToBar(annDate, candles) {
  const token = normalizeMarketChartDateToken(annDate);
  if (!token) return '';
  for (let i = 0; i < (candles || []).length; i += 1) {
    const bar = String(candles[i]?.date || '').trim();
    const barToken = normalizeMarketChartDateToken(bar);
    if (barToken && barToken >= token) return bar;
  }
  return '';
}

export function prepareDashboardChartPayload(payload, t) {
  if (!payload || typeof payload !== 'object') return payload;
  const events = Array.isArray(payload.finance_events) ? payload.finance_events : [];
  const snapped = [];
  events.forEach((event) => {
    const bar = snapAnnouncementToBar(event?.date, payload.candles);
    if (!bar) return;
    snapped.push({ ...event, date: bar });
  });
  return {
    ...payload,
    chart_layers: snapped.length
      ? [{
        role: 'event_pins',
        data_key: 'stock.finance.quarterly',
        label: t('ui.dashboard.chart.finance_mark', '财报'),
        events: snapped,
      }]
      : [],
  };
}

function pickDailyMetric(rows, asOf) {
  const limit = normalizeMarketChartDateToken(asOf);
  if (!limit) return null;
  let hit = null;
  (rows || []).forEach((row) => {
    const date = normalizeMarketChartDateToken(row?.date);
    if (date && date <= limit) hit = row;
  });
  return hit;
}

export function dashboardHoverHtml(payload, asOf, t) {
  const lines = [];
  const snapshot = pickFinanceSnapshot(payload?.finance_events, asOf);
  if (snapshot) {
    lines.push(`【${t('ui.dashboard.chart.finance_hover_title', '当季财报')}】`);
    const quarter = formatQuarter(snapshot.quarter, t);
    const ann = formatMarketChartDateLabel(snapshot.date);
    lines.push(
      ann
        ? t('ui.dashboard.chart.finance_interval', '{quarter} · 披露日 {date}', {
          quarter,
          date: ann,
        })
        : quarter,
    );
    const values = snapshot.snapshot && typeof snapshot.snapshot === 'object'
      ? snapshot.snapshot
      : {};
    FINANCE_HOVER_FIELDS.forEach(([key, localeKey, fallback, unit]) => {
      lines.push(`${t(localeKey, fallback)}：${formatHoverValue(values[key], unit, t)}`);
    });
  }
  const daily = pickDailyMetric(payload?.daily_metrics, asOf);
  if (daily) {
    lines.push(`【${t('ui.dashboard.chart.metrics_hover_title', '重要指标')}】`);
    DAILY_HOVER_FIELDS.forEach(([key, localeKey, fallback, unit]) => {
      lines.push(`${t(localeKey, fallback)}：${formatHoverValue(daily[key], unit, t)}`);
    });
  }
  return lines.join('<br/>');
}

function stripVolumeHeading(html, tChart) {
  const volumeTitle = typeof tChart === 'function'
    ? tChart('ui.chart.series.volume', '成交量')
    : '成交量';
  const heading = `【${volumeTitle}】`;
  return String(html || '')
    .split('<br/>')
    .filter((line) => line !== heading)
    .join('<br/>');
}

export function attachDashboardHover(option, payload, t, tChart) {
  const formatter = option?.tooltip?.formatter;
  if (!option || typeof formatter !== 'function') return option;
  return {
    ...option,
    tooltip: {
      ...option.tooltip,
      formatter: (params) => {
        const base = stripVolumeHeading(formatter(params), tChart);
        const arr = Array.isArray(params) ? params : [params];
        const extra = dashboardHoverHtml(payload, arr[0]?.axisValue, t);
        if (!extra) return base;
        return base ? `${base}<br/>${extra}` : extra;
      },
    },
  };
}
