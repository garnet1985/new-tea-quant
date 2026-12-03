import React, { useMemo } from 'react';
import { Button, DataGrid, Dialog, Tag } from 'ui';
import { formatDateTime } from '../../service/format/formatDateTime';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import { unfinishedSessions } from './decisionSessionPick';
import './decisionSessionDialogs.scss';

const LOCALE_PREFIX = 'ui.decision.';

function statusChip(status, t) {
  const completed = status === 'completed';
  return (
    <Tag
      size="sm"
      status={completed ? 'success' : 'warning'}
      variant="outline"
    >
      {completed
        ? t('ui.decision.session.status_done', '已完成')
        : t('ui.decision.session.status_active', '进行中')}
    </Tag>
  );
}

export default function DecisionSessionDialogs({
  panel,
  onClose,
  sessions,
  currentSessionId,
  onSelect,
  onDelete,
  busy,
}) {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const unfinished = useMemo(() => unfinishedSessions(sessions), [sessions]);
  const rows = panel === 'continue' ? unfinished : sessions;
  const current = String(currentSessionId || '').trim();

  const columns = useMemo(() => {
    const base = [
      { field: 'dmId', headerName: '#', width: 72 },
      {
        field: 'status',
        headerName: t('ui.decision.session.col_status', '状态'),
        width: 120,
        renderCell: (params) => statusChip(params.value, t),
      },
      {
        field: 'date',
        headerName: t('ui.decision.session.col_date', '停在'),
        minWidth: 128,
        flex: 0.6,
      },
      {
        field: 'updatedAt',
        headerName: t('ui.decision.session.col_updated', '更新'),
        minWidth: 140,
        flex: 0.8,
        valueFormatter: (params) => formatDateTime(params.value),
      },
    ];
    if (panel === 'continue') {
      return [
        ...base,
        {
          field: 'actions',
          headerName: t('ui.decision.session.col_actions', '操作'),
          sortable: false,
          minWidth: 120,
          flex: 0.5,
          renderCell: (params) => (
            <Button
              variant="primary"
              disabled={busy || params.row.dmId === current}
              onClick={() => onSelect(params.row.dmId)}
            >
              {params.row.dmId === current
                ? t('ui.decision.session.current', '当前')
                : t('ui.decision.session.continue', '继续')}
            </Button>
          ),
        },
      ];
    }
    return [
      ...base,
      {
        field: 'actions',
        headerName: t('ui.decision.session.col_actions', '操作'),
        sortable: false,
        minWidth: 220,
        flex: 1,
        renderCell: (params) => {
          const isCurrent = params.row.dmId === current;
          const completed = params.row.status === 'completed';
          return (
            <div className="ntq-decision-session-actions">
              <Button
                variant="glass"
                disabled={busy || isCurrent}
                onClick={() => onSelect(params.row.dmId)}
              >
                {isCurrent
                  ? t('ui.decision.session.current', '当前')
                  : (completed
                    ? t('ui.decision.session.review', '回看')
                    : t('ui.decision.session.enter', '进入'))}
              </Button>
              <Button
                variant="danger"
                disabled={busy}
                onClick={() => onDelete(params.row)}
              >
                {t('ui.decision.session.delete', '删除')}
              </Button>
            </div>
          );
        },
      },
    ];
  }, [busy, current, onDelete, onSelect, panel, t]);

  return (
    <Dialog
      open={Boolean(panel)}
      onClose={onClose}
      title={(
        <span className="ntq-decision-session-dialog__title">
          <span>
            {panel === 'continue'
              ? t('ui.decision.session.title_continue', '选择要继续的模拟回测')
              : t('ui.decision.session.title_manage', '管理模拟回测')}
          </span>
          <Button variant="ghost" onClick={onClose}>
            {t('ui.decision.session.close', '关闭')}
          </Button>
        </span>
      )}
      size="lg"
    >
      <p className="ntq-muted">
        {panel === 'continue'
          ? t(
            'ui.decision.session.hint_continue',
            '只能选择进行中的模拟回测继续。时钟停在该次回测上次停留的事件点。',
          )
          : t(
            'ui.decision.session.hint_manage',
            '进入或回看会打开该次回测当时的时钟；删除不可恢复。',
          )}
      </p>
      <DataGrid
        autoHeight
        bordered={false}
        rows={rows}
        columns={columns}
        getRowId={(row) => row.id || row.dmId}
        hideFooter
      />
    </Dialog>
  );
}
