import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link as RouterLink, useNavigate } from 'react-router-dom';
import {
  Button,
  DataGrid,
  Dialog,
  ListToolbar,
  Message,
  SearchField,
  Section,
  Tag,
  TextField,
} from 'ui';
import { showToast } from 'ui/message/toast';
import { PageLayout } from 'ntq-ui';
import {
  fetchSeriesRelationList,
  getSeriesRelationPath,
} from 'api/seriesRelationApi';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import { localizedText } from './seriesRelationConstants';
import './seriesRelationPage.scss';

const LOCALE_PREFIX = 'ui.series_relation.';

function SeriesRelationListPage() {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const navigate = useNavigate();
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [pageReady, setPageReady] = useState(false);
  const [loadError, setLoadError] = useState('');
  const [nameQuery, setNameQuery] = useState('');
  const [paginationModel, setPaginationModel] = useState({ page: 0, pageSize: 25 });

  const [newOpen, setNewOpen] = useState(false);
  const [newKey, setNewKey] = useState('');
  const [newDisplayName, setNewDisplayName] = useState('');

  const load = useCallback(() => {
    setLoading(true);
    setLoadError('');
    fetchSeriesRelationList({ page: 1, limit: 500 })
      .then((res) => {
        setRows(
          (res.data || []).map((item) => ({
            ...item,
            id: item.key,
          })),
        );
      })
      .catch((err) => {
        setRows([]);
        setLoadError(err?.message || t('ui.series_relation.list.load_failed', '加载走势关联列表失败'));
      })
      .finally(() => {
        setLoading(false);
        setPageReady(true);
      });
  }, [t]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    setPaginationModel((m) => ({ ...m, page: 0 }));
  }, [nameQuery]);

  const displayRows = useMemo(() => {
    const q = nameQuery.trim().toLowerCase();
    if (!q) return rows;
    return rows.filter((r) => {
      const key = String(r.key || '').toLowerCase();
      const label = localizedText(r.display_name).toLowerCase();
      return key.includes(q) || label.includes(q);
    });
  }, [rows, nameQuery]);

  const enterScene = useCallback((key, state) => {
    if (!key) return;
    navigate(getSeriesRelationPath(key), { state: state || undefined });
  }, [navigate]);

  const confirmNew = () => {
    const key = String(newKey || '').trim();
    if (!key) {
      showToast({
        status: 'error',
        content: t('ui.series_relation.list.toast_key_required', '请填写场景标识'),
      });
      return;
    }
    setNewOpen(false);
    enterScene(key, {
      isNew: true,
      display_name: String(newDisplayName || '').trim() || key,
    });
  };

  const columns = useMemo(() => ([
    {
      field: 'display_name',
      headerName: t('ui.series_relation.list.col_name', '名称'),
      minWidth: 200,
      flex: 0.5,
      renderCell: (params) => (
        <RouterLink
          to={getSeriesRelationPath(params.row.key)}
          className="ntq-srel-list-link"
        >
          {localizedText(params.value, params.row.key) || params.row.key}
        </RouterLink>
      ),
    },
    {
      field: 'key',
      headerName: 'Key',
      minWidth: 180,
      flex: 0.4,
      renderCell: (params) => (
        <span className="ntq-srel-list-key ntq-muted">{params.value}</span>
      ),
    },
    {
      field: 'has_results',
      headerName: t('ui.series_relation.list.col_results', '结果'),
      width: 110,
      renderCell: (params) => (
        // 约定：有结果 solid；尚未计算 outline
        params.value ? (
          <Tag status="success" variant="solid">
            {t('ui.series_relation.list.tag_has_results', '有结果')}
          </Tag>
        ) : (
          <Tag status="neutral" variant="outline">
            {t('ui.series_relation.list.tag_no_results', '尚未计算')}
          </Tag>
        )
      ),
    },
    {
      field: 'actions',
      headerName: '',
      width: 120,
      sortable: false,
      filterable: false,
      renderCell: (params) => (
        <Button
          variant="ghost"
          icon="chevronRight"
          iconPlacement="end"
          iconSize="sm"
          component={RouterLink}
          to={getSeriesRelationPath(params.row.key)}
          className="ntq-srel-list-enter"
        >
          {t('ui.series_relation.list.enter', '进入')}
        </Button>
      ),
    },
  ]), [t]);

  return (
    <PageLayout
      className="ntq-srel-list-page"
      localePrefix={LOCALE_PREFIX}
      breadcrumbsItems={[
        {
          label: t('ui.series_relation.list.breadcrumb_advanced', '高级功能'),
          to: '/advanced/tags',
        },
      ]}
      breadcrumbsCurrent={t('ui.series_relation.list.breadcrumb_current', '走势关联')}
      bannerTitle={t('ui.series_relation.list.banner_title', '走势关联')}
      bannerDescription={t(
        'ui.series_relation.list.banner_description',
        '对比多条时间序列，观察它们是同涨同跌、谁先谁后，以及相关程度。',
      )}
      loading={!pageReady}
      loadingMessage={t('ui.series_relation.list.loading', '正在加载走势关联…')}
    >
      <Section className="ntq-srel-list-page__stack" gap="md">
        {loadError ? <Message status="error">{loadError}</Message> : null}

        <Section className="ntq-srel-list-grid" gap="md">
          <ListToolbar
            search={(
              <SearchField
                fluid
                surface="glass"
                placeholder={t('ui.series_relation.list.search_ph', '搜索名称或 Key')}
                label={t('ui.series_relation.list.search_label', '搜索走势关联')}
                value={nameQuery}
                onChange={(e) => setNameQuery(e.target.value)}
              />
            )}
            actions={(
              <>
                <span data-ntq-help="series-relation-list-refresh">
                  <Button
                    variant="glass"
                    icon="refresh"
                    onClick={load}
                    disabled={loading}
                  >
                    {t('ui.series_relation.list.refresh', '刷新')}
                  </Button>
                </span>
                <span data-ntq-help="series-relation-list-create">
                  <Button
                    variant="primary"
                    icon="add"
                    onClick={() => {
                      setNewKey('');
                      setNewDisplayName('');
                      setNewOpen(true);
                    }}
                  >
                    {t('ui.series_relation.list.create', '新建')}
                  </Button>
                </span>
              </>
            )}
          />

          <div className="ntq-srel-list-grid-body">
            <DataGrid
              autoHeight
              rows={displayRows}
              columns={columns}
              loading={loading}
              pageSizeOptions={[10, 25, 50]}
              paginationModel={paginationModel}
              onPaginationModelChange={setPaginationModel}
              getRowId={(row) => row.id}
              onRowDoubleClick={(params) => enterScene(params.row.key)}
            />
          </div>
        </Section>
      </Section>

      <Dialog
        open={newOpen}
        onClose={() => setNewOpen(false)}
        title={t('ui.series_relation.list.dialog_title', '新建走势关联场景')}
        size="sm"
        actions={(
          <>
            <Button variant="ghost" onClick={() => setNewOpen(false)}>
              {t('ui.series_relation.list.cancel', '取消')}
            </Button>
            <Button variant="primary" onClick={confirmNew}>
              {t('ui.series_relation.list.confirm', '创建')}
            </Button>
          </>
        )}
      >
        <Section gap="md">
          <TextField
            label={t('ui.series_relation.list.field_key', '场景标识')}
            value={newKey}
            onChange={(e) => setNewKey(e.target.value)}
            placeholder={t('ui.series_relation.list.field_key_ph', '如 banks_vs_macro')}
            maxWidth={false}
            surface="glass"
            autoFocus
          />
          <TextField
            label={t('ui.series_relation.list.field_display_name', '显示名（可选）')}
            value={newDisplayName}
            onChange={(e) => setNewDisplayName(e.target.value)}
            maxWidth={false}
            surface="glass"
          />
        </Section>
      </Dialog>
    </PageLayout>
  );
}

export default SeriesRelationListPage;
