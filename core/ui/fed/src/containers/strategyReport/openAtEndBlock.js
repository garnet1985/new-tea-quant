import React from 'react';
import { Accordion, MetricCard, MetricGrid } from 'ui';
import ReportBlock from 'ntq-ui/reportBlock';
import { formatReportMoney } from './lib/formatReportMoney';

function OpenAtEndBlock({ book, kind, t }) {
  if (!book || typeof book !== 'object') return null;
  const openCount = Number(book.openCount);
  const entryCount = Number(book.entryCount);
  if (!Number.isFinite(openCount)) return null;
  const heads = Array.isArray(book.heads) ? book.heads : [];
  const showMarks = kind === 'price';
  const showMoney = kind === 'portfolio';
  const showMarkPnl = showMoney && heads.some((row) => row.markPnl != null);

  return (
    <ReportBlock
      title={t('ui.strategy.report.open_at_end.title', '期末未平仓')}
      tip={t(
        'ui.strategy.report.open_at_end.tip',
        '回测结束时仍持有的仓位，按最后收盘价盯市。不计入胜率和已实现盈亏。',
      )}
    >
      <MetricGrid>
        <MetricCard
          title={t('ui.strategy.report.open_at_end.count', '未平仓 / 入场')}
          value={`${openCount.toLocaleString()} / ${Number.isFinite(entryCount) ? entryCount.toLocaleString() : '—'} (${book.openRatioPct}%)`}
        />
        <MetricCard
          title={t('ui.strategy.report.open_at_end.days', '仍持有天数')}
          value={t(
            'ui.strategy.report.open_at_end.days_val',
            '中位 {median} 天 · 最长 {max} 天',
            { median: book.medianDays, max: book.maxDays },
          )}
        />
        {showMarks ? (
          <MetricCard
            title={t('ui.strategy.report.open_at_end.mark', '盯市（未成交）')}
            value={t(
              'ui.strategy.report.open_at_end.mark_val',
              '涨 {up} / 跌 {down} · 中位 {roi}%',
              { up: book.markUpCount, down: book.markDownCount, roi: book.medianMarkRoiPct },
            )}
          />
        ) : null}
        {showMoney ? (
          <MetricCard
            title={t('ui.strategy.report.open_at_end.unrealized', '未实现盈亏')}
            value={formatReportMoney(book.unrealizedPnl)}
            hint={t(
              'ui.strategy.report.open_at_end.unrealized_hint',
              '占最终资产 {n}%',
              { n: book.unrealizedEquityPct },
            )}
          />
        ) : null}
      </MetricGrid>
      {heads.length ? (
        <Accordion
          variant="nested"
          defaultExpanded={false}
          className="ntq-report-open-book-accordion"
          title={t(
            'ui.strategy.report.open_at_end.list',
            '持仓明细（{n}）',
            { n: heads.length },
          )}
        >
          <table className="ntq-report-open-book">
            <thead>
              <tr>
                <th>{t('ui.strategy.report.open_at_end.col_stock', '股票')}</th>
                <th>{t('ui.strategy.report.open_at_end.col_days', '已持有')}</th>
                {showMarks ? <th>{t('ui.strategy.report.open_at_end.col_roi', '盯市收益率')}</th> : null}
                {showMarkPnl ? (
                  <th>{t('ui.strategy.report.open_at_end.col_pnl', '盯市盈亏')}</th>
                ) : null}
              </tr>
            </thead>
            <tbody>
              {heads.map((row) => (
                <tr key={`${row.entityId}-${row.days}`}>
                  <td>{row.entityId || '—'}</td>
                  <td>{t('ui.strategy.report.fmt.days', '{n} 天', { n: row.days })}</td>
                  {showMarks ? (
                    <td>{row.markRoiPct == null ? '—' : `${row.markRoiPct}%`}</td>
                  ) : null}
                  {showMarkPnl ? (
                    <td>{row.markPnl == null ? '—' : formatReportMoney(row.markPnl)}</td>
                  ) : null}
                </tr>
              ))}
            </tbody>
          </table>
        </Accordion>
      ) : null}
    </ReportBlock>
  );
}

export default OpenAtEndBlock;
