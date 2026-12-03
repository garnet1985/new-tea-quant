import React from 'react';
import { Button, DefinitionList, Dialog, Tag } from 'ui';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import { formatMoney } from './decisionFormat';
import {
  StockStatusChips,
  formatHoldingPnl,
  formatMarketValueWithPnl,
  holdingStockLabel,
} from './decisionPlayHelpers';

const LOCALE_PREFIX = 'ui.decision.';

export function formatHoldSpan(days, unit, t) {
  const n = Number(days) || 0;
  const tr = typeof t === 'function'
    ? t
    : (key, fallback, vars) => {
      let text = String(fallback || '');
      if (vars) {
        Object.keys(vars).forEach((name) => {
          text = text.split(`{${name}}`).join(String(vars[name]));
        });
      }
      return text;
    };
  if (unit === 'trading_day') {
    return tr('ui.decision.holding.span_trading', '{n} 个交易日', { n });
  }
  if (unit === 'open_day') {
    return tr('ui.decision.holding.span_open', '{n} 个开市日', { n });
  }
  return tr('ui.decision.holding.span_calendar', '{n} 个自然日', { n });
}

export function HoldingDetailDialog({
  row,
  open,
  equity,
  onClose,
  onOpenKline,
  statusTags = [],
  statusLoading = false,
}) {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const weight = row?.marketValue != null
    && Number.isFinite(Number(row.marketValue))
    && Number.isFinite(Number(equity))
    && Number(equity) > 0
    ? Number(row.marketValue) / Number(equity)
    : null;
  const kv = row ? [
    [t('ui.decision.holding.stock', '股票'), (
      <span className="decision-stock-with-status">
        {holdingStockLabel(row)}
        <StockStatusChips
          tags={statusTags}
          loading={statusLoading}
          statusLoadingTitle={t('ui.decision.helper.status_loading', '状态确认中')}
          t={t}
        />
      </span>
    )],
    [
      t('ui.decision.holding.shares', '持有'),
      t('ui.decision.holding.shares_val', '{n} 股', {
        n: Number(row.shares).toLocaleString(),
      }),
    ],
    [t('ui.decision.holding.buy_date', '买入日'), row.buyDate || '—'],
    [
      t('ui.decision.holding.buy_price', '买入价'),
      row.buyPrice != null ? formatMoney(row.buyPrice) : '—',
    ],
    [
      t('ui.decision.holding.mark', '现价'),
      row.close != null ? formatMoney(row.close) : '—',
    ],
    [
      t('ui.decision.holding.cost', '总成本'),
      row.cost != null ? formatMoney(row.cost) : '—',
    ],
    [
      t('ui.decision.holding.value', '总价值'),
      formatMarketValueWithPnl(row.marketValue, row.unrealized),
    ],
    [
      t('ui.decision.holding.pnl', '浮动盈亏'),
      formatHoldingPnl(row.unrealized, row.pnlPct),
    ],
    [
      t('ui.decision.holding.span', '持有时长'),
      formatHoldSpan(row.holdDays, row.holdUnit, t),
    ],
    [
      t('ui.decision.holding.weight', '仓位占比'),
      weight == null ? '—' : `${(weight * 100).toFixed(1)}%`,
    ],
  ] : [];
  const buyNote = String(row?.note || '').trim();

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title={t('ui.decision.holding.title', '持仓明细')}
      size="sm"
      actions={(
        <>
          {onOpenKline ? (
            <Button variant="glass" onClick={onOpenKline}>
              {t('ui.decision.holding.kline', '查看 K 线')}
            </Button>
          ) : null}
          <Button variant="primary" onClick={onClose}>
            {t('ui.decision.holding.close', '关闭')}
          </Button>
        </>
      )}
    >
      <DefinitionList
        items={kv.map(([label, value]) => ({ label, value }))}
      />
      {buyNote ? (
        <>
          <span className="ntq-decision-subtitle ntq-decision-strong">
            {t('ui.decision.holding.note', '买入笔记')}
          </span>
          <span className="decision-buy-note">
            {buyNote}
          </span>
        </>
      ) : null}
      <span className="ntq-decision-subtitle ntq-decision-strong">
        {t('ui.decision.holding.goals', '目标')}
      </span>
      <div className="ntq-caption ntq-muted">
        {t(
          'ui.decision.holding.goals_hint',
          '已按某档卖出的目标标为「已完成」；剩余持股仍按当前浮动盈亏显示，不会因仍持仓而把该档当成未触发。',
        )}
      </div>
      {row?.goals?.length ? (
        <div className="decision-goal-list">
          {row.goals.map((goal, index) => (
            <div key={`${goal.kind}-${index}`} className="decision-goal-row">
              <span className="decision-goal-row__text">
                {goal.text}
              </span>
              <Tag
                size="sm"
                status={({
                  success: 'success',
                  warning: 'warning',
                  error: 'error',
                  info: 'info',
                  default: 'neutral',
                  primary: 'info',
                })[goal.done ? 'success' : 'warning'] || 'neutral'}
                variant="outline"
              >
                {goal.done
                  ? t('ui.decision.holding.goal_done', '已完成')
                  : t('ui.decision.holding.goal_open', '未完成')}
              </Tag>
            </div>
          ))}
        </div>
      ) : (
        <span className="ntq-muted">
          {t('ui.decision.holding.goals_empty', '本策略未配置持仓目标')}
        </span>
      )}
    </Dialog>
  );
}
