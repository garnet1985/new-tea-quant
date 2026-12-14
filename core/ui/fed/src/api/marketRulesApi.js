import request, { API_VERSION_PREFIX } from 'service/request';

const API_MARKET_RULES = `${API_VERSION_PREFIX}/market-rules`;

export async function fetchMarketRules() {
  const json = await request.getJson(API_MARKET_RULES);
  const markets = json?.message?.markets;
  return Array.isArray(markets) ? markets : [];
}

export async function saveMarketCommission(marketId, { rate, minAmount }) {
  const json = await request.putJson(
    `${API_MARKET_RULES}/${encodeURIComponent(marketId)}/commission`,
    { body: { rate, min_amount: minAmount } },
  );
  return json?.message?.market || null;
}
