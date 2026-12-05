/** 决策者展示格式：日期 / 金额 / 月历。与 BFF DTO 的 YYYYMMDD(HHMM) 在 decisionApi 里互转。 */

import { calendarDayKey } from 'service/format/formatDateTime';

export { calendarDayKey };

export function applyT(t, key, fallback, vars) {
  if (typeof t === 'function') return t(key, fallback, vars);
  let text = String(fallback || '');
  if (vars && typeof vars === 'object') {
    Object.keys(vars).forEach((name) => {
      text = text.split(`{${name}}`).join(String(vars[name]));
    });
  }
  return text;
}

export function formatMoney(value) {
  const n = Number(value);
  if (!Number.isFinite(n)) return '—';
  return n.toLocaleString('en-US', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

export function formatSignedMoney(value) {
  const n = Number(value) || 0;
  const sign = n > 0 ? '+' : '';
  return `${sign}${formatMoney(n)}`;
}

/** 工作台 version id：``1`` / ``v1`` 都显示成 v1。 */
export function formatSimVersion(raw) {
  const text = String(raw || '').trim();
  if (!text) return '—';
  return /^v/i.test(text) ? text : `v${text}`;
}

export function formatPct(ratio) {
  if (ratio == null || !Number.isFinite(Number(ratio))) return '—';
  return `${(Number(ratio) * 100).toFixed(0)}%`;
}

/** as-of 胜率：无样本为 — */
export function formatWinRate(rate, sampleSize) {
  if (sampleSize != null && Number(sampleSize) <= 0) return '—';
  if (rate == null || !Number.isFinite(Number(rate))) return '—';
  return `${(Number(rate) * 100).toFixed(0)}%`;
}

/** as-of 平均 ROI：有符号一位小数 */
export function formatAvgRoi(roi, sampleSize) {
  if (sampleSize != null && Number(sampleSize) <= 0) return '—';
  if (roi == null || !Number.isFinite(Number(roi))) return '—';
  const n = Number(roi) * 100;
  const sign = n > 0 ? '+' : '';
  return `${sign}${n.toFixed(1)}%`;
}

const STOCK_STATUS_FALLBACKS = {
  st: 'ST',
  star_st: '*ST',
  delisted: '退',
};

const STOCK_STATUS_KEYS = {
  delisted: 'ui.decision.format.delisted',
};

/** 现场状态：``st`` / ``star_st`` / ``delisted`` → 展示标签。 */
export function mapStockStatusTags(raw, t) {
  const seen = new Set();
  const out = [];
  (Array.isArray(raw) ? raw : []).forEach((item) => {
    const tag = String(item || '').trim().toLowerCase();
    const fallback = STOCK_STATUS_FALLBACKS[tag];
    if (!fallback || seen.has(tag)) return;
    seen.add(tag);
    const key = STOCK_STATUS_KEYS[tag];
    const label = key ? applyT(t, key, fallback) : fallback;
    out.push({ tag, label });
  });
  return out;
}

export function statusChipClassName(tag) {
  const key = String(tag || '').trim().toLowerCase();
  if (key === 'star_st') return 'is-star-st';
  if (key === 'delisted') return 'is-delisted';
  if (key === 'st') return 'is-st';
  return '';
}

function parseIsoDate(value) {
  const day = calendarDayKey(value);
  if (!day) return new Date(Number.NaN);
  return new Date(`${day}T00:00:00`);
}

function formatIsoDate(date) {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, '0');
  const d = String(date.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

function isWeekend(date) {
  const dow = date.getDay();
  return dow === 0 || dow === 6;
}

const WEEKDAY_FALLBACKS = ['星期日', '星期一', '星期二', '星期三', '星期四', '星期五', '星期六'];
const WEEKDAY_KEYS = [
  'ui.decision.format.weekday_0',
  'ui.decision.format.weekday_1',
  'ui.decision.format.weekday_2',
  'ui.decision.format.weekday_3',
  'ui.decision.format.weekday_4',
  'ui.decision.format.weekday_5',
  'ui.decision.format.weekday_6',
];

export function weekdayLabel(dateStr, t) {
  const day = calendarDayKey(dateStr);
  if (!day) return '';
  const parsed = parseIsoDate(day);
  if (Number.isNaN(parsed.getTime())) return '';
  const idx = parsed.getDay();
  return applyT(t, WEEKDAY_KEYS[idx], WEEKDAY_FALLBACKS[idx] || '');
}

export function monthTitle(year, monthIndex, t) {
  const month = monthIndex + 1;
  return applyT(t, 'ui.decision.format.month_title', '{year}年{month}月', {
    year,
    month,
  });
}

export function ymKey(year, monthIndex) {
  return `${year}-${String(monthIndex + 1).padStart(2, '0')}`;
}

export function dateToYearMonth(dateStr) {
  if (!dateStr) return { year: new Date().getFullYear(), month: new Date().getMonth() };
  const date = parseIsoDate(calendarDayKey(dateStr) || dateStr);
  if (Number.isNaN(date.getTime())) {
    return { year: new Date().getFullYear(), month: new Date().getMonth() };
  }
  return { year: date.getFullYear(), month: date.getMonth() };
}

export function shiftMonth(year, monthIndex, delta) {
  const cursor = new Date(year, monthIndex + delta, 1);
  return { year: cursor.getFullYear(), month: cursor.getMonth() };
}

export function canShiftMonth(year, monthIndex, delta, startStr, endStr) {
  const startDay = calendarDayKey(startStr);
  const endDay = calendarDayKey(endStr);
  if (!startDay || !endDay) return false;
  const next = shiftMonth(year, monthIndex, delta);
  const key = ymKey(next.year, next.month);
  return key >= startDay.slice(0, 7) && key <= endDay.slice(0, 7);
}

/** 周一开始的月历格子，空位为 null。 */
export function buildMonthCells(year, monthIndex) {
  const first = new Date(year, monthIndex, 1);
  const pad = (first.getDay() + 6) % 7;
  const daysInMonth = new Date(year, monthIndex + 1, 0).getDate();
  const cells = [];
  for (let i = 0; i < pad; i += 1) cells.push(null);
  for (let day = 1; day <= daysInMonth; day += 1) {
    cells.push(formatIsoDate(new Date(year, monthIndex, day)));
  }
  while (cells.length % 7 !== 0) cells.push(null);
  return cells;
}

export function countTradingDaysInclusive(fromDate, toDate) {
  const from = calendarDayKey(fromDate);
  const to = calendarDayKey(toDate);
  if (!from || !to || from > to) return 0;
  let count = 0;
  const cursor = parseIsoDate(from);
  const end = parseIsoDate(to);
  while (cursor <= end) {
    if (!isWeekend(cursor)) count += 1;
    cursor.setDate(cursor.getDate() + 1);
  }
  return count;
}

/** ``fromDate`` 之后到 ``toDate``（含）的开市日，周末跳过；同日历日空数组。 */
export function listOpenDaysAfter(fromDate, toDate) {
  const from = calendarDayKey(fromDate);
  const to = calendarDayKey(toDate);
  if (!from || !to || from >= to) return [];
  const out = [];
  const cursor = parseIsoDate(from);
  const end = parseIsoDate(to);
  cursor.setDate(cursor.getDate() + 1);
  while (cursor <= end) {
    if (!isWeekend(cursor)) out.push(formatIsoDate(new Date(cursor)));
    cursor.setDate(cursor.getDate() + 1);
  }
  return out;
}

/** as-of 当天及之前的机会数与成交，按日历日索引（同日多事件戳合并）。 */
export function indexCalendarDays(days, asOf) {
  const out = {};
  const asOfDay = calendarDayKey(asOf);
  (days || []).forEach((day) => {
    const date = calendarDayKey(day?.date);
    if (!date || (asOfDay && date > asOfDay)) return;
    const prev = out[date] || { oppCount: 0, actions: [] };
    out[date] = {
      oppCount: prev.oppCount + (Number(day.oppCount) || 0),
      actions: prev.actions.concat(Array.isArray(day.actions) ? day.actions : []),
    };
  });
  return out;
}

function actionVerb(side, t) {
  return side === 'sell'
    ? applyT(t, 'ui.decision.format.sell', '卖出')
    : applyT(t, 'ui.decision.format.buy', '买入');
}

function actionWho(action, t) {
  const name = String(action?.name || '').trim();
  const ticker = String(action?.ticker || '').trim();
  return name || ticker || applyT(t, 'ui.decision.format.symbol_fallback', '标的');
}

export function calendarActionLabel(action, t) {
  const verb = actionVerb(action?.side, t);
  const who = actionWho(action, t);
  const shares = Number(action?.shares) || 0;
  return applyT(
    t,
    'ui.decision.format.action_label',
    '{verb}{who} {shares}股，花费{amount}',
    {
      verb,
      who,
      shares: shares.toLocaleString(),
      amount: formatMoney(action?.amount),
    },
  );
}

export function calendarActionDetail(action, t) {
  const verb = actionVerb(action?.side, t);
  const name = String(action?.name || '').trim();
  const ticker = String(action?.ticker || '').trim();
  const who = name || ticker || applyT(t, 'ui.decision.format.symbol_fallback', '标的');
  const shares = Number(action?.shares) || 0;
  const lines = [`${verb} ${who}`];
  if (ticker && ticker !== who) lines.push(ticker);
  lines.push(applyT(
    t,
    'ui.decision.format.action_shares',
    '{shares} 股',
    { shares: shares.toLocaleString() },
  ));
  lines.push(applyT(
    t,
    'ui.decision.format.action_cost',
    '花费 {amount}',
    { amount: formatMoney(action?.amount) },
  ));
  return lines.join('\n');
}

export function calendarActionNote(action) {
  return String(action?.note || '').trim();
}

/**
 * 持仓目标 → 主图止盈/止损虚线价位。
 * 基准优先买入日 K 线收盘（与前复权主图同尺度）；没有对应 K 线时退回 buyPrice。
 * 比例从目标文案 ``: +20.0%`` 解析；kind 缺失时按「止盈/止损」前缀推断（引擎侧文案，非 UI）。
 */
export function plannedGoalLevelsForChart({
  candles,
  buyDate,
  goals,
  buyPrice,
  t,
} = {}) {
  const stamp = String(buyDate || '').replace(/\D/g, '');
  if (stamp.length < 8 && !(Number(buyPrice) > 0)) return null;

  let basis = null;
  if (stamp.length >= 8) {
    const rows = Array.isArray(candles) ? candles : [];
    const exact = rows.find(
      (row) => String(row?.date || '').replace(/\D/g, '') === stamp,
    );
    const day = stamp.slice(0, 8);
    const bar = exact || rows.find(
      (row) => String(row?.date || '').replace(/\D/g, '').slice(0, 8) === day,
    );
    const close = Number(bar?.close);
    if (Number.isFinite(close) && close > 0) basis = close;
  }
  if (basis == null) {
    const fallback = Number(buyPrice);
    if (Number.isFinite(fallback) && fallback > 0) basis = fallback;
  }
  if (basis == null || !(basis > 0)) return null;

  const levels = [];
  (Array.isArray(goals) ? goals : []).forEach((goal) => {
    const text = String(goal?.text || '');
    let kind = String(goal?.kind || '').trim();
    if (kind !== 'take_profit' && kind !== 'stop_loss') {
      if (text.startsWith('止盈')) kind = 'take_profit';
      else if (text.startsWith('止损')) kind = 'stop_loss';
      else return;
    }
    const match = text.match(/:\s*([+-]?\d+(?:\.\d+)?)\s*%/);
    if (!match) return;
    const ratio = Number(match[1]) / 100;
    if (!Number.isFinite(ratio)) return;
    const price = Number((basis * (1 + ratio)).toFixed(2));
    if (!Number.isFinite(price) || price <= 0) return;
    levels.push({
      kind,
      ratio,
      price,
      label: kind === 'take_profit'
        ? applyT(t, 'ui.decision.format.take_profit', '止盈')
        : applyT(t, 'ui.decision.format.stop_loss', '止损'),
    });
  });
  return levels.length ? levels : null;
}
