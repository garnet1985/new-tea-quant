/**
 * 盈亏色随 pnl_color_rule：
 * - red_up：红赚绿亏（A 股习惯）
 * - green_up：绿赚红亏
 */

const RED = '#FF4D67';
const RED_MUTED = '#FF8A65';
const GREEN = '#00D9A5';
const GREEN_MUTED = '#66BB6A';
const BUY = '#00E5FF';
const SELL = '#FF9100';
const NEUTRAL = '#90A4AE';

function buildPalette(rule) {
  const isRedUp = rule !== 'green_up';
  const profit = isRedUp ? RED : GREEN;
  const loss = isRedUp ? GREEN : RED;
  const profitMuted = isRedUp ? RED_MUTED : GREEN_MUTED;
  const lossMuted = isRedUp ? GREEN_MUTED : RED_MUTED;
  return {
    pnl_color_rule: isRedUp ? 'red_up' : 'green_up',
    profit,
    loss,
    profitMuted,
    lossMuted,
    buy: BUY,
    sell: SELL,
    neutral: NEUTRAL,
    candleUp: profit,
    candleDown: loss,
    shadow: {
      buy: '0, 229, 255',
      profit: isRedUp ? '255, 77, 103' : '0, 217, 165',
      loss: isRedUp ? '0, 217, 165' : '255, 77, 103',
      profitMuted: isRedUp ? '255, 138, 101' : '102, 187, 106',
      lossMuted: isRedUp ? '102, 187, 106' : '255, 138, 101',
      sell: '255, 145, 0',
      neutral: '144, 164, 174',
    },
  };
}

/**
 * @param {string} ruleOrPolarity pnl_color_rule（red_up / green_up）
 */
export function resolvePnlPolarity(ruleOrPolarity) {
  const raw = String(ruleOrPolarity || '').trim().toLowerCase();
  return raw === 'green_up' ? 'green_up' : 'red_up';
}

export function resolveMarketPnlPalette(ruleOrPolarity) {
  return buildPalette(resolvePnlPolarity(ruleOrPolarity));
}

export const DEFAULT_MARKET_PNL_PALETTE = buildPalette('red_up');
