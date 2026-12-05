import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Button,
  DataGrid,
  ListToolbar,
  Message,
  SearchField,
  Section,
  Tag,
} from 'ui';
import { showToast } from 'ui/message/toast';
import { PageLayout } from 'ntq-ui';
import {
  fetchDataContractList,
  getDataContractDisplayLabel,
  reloadDataContractCatalog,
} from '../../api/dataContractApi';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import './dataContractListPage.scss';

const LOCALE_PREFIX = 'ui.data_contract.';

/** 约定：满足 → solid；未满足 → outline */
function BoolTag({ value, trueLabel, falseLabel }) {
  return value ? (
    <Tag status="success" variant="solid">{trueLabel}</Tag>
  ) : (
    <Tag status="neutral" variant="outline">{falseLabel}</Tag>
  );
}

function originLabel(origin, t) {
  return String(origin || '').trim().toLowerCase() === 'userspace'
    ? t('ui.data_contract.list.origin_custom', '自定义')
    : t('ui.data_contract.list.origin_system', '系统');
}

function DataContractListPage() {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [rediscovering, setRediscovering] = useState(false);
  const [pageReady, setPageReady] = useState(false);
  const [loadError, setLoadError] = useState('');
  const [nameQuery, setNameQuery] = useState('');
  const [paginationModel, setPaginationModel] = useState({ page: 0, pageSize: 25 });

  const displayRows = useMemo(() => {
    const q = nameQuery.trim().toLowerCase();
    if (!q) return rows;
    return rows.filter((r) => {
      const key = String(r.key || '').toLowerCase();
      const label = String(r.display_name || '').toLowerCase();
      return key.includes(q) || label.includes(q);
    });
  }, [rows, nameQuery]);

  const load = useCallback(() => {
    setLoading(true);
    setLoadError('');
    fetchDataContractList({ page: 1, limit: 500 })
      .then((res) => {
        setRows(Array.isArray(res?.data) ? res.data : []);
      })
      .catch((e) => {
        setRows([]);
        setLoadError(
          e?.message || t('ui.data_contract.list.load_failed', '加载数据契约列表失败'),
        );
      })
      .finally(() => {
        setLoading(false);
        setPageReady(true);
      });
  }, [t]);

  const rediscover = useCallback(() => {
    setRediscovering(true);
    setLoading(true);
    setLoadError('');
    reloadDataContractCatalog({ page: 1, limit: 500 })
      .then((res) => {
        setRows(Array.isArray(res?.data) ? res.data : []);
        const total = Number(res?.total) || 0;
        showToast({
          status: 'success',
          content: t(
            'ui.data_contract.list.rediscover_ok',
            '已重新发现 {total} 个数据契约（无需重启 NTQ）',
            { total },
          ),
        });
      })
      .catch((e) => {
        setLoadError(
          e?.message
          || t('ui.data_contract.list.rediscover_failed', '重新发现数据契约失败'),
        );
      })
      .finally(() => {
        setRediscovering(false);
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

  const yes = t('ui.data_contract.list.yes', '是');
  const no = t('ui.data_contract.list.no', '否');

  const columns = useMemo(() => ([
    {
      field: 'display_name',
      headerName: t('ui.data_contract.list.col_name', '名称'),
      minWidth: 180,
      flex: 0.45,
      valueGetter: (params) => getDataContractDisplayLabel(params.row),
      renderCell: (params) => (
        <span className="data-contract-list-cell-name">
          {params.value || params.row.key}
        </span>
      ),
    },
    {
      field: 'key',
      headerName: t('ui.data_contract.list.col_key', 'Key'),
      minWidth: 220,
      flex: 0.55,
      renderCell: (params) => (
        <span
          className="data-contract-list-key ntq-muted"
          data-ntq-help="data-contract-list-key"
        >
          {params.value}
        </span>
      ),
    },
    {
      field: 'origin',
      headerName: t('ui.data_contract.list.col_origin', '来源'),
      width: 100,
      valueGetter: (params) => originLabel(params.row.origin, t),
      renderCell: (params) => (
        <span data-ntq-help="data-contract-list-origin">
          {params.row.is_custom ? (
            <Tag status="info" variant="outline">{params.value}</Tag>
          ) : (
            <Tag status="neutral" variant="outline">{params.value}</Tag>
          )}
        </span>
      ),
    },
    {
      field: 'is_time_series',
      headerName: t('ui.data_contract.list.col_time_series', '时序'),
      width: 100,
      renderCell: (params) => (
        <span data-ntq-help="data-contract-list-time-series">
          <BoolTag value={Boolean(params.value)} trueLabel={yes} falseLabel={no} />
        </span>
      ),
    },
    {
      field: 'is_per_entity',
      headerName: t('ui.data_contract.list.col_per_entity', '按实体'),
      width: 100,
      renderCell: (params) => (
        <span data-ntq-help="data-contract-list-per-entity">
          <BoolTag value={Boolean(params.value)} trueLabel={yes} falseLabel={no} />
        </span>
      ),
    },
  ]), [no, t, yes]);

  const busy = loading || rediscovering;

  return (
    <PageLayout
      className="data-contract-list-page"
      localePrefix={LOCALE_PREFIX}
      breadcrumbsItems={[{
        label: t('ui.data_contract.list.breadcrumb_advanced', '高级功能'),
        to: '/advanced/tags',
      }]}
      breadcrumbsCurrent={t('ui.data_contract.list.breadcrumb_current', '数据契约')}
      bannerTitle={t('ui.data_contract.list.banner_title', '数据契约')}
      bannerDescription={t(
        'ui.data_contract.list.banner_description',
        '系统与用户扩展合并后的数据契约目录，供策略与特征标签引用数据键。',
      )}
      loading={!pageReady}
      loadingMessage={t('ui.data_contract.list.loading', '正在加载数据契约…')}
    >
      <Section className="data-contract-list-page__stack" gap="md">
        {loadError ? <Message status="error">{loadError}</Message> : null}

        <Section className="data-contract-list-grid" gap="md">
          <ListToolbar
            search={(
              <SearchField
                fluid
                surface="glass"
                placeholder={t('ui.data_contract.list.search_ph', '搜索名称或 Key')}
                label={t('ui.data_contract.list.search_label', '搜索数据契约')}
                value={nameQuery}
                onChange={(e) => setNameQuery(e.target.value)}
              />
            )}
            actions={(
              <span data-ntq-help="data-contract-list-rediscover">
                <Button
                  variant="glass"
                  icon="refresh"
                  onClick={rediscover}
                  disabled={busy}
                >
                  {rediscovering
                    ? t('ui.data_contract.list.rediscovering', '发现中…')
                    : t('ui.data_contract.list.rediscover', '重新发现')}
                </Button>
              </span>
            )}
          />

          <div className="data-contract-list-grid-body">
            <DataGrid
              autoHeight
              rows={displayRows}
              columns={columns}
              loading={busy}
              pageSizeOptions={[10, 25, 50, 100]}
              paginationModel={paginationModel}
              onPaginationModelChange={setPaginationModel}
              getRowId={(row) => row.id}
            />
          </div>
        </Section>
      </Section>
    </PageLayout>
  );
}

export default DataContractListPage;
