import request, { API_VERSION_PREFIX, HTTP_TIMEOUT_MS } from 'service/request';
import { formatCalendarDate } from 'service/format/formatDateTime';

function formatMoney(value) {
  const n = Number(value);
  if (!Number.isFinite(n)) return '—';
  return n.toLocaleString('en-US', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

function formatWinRate(rate, sampleSize) {
  if (sampleSize != null && Number(sampleSize) <= 0) return '—';
  if (rate == null || !Number.isFinite(Number(rate))) return '—';
  return `${(Number(rate) * 100).toFixed(0)}%`;
}

function formatAvgRoi(roi, sampleSize) {
  if (sampleSize != null && Number(sampleSize) <= 0) return '—';
  if (roi == null || !Number.isFinite(Number(roi))) return '—';
  const n = Number(roi) * 100;
  const sign = n > 0 ? '+' : '';
  return `${sign}${n.toFixed(1)}%`;
}

function encodeStrategyPathSegments(strategyName) {
  return String(strategyName || '')
    .split('/')
    .filter(Boolean)
    .map((seg) => encodeURIComponent(seg))
    .join('/');
}

function apiDecisionSessions(strategyName) {
  const encoded = encodeStrategyPathSegments(strategyName);
  return `${API_VERSION_PREFIX}/strategy/${encoded}/decision/sessions`;
}

function apiDecisionStockStatus(strategyName) {
  const encoded = encodeStrategyPathSegments(strategyName);
  return `${API_VERSION_PREFIX}/strategy/${encoded}/decision/stock-status`;
}

function withVersion(url, versionId) {
  const vid = String(versionId || '').trim();
  if (!vid) return url;
  const sep = url.includes('?') ? '&' : '?';
  return `${url}${sep}version=${encodeURIComponent(vid)}`;
}

function unwrapMessage(json) {
  return json?.message && typeof json.message === 'object' ? json.message : {};
}

/** BFF 日历日 / 事件戳 → 页面 ``YYYY-MM-DD`` 或 ``YYYY-MM-DD HH:MM``。 */
export function formatDecisionDate(raw) {
  return formatCalendarDate(raw);
}

export function readSimulationRange(settings) {
  const exec = settings?.simulation?.execution && typeof settings.simulation.execution === 'object'
    ? settings.simulation.execution
    : {};
  return {
    start: formatDecisionDate(exec.start_date),
    end: formatDecisionDate(exec.end_date),
  };
}

export function mapDecisionSessionRow(row) {
  const raw = row && typeof row === 'object' ? row : {};
  const dmId = String(raw.dm_id || raw.dmId || '').trim();
  return {
    id: dmId,
    dmId,
    status: String(raw.status || ''),
    date: formatDecisionDate(raw.current_date),
    updatedAt: String(raw.updated_at || ''),
  };
}

function mapStats(raw) {
  if (!raw || typeof raw !== 'object') return null;
  const sampleSize = Number(raw.sample_size);
  return {
    sampleSize: Number.isFinite(sampleSize) ? sampleSize : 0,
    wins: Number(raw.wins) || 0,
    winRate: raw.win_rate,
    avgRoi: raw.avg_roi,
    winRateLabel: formatWinRate(raw.win_rate, raw.sample_size),
    avgRoiLabel: formatAvgRoi(raw.avg_roi, raw.sample_size),
  };
}

function mapStatusTags(raw) {
  return (Array.isArray(raw) ? raw : [])
    .map((item) => String(item || '').trim().toLowerCase())
    .filter((tag, index, all) => tag && all.indexOf(tag) === index);
}

const STATUS_LABELS = { st: 'ST', star_st: '*ST', delisted: '退' };

function statusLabelText(raw) {
  return mapStatusTags(raw)
    .map((tag) => STATUS_LABELS[tag])
    .filter(Boolean)
    .join(' ');
}

function mapOpportunity(row) {
  const raw = row && typeof row === 'object' ? row : {};
  const stats = mapStats(raw.stats);
  const localId = Number(raw.local_id) || 0;
  return {
    id: localId,
    ticker: String(raw.entity_id || ''),
    name: String(raw.name || ''),
    // 现场 chip 走 D1-12 live 查询；机会盘点触发日戳不用于展示
    statusTags: [],
    price: Number(raw.entry_price) || 0,
    wr: stats ? stats.winRateLabel : '—',
    roi: stats ? stats.avgRoiLabel : '—',
    stats,
    lotSize: Number.isFinite(Number(raw.lot_size)) && Number(raw.lot_size) > 0
      ? Number(raw.lot_size)
      : null,
    lotStep: Number.isFinite(Number(raw.lot_step)) && Number(raw.lot_step) > 0
      ? Number(raw.lot_step)
      : null,
    suggestedShares: raw.suggested_shares == null || !Number.isFinite(Number(raw.suggested_shares))
      ? null
      : Number(raw.suggested_shares),
    suggestedCash: raw.suggested_cash == null || !Number.isFinite(Number(raw.suggested_cash))
      ? null
      : Number(raw.suggested_cash),
    suggestedBasis: String(raw.suggested_basis || '').trim(),
  };
}

function mapCalendarDay(row) {
  const raw = row && typeof row === 'object' ? row : {};
  return {
    date: formatDecisionDate(raw.date),
    oppCount: Number(raw.opp_count) || 0,
    actions: (Array.isArray(raw.actions) ? raw.actions : []).map((item) => ({
      side: String(item?.side || '').trim().toLowerCase() === 'sell' ? 'sell' : 'buy',
      ticker: String(item?.entity_id || ''),
      name: String(item?.name || ''),
      shares: Number(item?.shares) || 0,
      amount: Number(item?.amount) || 0,
      note: String(item?.note || '').trim(),
    })).filter((item) => item.shares > 0),
  };
}

function formatExitWhy(goalNames, reason) {
  const goal = String(goalNames || '').trim();
  const raw = String(reason || '').trim();
  const reasonLabel = {
    take_profit: '止盈',
    stop_loss: '止损',
    expiration: '到期',
    protect_loss: '保护',
    dynamic_loss: '动态止损',
  }[raw] || '';
  if (goal && reasonLabel) return `${reasonLabel} ${goal}`;
  if (goal) return goal;
  return reasonLabel || raw;
}

function mapExit(row) {
  const raw = row && typeof row === 'object' ? row : {};
  const profit = Number(raw.profit);
  const win = Number.isFinite(profit) ? profit >= 0 : true;
  const shares = Number(raw.shares) || 0;
  const why = formatExitWhy(raw.goal_names, raw.reason);
  const ticker = String(raw.entity_id || '');
  const name = String(raw.name || '');
  const date = formatDecisionDate(raw.date);
  const pnl = Number.isFinite(profit) ? formatMoney(profit) : '—';
  const sign = Number.isFinite(profit) && profit > 0 ? '+' : '';
  const status = statusLabelText(raw.status_tags);
  const nameBit = [name, status].filter(Boolean).join(' ');
  return {
    date,
    ticker,
    name,
    statusTags: mapStatusTags(raw.status_tags),
    shares,
    profit: Number.isFinite(profit) ? profit : 0,
    win,
    text: `出场 ${ticker} ${nameBit}  ${shares.toLocaleString()} 股  盈亏 ${sign}${pnl}${why ? `  (${why})` : ''}`,
  };
}

function picksFromDraft(draft) {
  const picks = {};
  const notes = {};
  (Array.isArray(draft) ? draft : []).forEach((line) => {
    const lid = Number(line?.local_id);
    const shares = Number(line?.shares);
    if (Number.isFinite(lid) && lid > 0 && Number.isFinite(shares) && shares > 0) {
      picks[lid] = shares;
      const note = String(line?.note || '').trim();
      if (note) notes[lid] = note;
    }
  });
  return { picks, notes };
}

export function mapDecisionSnapshot(message) {
  const m = message && typeof message === 'object' ? message : {};
  const asof = mapStats(m.asof_stats);
  const opps = (m.opportunities || []).map(mapOpportunity);
  const draft = Array.isArray(m.draft) ? m.draft : [];
  const bill = Array.isArray(m.bill) ? m.bill : [];
  const completed = Boolean(m.completed) || m.phase === 'completed';
  const { picks, notes: pickNotes } = picksFromDraft(draft);
  return {
    dmId: String(m.dm_id || ''),
    versionId: String(m.version_id || ''),
    strategyKey: String(m.strategy_key || ''),
    status: String(m.status || ''),
    phase: String(m.phase || ''),
    completed,
    clockDate: formatDecisionDate(m.current_date),
    startDate: formatDecisionDate(m.start_date),
    endDate: formatDecisionDate(m.end_date),
    cash: Number(m.cash) || 0,
    initialCash: Number(m.initial_cash) || 0,
    openPositionCount: Number(m.open_position_count) || 0,
    maxPortfolioSize: Number(m.max_portfolio_size) || 0,
    allocationMode: String(m.allocation_mode || ''),
    asof,
    opps,
    draft,
    picks,
    pickNotes,
    bill: bill.map((line) => ({
      id: Number(line.local_id) || 0,
      ticker: String(line.entity_id || ''),
      name: String(line.name || ''),
      shares: Number(line.shares) || 0,
      price: Number(line.entry_price) || 0,
      notional: Number(line.notional) || 0,
      note: String(line.note || '').trim(),
    })),
    events: (m.exits || []).map(mapExit),
    calendar: (m.calendar || []).map(mapCalendarDay),
    reportAvailable: Boolean(m.report_available),
    hasOpps: opps.length > 0,
  };
}

export function mapDecisionHoldings(message) {
  const m = message && typeof message === 'object' ? message : {};
  const rows = Array.isArray(m.holdings) ? m.holdings : [];
  return rows.map((row, index) => {
    const shares = Number(row.shares) || 0;
    const close = row.close == null ? null : Number(row.close);
    const unrealized = row.unrealized == null ? null : Number(row.unrealized);
    const buyDate = formatDecisionDate(row.buy_date);
    const buyPrice = Number(row.buy_price);
    const cost = Number.isFinite(buyPrice) ? shares * buyPrice : null;
    const roi = row.roi == null ? null : Number(row.roi);
    const marketValue = row.market_value == null ? null : Number(row.market_value);
    const pnlPct = roi != null && Number.isFinite(roi) ? roi : null;
    return {
      id: `${row.entity_id || 'h'}-${row.buy_date || index}`,
      ticker: String(row.entity_id || ''),
      name: String(row.name || ''),
      // 现场 chip 走 D1-12；持仓机会盘点触发日戳不用于展示
      statusTags: [],
      shares,
      buyDate,
      buyPrice: Number.isFinite(buyPrice) ? buyPrice : null,
      holdDays: Number(row.hold_days) || 0,
      holdUnit: String(row.hold_unit || 'natural_day'),
      close: close != null && Number.isFinite(close) ? close : null,
      cost,
      marketValue: marketValue != null && Number.isFinite(marketValue) ? marketValue : null,
      unrealized: unrealized != null && Number.isFinite(unrealized) ? unrealized : null,
      pnlPct,
      note: String(row.note || '').trim(),
      goals: (Array.isArray(row.goals) ? row.goals : []).map(mapHoldingGoal),
    };
  });
}

function mapHoldingGoal(item) {
  if (item && typeof item === 'object' && !Array.isArray(item)) {
    const text = String(item.text || '').trim();
    let kind = String(item.kind || '').trim() || 'other';
    if (kind === 'other') kind = holdingGoalKind(text);
    return { text, kind, done: Boolean(item.done) };
  }
  const raw = String(item || '').trim();
  return { text: raw, kind: holdingGoalKind(raw), done: false };
}

function holdingGoalKind(text) {
  const raw = String(text || '').trim();
  if (raw.startsWith('止盈')) return 'take_profit';
  if (raw.startsWith('止损')) return 'stop_loss';
  if (raw.startsWith('保护')) return 'protect';
  if (raw.startsWith('到期')) return 'expiry';
  return 'other';
}

export function holdingsMarketValue(holdings) {
  return (holdings || []).reduce((sum, row) => sum + (Number(row.marketValue) || 0), 0);
}

export function infoRowsToCandles(rows) {
  return (Array.isArray(rows) ? rows : []).map((row) => {
    const stamp = String(row?.bar_time || row?.date || '').replace(/\D/g, '');
    const open = Number(row.open);
    const close = Number(row.close);
    const high = Number(row.high);
    const low = Number(row.low);
    const date = stamp.length >= 12 ? stamp.slice(0, 12) : stamp.slice(0, 8);
    if (!/^\d{8}$|^\d{12}$/.test(date) || ![open, close].every(Number.isFinite)) return null;
    let hi = Number.isFinite(high) ? high : close;
    let lo = Number.isFinite(low) ? low : close;
    if (hi < lo) {
      const tmp = hi;
      hi = lo;
      lo = tmp;
    }
    const out = { date, open, close, high: hi, low: lo };
    const volume = Number(row.volume);
    if (Number.isFinite(volume)) out.volume = volume;
    return out;
  }).filter(Boolean);
}

function mapIndicatorSeries(raw) {
  if (!Array.isArray(raw)) return [];
  const subPanels = new Set(['oscillator', 'macd', 'volume']);
  return raw.map((row) => {
    const panel = String(row?.panel || 'overlay');
    return {
      key: String(row?.key || ''),
      label: String(row?.label || row?.key || ''),
      panel: subPanels.has(panel) ? panel : 'overlay',
      kind: row?.kind === 'bar' ? 'bar' : 'line',
      pane_group: row?.pane_group || row?.paneGroup || undefined,
      y_axis: row?.y_axis || row?.yAxis || undefined,
      signed: Boolean(row?.signed),
      color: row?.color || undefined,
      data: Array.isArray(row?.data)
        ? row.data.map((value) => (value == null || !Number.isFinite(Number(value)) ? null : Number(value)))
        : [],
    };
  }).filter((row) => row.key);
}

const LONG = { timeoutMs: HTTP_TIMEOUT_MS.LONG };

/** StrictMode / 同页连挂：同 URL 的 GET 合并成一次 in-flight。 */
const _getInflight = new Map();

function coalesceGet(key, factory) {
  const existing = _getInflight.get(key);
  if (existing) return existing;
  const pending = Promise.resolve()
    .then(factory)
    .finally(() => {
      if (_getInflight.get(key) === pending) _getInflight.delete(key);
    });
  _getInflight.set(key, pending);
  return pending;
}

export async function fetchDecisionSessions(strategyName, { versionId } = {}) {
  const url = withVersion(apiDecisionSessions(strategyName), versionId);
  return coalesceGet(`list:${url}`, async () => {
    const json = await request.getJson(url, LONG);
    const m = unwrapMessage(json);
    return {
      versionId: String(m.version_id || ''),
      strategyKey: String(m.strategy_key || ''),
      hasPortfolio: Boolean(m.has_portfolio),
      sessions: (m.sessions || []).map(mapDecisionSessionRow),
      lastSessionId: String(m.last_session_id || m.lastSessionId || ''),
      hasCompleted: Boolean(m.has_completed),
    };
  });
}

export async function openDecisionSession(strategyName, {
  versionId,
  sessionId,
  newSession = false,
} = {}) {
  const body = {};
  if (versionId) body.version_id = String(versionId);
  if (sessionId) body.session_id = String(sessionId);
  if (newSession) body.new_session = true;
  const json = await request.postJson(apiDecisionSessions(strategyName), { body, ...LONG });
  return mapDecisionSnapshot(unwrapMessage(json));
}

export async function fetchDecisionSession(strategyName, sessionId, { versionId } = {}) {
  const url = withVersion(
    `${apiDecisionSessions(strategyName)}/${encodeURIComponent(sessionId)}`,
    versionId,
  );
  return coalesceGet(`session:${url}`, async () => {
    const json = await request.getJson(url, LONG);
    return mapDecisionSnapshot(unwrapMessage(json));
  });
}

export async function deleteDecisionSession(strategyName, sessionId, { versionId } = {}) {
  const json = await request.deleteJson(
    withVersion(`${apiDecisionSessions(strategyName)}/${encodeURIComponent(sessionId)}`, versionId),
  );
  return unwrapMessage(json);
}

export async function pickDecisionShares(strategyName, sessionId, {
  localId, cash, shares, note, versionId,
} = {}) {
  const body = {
    local_id: Number(localId),
    ...(versionId ? { version_id: String(versionId) } : {}),
  };
  if (shares != null) body.shares = Number(shares) || 0;
  else if (cash != null) body.cash = Number(cash) || 0;
  else body.shares = 0;
  if (note !== undefined) body.note = String(note ?? '');
  const json = await request.postJson(
    `${apiDecisionSessions(strategyName)}/${encodeURIComponent(sessionId)}/pick`,
    { body },
  );
  return mapDecisionSnapshot(unwrapMessage(json));
}

export async function doneDecisionDay(strategyName, sessionId, { versionId } = {}) {
  const json = await request.postJson(
    `${apiDecisionSessions(strategyName)}/${encodeURIComponent(sessionId)}/done`,
    { body: versionId ? { version_id: String(versionId) } : {} },
  );
  return mapDecisionSnapshot(unwrapMessage(json));
}

export async function resetDecisionDraft(strategyName, sessionId, {
  versionId,
  keepDraft = false,
} = {}) {
  const body = {};
  if (versionId) body.version_id = String(versionId);
  if (keepDraft) body.keep_draft = true;
  const json = await request.postJson(
    `${apiDecisionSessions(strategyName)}/${encodeURIComponent(sessionId)}/reset`,
    { body },
  );
  return mapDecisionSnapshot(unwrapMessage(json));
}

export async function nextDecisionDay(strategyName, sessionId, { versionId } = {}) {
  const json = await request.postJson(
    `${apiDecisionSessions(strategyName)}/${encodeURIComponent(sessionId)}/next`,
    { body: versionId ? { version_id: String(versionId) } : {}, ...LONG },
  );
  return mapDecisionSnapshot(unwrapMessage(json));
}

export async function fetchDecisionHoldings(strategyName, sessionId, { versionId } = {}) {
  const url = withVersion(
    `${apiDecisionSessions(strategyName)}/${encodeURIComponent(sessionId)}/holdings`,
    versionId,
  );
  return coalesceGet(`holdings:${url}`, async () => {
    const json = await request.getJson(url, LONG);
    return mapDecisionHoldings(unwrapMessage(json));
  });
}

export async function fetchDecisionReport(strategyName, sessionId, { versionId } = {}) {
  const json = await request.getJson(
    withVersion(
      `${apiDecisionSessions(strategyName)}/${encodeURIComponent(sessionId)}/report`,
      versionId,
    ),
    LONG,
  );
  const m = unwrapMessage(json);
  return {
    dmId: String(m.dm_id || sessionId || ''),
    versionId: String(m.version_id || versionId || ''),
    report: m.report && typeof m.report === 'object' ? m.report : {},
  };
}

export async function fetchDecisionInfo(strategyName, sessionId, {
  target,
  n,
  columns,
  versionId,
  buyDate,
} = {}) {
  const load = async (columnFilter) => {
    const params = new URLSearchParams({ target: String(target || '').trim() });
    if (n != null) params.set('n', String(n));
    if (columnFilter) params.set('columns', String(columnFilter));
    if (versionId) params.set('version', String(versionId));
    const buyYmd = String(buyDate || '').replace(/-/g, '').trim();
    if (/^\d{8}$/.test(buyYmd)) params.set('buy_date', buyYmd);
    const json = await request.getJson(
      `${apiDecisionSessions(strategyName)}/${encodeURIComponent(sessionId)}/info?${params.toString()}`,
      LONG,
    );
    const m = unwrapMessage(json);
    const candles = Array.isArray(m.candles) && m.candles.length
      ? m.candles.map((row) => {
        const date = String(row?.date || '').replace(/-/g, '');
        const open = Number(row.open);
        const close = Number(row.close);
        const high = Number(row.high);
        const low = Number(row.low);
        if (!date || ![open, close, high, low].every(Number.isFinite)) return null;
        const out = { date, open, close, high, low };
        const volume = Number(row.volume);
        if (Number.isFinite(volume)) out.volume = volume;
        return out;
      }).filter(Boolean)
      : infoRowsToCandles(m.rows);
    return {
      entityId: String(m.entity_id || ''),
      name: String(m.name || ''),
      statusTags: [],
      asOf: formatDecisionDate(m.as_of),
      stats: mapStats(m.stats),
      tickerStats: mapStats(m.ticker_stats),
      columns: Array.isArray(m.columns) ? m.columns : [],
      rows: Array.isArray(m.rows) ? m.rows : [],
      candles,
      indicatorSeries: mapIndicatorSeries(m.indicator_series),
      chartLayers: Array.isArray(m.chart_layers) ? m.chart_layers : [],
      plannedLevels: Array.isArray(m.planned_levels)
        ? m.planned_levels.map((row) => ({
          kind: String(row?.kind || '').trim(),
          ratio: Number(row?.ratio),
          price: Number(row?.price),
          label: String(row?.label || '').trim(),
        })).filter((row) => (
          (row.kind === 'take_profit' || row.kind === 'stop_loss')
          && Number.isFinite(row.price)
          && row.price > 0
        ))
        : [],
    };
  };
  try {
    return await load(columns);
  } catch (err) {
    if (columns) throw err;
    return load('open,high,low,close,volume');
  }
}

/** D1-12：按 ``date`` 批量查 ``st`` / ``star_st`` / ``delisted``。 */
export async function fetchDecisionStockStatus(strategyName, { stockIds, date } = {}) {
  const ids = (Array.isArray(stockIds) ? stockIds : [])
    .map((id) => String(id || '').trim())
    .filter(Boolean);
  const day = String(date || '').replace(/-/g, '').trim();
  const json = await request.postJson(apiDecisionStockStatus(strategyName), {
    body: { stock_ids: ids, date: day },
  });
  const m = unwrapMessage(json);
  const raw = m.statuses && typeof m.statuses === 'object' ? m.statuses : {};
  const statuses = {};
  ids.forEach((id) => {
    statuses[id] = mapStatusTags(raw[id]);
  });
  Object.keys(raw).forEach((id) => {
    if (!(id in statuses)) statuses[id] = mapStatusTags(raw[id]);
  });
  return {
    date: String(m.date || day),
    statuses,
  };
}
