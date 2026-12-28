import React, { useMemo } from 'react';
import MetricCard from 'ui/metric/metricCard';
import MetricGrid from 'ui/metric/metricGrid';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';

const BASE_SKIP_KEYS = [
  { key: 'skippedBuyAtLimitUp', titleKey: 'ui.strategy.report.skip.limit_up_buy', titleFb: '涨停跳过买入' },
  { key: 'skippedSellAtLimitDown', titleKey: 'ui.strategy.report.skip.limit_down_sell', titleFb: '跌停跳过卖出' },
  { key: 'skippedStockStatus', titleKey: 'ui.strategy.report.skip.stock_status', titleFb: '状态跳过投资' },
];

const PARTICIPATION_SKIP_KEYS = [
  { key: 'skippedBuyParticipation', titleKey: 'ui.strategy.report.skip.part_buy', titleFb: '参与率跳过买入' },
  { key: 'skippedSellParticipation', titleKey: 'ui.strategy.report.skip.part_sell', titleFb: '参与率跳过卖出' },
  { key: 'clippedBuyParticipation', titleKey: 'ui.strategy.report.skip.clip_buy', titleFb: '参与率缩量买入' },
  { key: 'clippedSellParticipation', titleKey: 'ui.strategy.report.skip.clip_sell', titleFb: '参与率缩量卖出' },
  { key: 'skippedSellBelowMinLot', titleKey: 'ui.strategy.report.skip.below_min_lot', titleFb: '不足一手未卖' },
];

function countValue(metrics, key) {
  const n = Number(metrics?.[key]);
  return (Number.isFinite(n) ? n : 0).toLocaleString();
}

/** 价格 / 资金共用的成交跳过卡片；资金层再带上参与率几项。 */
function ExecutionSkipCards({ metrics, tips, includeParticipation = false }) {
  const { t } = useLocaleMessages('ui.strategy.');
  const items = useMemo(() => {
    const rows = includeParticipation
      ? [...BASE_SKIP_KEYS, ...PARTICIPATION_SKIP_KEYS]
      : BASE_SKIP_KEYS;
    return rows.map((row) => ({
      key: row.key,
      title: t(row.titleKey, row.titleFb),
    }));
  }, [includeParticipation, t]);

  return (
    <MetricGrid columns={3}>
      {items.map((item) => (
        <MetricCard
          key={item.key}
          title={item.title}
          titleTip={tips?.[item.key]}
          value={countValue(metrics, item.key)}
        />
      ))}
    </MetricGrid>
  );
}

export default ExecutionSkipCards;
