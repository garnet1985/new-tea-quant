/** ``result_report.*.backtest_period`` 展示（与后端 ``backtest_date_resolve`` 同源）。 */

const SOURCE_KEYS = {
  settings: 'ui.strategy.report.period.src.settings',
  sample_earliest_kline: 'ui.strategy.report.period.src.sample_earliest_kline',
  default: 'ui.strategy.report.period.src.default',
  latest_trading_day: 'ui.strategy.report.period.src.latest_trading_day',
  flow: 'ui.strategy.report.period.src.flow',
  missing: 'ui.strategy.report.period.src.missing',
};

const SOURCE_FALLBACKS_ZH = {
  settings: '策略配置',
  sample_earliest_kline: '样本池最早 K 线',
  default: '系统默认起点',
  latest_trading_day: '最新已完成交易日',
  flow: '本次运行',
  missing: '未解析',
};

function applyVars(template, vars) {
  let text = String(template || '');
  if (!vars || typeof vars !== 'object') return text;
  Object.keys(vars).forEach((name) => {
    text = text.split(`{${name}}`).join(String(vars[name]));
  });
  return text;
}

function applyT(t, key, fallback, vars) {
  if (typeof t === 'function') return t(key, fallback, vars);
  return applyVars(fallback, vars);
}

export function formatBacktestDateYmd(ymd) {
  const s = String(ymd || '').trim();
  if (/^\d{8}$/.test(s)) {
    return `${s.slice(0, 4)}-${s.slice(4, 6)}-${s.slice(6, 8)}`;
  }
  return s;
}

export function readBacktestPeriodFromSlot(slot) {
  if (!slot || typeof slot !== 'object') return null;
  const bp = slot.backtest_period;
  if (bp && typeof bp === 'object') {
    const start = String(bp.start_date || '').trim();
    const end = String(bp.end_date || '').trim();
    if (start && end) {
      return {
        start_date: start,
        end_date: end,
        start_source: String(bp.start_source || '').trim(),
        end_source: String(bp.end_source || '').trim(),
      };
    }
  }
  return null;
}

function sourceHint(source, t) {
  const key = String(source || '').trim();
  if (!key) return '';
  const msgKey = SOURCE_KEYS[key];
  if (!msgKey) return key;
  return applyT(t, msgKey, SOURCE_FALLBACKS_ZH[key] || key);
}

/** 单行说明：区间 + 起止来源（有则展示）。 */
export function formatBacktestPeriodLine(period, t) {
  if (!period?.start_date || !period?.end_date) return '';
  const range = `${formatBacktestDateYmd(period.start_date)} — ${formatBacktestDateYmd(period.end_date)}`;
  const startHint = sourceHint(period.start_source, t);
  const endHint = sourceHint(period.end_source, t);
  const parts = [
    applyT(t, 'ui.strategy.report.period.line', '回测区间：{range}', { range }),
  ];
  if (startHint || endHint) {
    const detail = [];
    if (startHint) {
      detail.push(applyT(t, 'ui.strategy.report.period.start', '开始：{hint}', { hint: startHint }));
    }
    if (endHint) {
      detail.push(applyT(t, 'ui.strategy.report.period.end', '结束：{hint}', { hint: endHint }));
    }
    const join = applyT(t, 'ui.strategy.report.period.source_join', '；');
    parts.push(applyT(
      t,
      'ui.strategy.report.period.sources',
      '（{detail}）',
      { detail: detail.join(join) },
    ));
  }
  return parts.join('');
}

export const BACKTEST_PERIOD_TOOLTIP =
  '本次回测实际使用的起止交易日。未在策略中填写时，开始日可能取自样本池最早 K 线或系统默认起点，结束日通常为最新已完成交易日。';

export function backtestPeriodTooltip(t) {
  return applyT(
    t,
    'ui.strategy.report.period.tooltip',
    BACKTEST_PERIOD_TOOLTIP,
  );
}
