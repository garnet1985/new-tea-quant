import request, { API_VERSION_PREFIX } from 'service/request';

export async function fetchDashboardStocks({ includeDelisted = false } = {}) {
  const params = new URLSearchParams();
  if (includeDelisted) params.set('include_delisted', '1');
  const query = params.toString();
  const json = await request.getJson(
    `${API_VERSION_PREFIX}/dashboard/stocks${query ? `?${query}` : ''}`,
  );
  const m = json?.message || {};
  const items = Array.isArray(m.items) ? m.items : [];
  return items.map((item) => ({
    id: String(item.id || '').trim(),
    name: String(item.name || item.id || '').trim(),
    market: String(item.market || '').trim(),
    marketLabel: String(item.market_label || '').trim(),
    industry: String(item.industry || '').trim(),
    area: String(item.area || '').trim(),
    board: String(item.board || '').trim(),
    lastDate: String(item.last_date || '').trim(),
    listStatus: String(item.list_status || '').trim(),
  })).filter((item) => item.id);
}

export async function fetchDashboardIndicators() {
  const json = await request.getJson(`${API_VERSION_PREFIX}/dashboard/indicators`);
  const m = json?.message || {};
  const items = Array.isArray(m.items) ? m.items : [];
  return {
    items: items.map((item) => ({
      key: String(item.key || '').trim(),
      label: String(item.label || item.key || '').trim(),
    })).filter((item) => item.key),
    maxIndicators: Number(m.max_indicators) || 5,
  };
}

export async function fetchDashboardChart(stockId, { term = 'daily', indicators = [] } = {}) {
  const params = new URLSearchParams({ term: String(term || 'daily') });
  const keys = (indicators || []).map((key) => String(key || '').trim()).filter(Boolean);
  if (keys.length) params.set('indicators', keys.join(','));
  const json = await request.getJson(
    `${API_VERSION_PREFIX}/dashboard/stocks/${encodeURIComponent(stockId)}/chart?${params.toString()}`,
  );
  return json?.message || {};
}

export async function fetchDashboardFinance(stockId) {
  const json = await request.getJson(
    `${API_VERSION_PREFIX}/dashboard/stocks/${encodeURIComponent(stockId)}/finance`,
  );
  const m = json?.message || {};
  const fields = Array.isArray(m.fields) ? m.fields : [];
  const reports = Array.isArray(m.reports) ? m.reports : [];
  return {
    stockId: String(m.stock_id || stockId || '').trim(),
    name: String(m.name || '').trim(),
    fields: fields.map((row) => ({
      key: String(row.key || '').trim(),
      label: String(row.label || row.key || '').trim(),
      unit: String(row.unit || '').trim(),
      group: String(row.group || '').trim(),
    })).filter((row) => row.key),
    reports: reports.map((row) => ({
      quarter: String(row.quarter || '').trim(),
      annDate: String(row.ann_date || '').trim(),
      values: row.values && typeof row.values === 'object' ? row.values : {},
    })).filter((row) => row.quarter),
  };
}
