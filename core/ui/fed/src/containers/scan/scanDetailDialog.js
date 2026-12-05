import React, { useMemo } from 'react';
import { Button, DataGrid, Dialog } from 'ui';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import {
  OpportunityDetailMeta,
  buildOpportunityColumns,
  formatSessionSummaryLine,
  mapOpportunityRow,
} from './presenterScanReport';
import {
  formatStrategyVersionLabel,
  readOpportunityCount,
  readWorkbenchVersion,
} from './scanHelpers';

const LOCALE_PREFIX = 'ui.scan.';

/** 机会明细弹层。 */
export default function ScanDetailDialog({
  open,
  onClose,
  detailPresenterUi,
  detailPayload,
  detailStrategyName,
  detailPresenterHistory,
}) {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const strategyVersion = formatStrategyVersionLabel(readWorkbenchVersion(detailPayload))
    || String(detailPayload?.strategy_version || detailPayload?.strategyVersion || '').trim();

  const columns = useMemo(
    () => buildOpportunityColumns({
      withPresenter: Boolean(detailPresenterUi),
      t,
    }),
    [detailPresenterUi, t],
  );

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title={t('ui.scan.detail.title', '机会明细')}
      size="lg"
      maxWidth={detailPresenterUi ? 'lg' : 'md'}
      className="scan-detail-dialog"
      actions={(
        <Button variant="glass" onClick={onClose}>
          {t('ui.scan.detail.close', '关闭')}
        </Button>
      )}
    >
      <div className="scan-detail__body">
        {detailPayload ? (
          <>
            <OpportunityDetailMeta
              strategyName={detailStrategyName}
              strategyVersion={strategyVersion}
              scanDate={detailPayload?.date || detailPayload?.scan_date}
              opportunityCount={(() => {
                const n = readOpportunityCount(detailPayload);
                if (n != null) return n;
                const ops = detailPayload?.opportunities;
                return Array.isArray(ops) ? ops.length : null;
              })()}
              presenterLine={
                detailPresenterUi && !detailPresenterHistory.error
                  ? (formatSessionSummaryLine(detailPresenterHistory.sessionSummary, t)
                    || t(
                      'ui.scan.detail.no_presenter',
                      '（无 price 层 overall_report / 尚未回测）',
                    ))
                  : ''
              }
              presenterError={
                detailPresenterUi ? detailPresenterHistory.error : ''
              }
              t={t}
            />
            <div className="scan-detail__grid">
              <DataGrid
                rows={(() => {
                  const byStock = detailPresenterUi ? detailPresenterHistory.byStock : {};
                  const ops = Array.isArray(detailPayload?.opportunities)
                    ? detailPayload.opportunities
                    : null;
                  if (ops) {
                    return ops.map((o, idx) => mapOpportunityRow(o, idx, byStock));
                  }
                  const list = Array.isArray(detailPayload?.summary?.stocks_with_opportunities)
                    ? detailPayload.summary.stocks_with_opportunities
                    : [];
                  return list.map((code, idx) => mapOpportunityRow(
                    { stock_id: code },
                    idx,
                    byStock,
                  ));
                })()}
                columns={columns}
                getRowHeight={() => 'auto'}
                pageSizeOptions={[10, 25, 50]}
                initialState={{
                  pagination: { paginationModel: { page: 0, pageSize: 10 } },
                }}
              />
            </div>
          </>
        ) : (
          <p className="ntq-muted">{t('ui.scan.detail.empty', '暂无明细。')}</p>
        )}
      </div>
    </Dialog>
  );
}
