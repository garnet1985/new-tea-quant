import React, { useMemo } from 'react';
import MetricCard from 'ui/metric/metricCard';
import MetricGrid from 'ui/metric/metricGrid';
import ReportBlock from 'ntq-ui/reportBlock';
import { buildEnumMetricTips } from '../reportMetricTips';
import ReportUnavailableHint from '../reportUnavailableHint';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';

function StockEnumDetailReport({ metrics }) {
  const { t } = useLocaleMessages('ui.strategy.');
  const metricTips = useMemo(() => buildEnumMetricTips(t), [t]);
  const avail = metrics?._availability ?? {};

  if (!metrics || typeof metrics !== 'object') {
    return <ReportUnavailableHint />;
  }

  const hasAny = avail.overview || avail.tradability || avail.timing;
  if (!hasAny) {
    return <ReportUnavailableHint />;
  }

  return (
    <ReportBlock
      title={t('ui.strategy.report.enum.sec_overview_stock', '机会盘点统计')}
      tip={t(
        'ui.strategy.report.tip.enum.single_stock',
        '该股在机会盘点阶段的汇总指标；触发日在上方 K 线图中标注。',
      )}
    >
      <MetricGrid>
        {avail.overview ? (
          <>
            <MetricCard
              title={t('ui.strategy.report.enum.total_ops', '机会总数')}
              titleTip={metricTips.totalOpportunities}
              value={t(
                'ui.strategy.report.fmt.count_unit',
                '{n} 个',
                { n: metrics.totalOpportunities.toLocaleString() },
              )}
            />
            <MetricCard
              title={t('ui.strategy.report.enum.completeness', '机会完整度')}
              titleTip={metricTips.completeness}
              value={`${metrics.completedCount.toLocaleString()} / ${metrics.totalOpportunities.toLocaleString()} (${metrics.completedRatio}%)`}
            />
            {avail.winRate ? (
              <MetricCard
                title={t('ui.strategy.report.enum.win_rate', '机会胜率')}
                titleTip={metricTips.winRate}
                value={`${metrics.winRate}%`}
                hint={t(
                  'ui.strategy.report.enum.win_rate_hint',
                  '{win} 胜 / {loss} 负（共 {n} 笔已完成）',
                  {
                    win: metrics.winCount,
                    loss: metrics.lossCount,
                    n: metrics.winRateSampleCount,
                  },
                )}
              />
            ) : null}
          </>
        ) : null}

        {avail.tradability ? (
          <>
            <MetricCard
              title={t('ui.strategy.report.enum.limit_up_buy', '涨停无法买入')}
              titleTip={metricTips.limitUpBuy}
              value={`${metrics.buyAtLimitUpCount.toLocaleString()} / ${metrics.buyTradabilitySampleCount.toLocaleString()}`}
              hint={t(
                'ui.strategy.report.fmt.ratio_pct',
                '占比 {n}%',
                { n: metrics.limitUpBuyRatio },
              )}
            />
            <MetricCard
              title={t('ui.strategy.report.enum.limit_down_sell', '跌停无法卖出')}
              titleTip={metricTips.limitDownSell}
              value={`${metrics.sellAtLimitDownCount.toLocaleString()} / ${metrics.sellTradabilitySampleCount.toLocaleString()}`}
              hint={t(
                'ui.strategy.report.fmt.ratio_pct',
                '占比 {n}%',
                { n: metrics.limitDownSellRatio },
              )}
            />
          </>
        ) : null}

        {avail.timing ? (
          <>
            <MetricCard
              title={t('ui.strategy.report.enum.mean_duration', '平均每股机会持续（天）')}
              titleTip={metricTips.meanDuration}
              value={t('ui.strategy.report.fmt.days', '{n} 天', { n: metrics.meanDuration })}
            />
            <MetricCard
              title={t('ui.strategy.report.enum.dispersion', '机会分散度')}
              titleTip={metricTips.dispersion}
              value={Number.isFinite(Number(metrics.stdGap))
                ? t('ui.strategy.report.enum.std_gap', '标准差 {n} 天', { n: metrics.stdGap })
                : '—'}
              hint={[
                Number.isFinite(Number(metrics.cv))
                  ? t('ui.strategy.report.enum.cv', '变异系数 {n}', { n: metrics.cv })
                  : null,
                (metrics.dispersionConclusion && String(metrics.dispersionConclusion).trim()) || null,
              ].filter(Boolean).join(' · ') || undefined}
            />
          </>
        ) : null}
      </MetricGrid>
    </ReportBlock>
  );
}

export default StockEnumDetailReport;
