import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Autocomplete,
  Button,
  Checkbox,
  DataGrid,
  Dialog,
  ListToolbar,
  Message,
  SearchField,
  Section,
  useGridApiRef,
} from 'ui';
import { PageLayout } from 'ntq-ui';
import {
  fetchDashboardIndicators,
  fetchDashboardStocks,
} from 'api/dashboardApi';
import { formatCalendarDate } from 'service/format/formatDateTime';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import DashboardChartDialog from './dashboardChartDialog';
import DashboardFinanceDialog from './dashboardFinanceDialog';
import './dashboardPage.scss';

const LOCALE_PREFIX = 'ui.dashboard.';

const MARKET_CODES = ['SH', 'SZ', 'BJ'];

const MARKET_LABEL_KEYS = {
  SH: 'ui.dashboard.list.market_sh',
  SZ: 'ui.dashboard.list.market_sz',
  BJ: 'ui.dashboard.list.market_bj',
};

const MARKET_LABEL_FALLBACKS = {
  SH: '沪市',
  SZ: '深市',
  BJ: '北交所',
};

const EMPTY_FILTERS = {
  markets: [],
  boards: [],
  industries: [],
  areas: [],
};

function dash(value) {
  const text = String(value || '').trim();
  return text || '—';
}

function uniqueSorted(rows, key) {
  const values = new Set();
  rows.forEach((row) => {
    const text = String(row?.[key] || '').trim();
    if (text) values.add(text);
  });
  return [...values].sort((a, b) => a.localeCompare(b, 'zh'));
}

function selectedCount(filters) {
  return (
    filters.markets.length
    + filters.boards.length
    + filters.industries.length
    + filters.areas.length
  );
}

function matchesFilters(row, filters) {
  if (filters.markets.length && !filters.markets.includes(String(row.market || '').toUpperCase())) {
    return false;
  }
  if (filters.boards.length && !filters.boards.includes(String(row.board || '').trim())) {
    return false;
  }
  if (filters.industries.length && !filters.industries.includes(String(row.industry || '').trim())) {
    return false;
  }
  if (filters.areas.length && !filters.areas.includes(String(row.area || '').trim())) {
    return false;
  }
  return true;
}

function toggleValue(list, value) {
  return list.includes(value) ? list.filter((item) => item !== value) : [...list, value];
}

function keepKnown(selected, options) {
  const allowed = new Set(options);
  return selected.filter((item) => allowed.has(item));
}

function DashboardListPage() {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [pageReady, setPageReady] = useState(false);
  const [loadError, setLoadError] = useState('');
  const [nameQuery, setNameQuery] = useState('');
  const [includeDelisted, setIncludeDelisted] = useState(false);
  const [filters, setFilters] = useState(EMPTY_FILTERS);
  const [filterOpen, setFilterOpen] = useState(false);
  const [paginationModel, setPaginationModel] = useState({ page: 0, pageSize: 25 });
  const [indicatorOptions, setIndicatorOptions] = useState([]);
  const [maxIndicators, setMaxIndicators] = useState(5);
  const [activeStock, setActiveStock] = useState(null);
  const [chartNavRows, setChartNavRows] = useState([]);
  const [financeStock, setFinanceStock] = useState(null);
  const chartApiRef = useGridApiRef();

  const marketText = useCallback((row) => {
    const code = String(row?.market || '').trim().toUpperCase();
    const key = MARKET_LABEL_KEYS[code];
    if (key) return t(key, MARKET_LABEL_FALLBACKS[code]);
    return dash(row?.marketLabel);
  }, [t]);

  const load = useCallback(() => {
    setLoading(true);
    setLoadError('');
    Promise.all([
      fetchDashboardStocks({ includeDelisted }),
      fetchDashboardIndicators(),
    ])
      .then(([stocks, catalog]) => {
        setRows(stocks.map((item) => ({ ...item, id: item.id })));
        setIndicatorOptions(catalog.items);
        setMaxIndicators(catalog.maxIndicators);
      })
      .catch((err) => {
        setRows([]);
        setLoadError(err?.message || t('ui.dashboard.list.load_failed', '加载股票列表失败'));
      })
      .finally(() => {
        setLoading(false);
        setPageReady(true);
      });
  }, [includeDelisted, t]);

  useEffect(() => {
    load();
  }, [load]);

  const boardOptions = useMemo(() => uniqueSorted(rows, 'board'), [rows]);
  const industryOptions = useMemo(() => uniqueSorted(rows, 'industry'), [rows]);
  const areaOptions = useMemo(() => uniqueSorted(rows, 'area'), [rows]);

  useEffect(() => {
    setFilters((current) => ({
      markets: keepKnown(current.markets, MARKET_CODES),
      boards: keepKnown(current.boards, boardOptions),
      industries: keepKnown(current.industries, industryOptions),
      areas: keepKnown(current.areas, areaOptions),
    }));
  }, [boardOptions, industryOptions, areaOptions]);

  const filterCount = selectedCount(filters);

  useEffect(() => {
    setPaginationModel((m) => ({ ...m, page: 0 }));
  }, [nameQuery, includeDelisted, filters]);

  const displayRows = useMemo(() => {
    const q = nameQuery.trim().toLowerCase();
    return rows.filter((row) => {
      if (!matchesFilters(row, filters)) return false;
      if (!q) return true;
      const hay = [
        row.id,
        row.name,
        marketText(row),
        row.board,
        row.industry,
        row.area,
      ].map((part) => String(part || '').toLowerCase());
      return hay.some((part) => part.includes(q));
    });
  }, [rows, nameQuery, filters, marketText]);

  const openChart = useCallback((row) => {
    const sorted = chartApiRef.current?.getSortedRows?.();
    setChartNavRows(Array.isArray(sorted) ? sorted : displayRows);
    setActiveStock(row);
  }, [chartApiRef, displayRows]);

  const columns = useMemo(() => ([
    {
      field: 'name',
      headerName: t('ui.dashboard.list.col_stock', '股票'),
      minWidth: 132,
      maxWidth: 168,
      flex: 0.22,
      valueGetter: (params) => `${params.row.name || ''} ${params.row.id || ''}`.trim(),
      renderCell: (params) => (
        <div className="ntq-dashboard-stock-cell">
          <span className="ntq-dashboard-stock-cell__name">{params.row.name}</span>
          <span className="ntq-dashboard-stock-cell__id ntq-muted">
            {params.row.id}
            {params.row.listStatus === 'D'
              ? ` · ${t('ui.dashboard.list.status_delisted', '退市')}`
              : ''}
          </span>
        </div>
      ),
    },
    {
      field: 'lastDate',
      headerName: t('ui.dashboard.list.col_cutoff', '数据截止'),
      minWidth: 108,
      flex: 0.14,
      renderCell: (params) => dash(formatCalendarDate(params.row.lastDate)),
    },
    {
      field: 'market',
      headerName: t('ui.dashboard.list.col_market', '市场'),
      minWidth: 72,
      flex: 0.12,
      valueGetter: (params) => marketText(params.row),
      renderCell: (params) => marketText(params.row),
    },
    {
      field: 'board',
      headerName: t('ui.dashboard.list.col_board', '板块'),
      minWidth: 80,
      flex: 0.12,
      renderCell: (params) => dash(params.row.board),
    },
    {
      field: 'industry',
      headerName: t('ui.dashboard.list.col_industry', '类别'),
      minWidth: 88,
      flex: 0.14,
      renderCell: (params) => dash(params.row.industry),
    },
    {
      field: 'area',
      headerName: t('ui.dashboard.list.col_area', '地域'),
      minWidth: 72,
      flex: 0.1,
      renderCell: (params) => dash(params.row.area),
    },
    {
      field: 'data',
      headerName: t('ui.dashboard.list.col_data', '数据'),
      minWidth: 200,
      flex: 0.38,
      sortable: false,
      filterable: false,
      renderCell: (params) => (
        <div className="ntq-dashboard-data-cell">
          <Button
            variant="glass"
            size="small"
            onClick={(event) => {
              event.stopPropagation();
              openChart(params.row);
            }}
          >
            {t('ui.dashboard.list.open', '看K线')}
          </Button>
          <Button
            variant="glass"
            size="small"
            onClick={(event) => {
              event.stopPropagation();
              setFinanceStock(params.row);
            }}
          >
            {t('ui.dashboard.list.open_finance', '财报')}
          </Button>
        </div>
      ),
    },
  ]), [openChart, t, marketText]);

  const industrySelectOptions = useMemo(
    () => industryOptions.map((value) => ({ value, label: value })),
    [industryOptions],
  );
  const areaSelectOptions = useMemo(
    () => areaOptions.map((value) => ({ value, label: value })),
    [areaOptions],
  );

  return (
    <PageLayout
      className="ntq-dashboard-list-page"
      localePrefix={LOCALE_PREFIX}
      breadcrumbsItems={[
        {
          label: t('ui.dashboard.list.breadcrumb_advanced', '高级功能'),
          to: '/advanced/tags',
        },
      ]}
      breadcrumbsCurrent={t('ui.dashboard.list.breadcrumb_current', '数据看板')}
      bannerTitle={t('ui.dashboard.list.banner_title', '数据看板')}
      bannerDescription={t(
        'ui.dashboard.list.banner_description',
        '查看本机已入库的股票、K 线和财报。默认只列在市股票。点「看K线」打开全屏图，点「财报」查看各期指标。',
      )}
      loading={!pageReady}
      loadingMessage={t('ui.dashboard.list.loading', '正在加载股票列表…')}
    >
      <Section className="ntq-dashboard-list-page__stack" gap="md">
        {loadError ? <Message status="error">{loadError}</Message> : null}
        <ListToolbar
          search={(
            <div className="ntq-dashboard-list-toolbar-search">
              <SearchField
                fluid
                surface="glass"
                placeholder={t('ui.dashboard.list.search_ph', '搜索代码或名称')}
                label={t('ui.dashboard.list.search_label', '搜索股票')}
                value={nameQuery}
                onChange={(e) => setNameQuery(e.target.value)}
              />
              <Checkbox
                label={t('ui.dashboard.list.include_delisted', '包含已退市股票')}
                checked={includeDelisted}
                onChange={(e) => setIncludeDelisted(e.target.checked)}
              />
            </div>
          )}
          actions={(
            <>
              <Button
                variant="glass"
                onClick={() => setFilterOpen(true)}
              >
                {filterCount
                  ? t('ui.dashboard.list.filter_active', '过滤（{n}）', { n: filterCount })
                  : t('ui.dashboard.list.filter', '过滤')}
              </Button>
              <Button variant="glass" icon="refresh" onClick={load} disabled={loading}>
                {t('ui.dashboard.list.refresh', '刷新')}
              </Button>
            </>
          )}
        />
        <DataGrid
          apiRef={chartApiRef}
          rows={displayRows}
          columns={columns}
          loading={loading}
          paginationModel={paginationModel}
          onPaginationModelChange={setPaginationModel}
          pageSizeOptions={[25, 50, 100]}
          disableRowSelectionOnClick
          cellLayout="wrap"
          getRowHeight={() => 'auto'}
          onRowClick={(params) => openChart(params.row)}
        />
      </Section>
      <Dialog
        open={filterOpen}
        onClose={() => setFilterOpen(false)}
        title={t('ui.dashboard.list.filter_title', '过滤股票')}
        size="md"
        className="ntq-dashboard-filter-dialog"
        actions={(
          <>
            <Button
              variant="ghost"
              onClick={() => setFilters(EMPTY_FILTERS)}
              disabled={!filterCount}
            >
              {t('ui.dashboard.list.filter_clear', '清空')}
            </Button>
            <Button variant="primary" onClick={() => setFilterOpen(false)}>
              {t('ui.dashboard.list.filter_done', '完成')}
            </Button>
          </>
        )}
      >
        <div className="ntq-dashboard-filter">
          <div className="ntq-dashboard-filter__group">
            <div className="ntq-dashboard-filter__label">{t('ui.dashboard.list.col_market', '市场')}</div>
            <div className="ntq-dashboard-filter__checks">
              {MARKET_CODES.map((code) => (
                <Checkbox
                  key={code}
                  label={t(MARKET_LABEL_KEYS[code], MARKET_LABEL_FALLBACKS[code])}
                  checked={filters.markets.includes(code)}
                  onChange={() => setFilters((current) => ({
                    ...current,
                    markets: toggleValue(current.markets, code),
                  }))}
                />
              ))}
            </div>
          </div>
          <div className="ntq-dashboard-filter__group">
            <div className="ntq-dashboard-filter__label">{t('ui.dashboard.list.col_board', '板块')}</div>
            <div className="ntq-dashboard-filter__checks">
              {boardOptions.map((board) => (
                <Checkbox
                  key={board}
                  label={board}
                  checked={filters.boards.includes(board)}
                  onChange={() => setFilters((current) => ({
                    ...current,
                    boards: toggleValue(current.boards, board),
                  }))}
                />
              ))}
            </div>
          </div>
          <Autocomplete
            multiple
            maxWidth={false}
            surface="glass"
            label={t('ui.dashboard.list.col_industry', '类别')}
            placeholder={t('ui.dashboard.list.filter_search_industry', '搜索类别')}
            options={industrySelectOptions}
            value={filters.industries}
            onChange={(e) => setFilters((current) => ({
              ...current,
              industries: Array.isArray(e.target.value) ? e.target.value : [],
            }))}
          />
          <Autocomplete
            multiple
            maxWidth={false}
            surface="glass"
            label={t('ui.dashboard.list.col_area', '地域')}
            placeholder={t('ui.dashboard.list.filter_search_area', '搜索地域')}
            options={areaSelectOptions}
            value={filters.areas}
            onChange={(e) => setFilters((current) => ({
              ...current,
              areas: Array.isArray(e.target.value) ? e.target.value : [],
            }))}
          />
        </div>
      </Dialog>
      <DashboardChartDialog
        open={Boolean(activeStock)}
        stock={activeStock}
        navRows={chartNavRows}
        onSelectStock={setActiveStock}
        indicatorOptions={indicatorOptions}
        maxIndicators={maxIndicators}
        onClose={() => {
          setActiveStock(null);
          setChartNavRows([]);
        }}
      />
      <DashboardFinanceDialog
        open={Boolean(financeStock)}
        stock={financeStock}
        onClose={() => setFinanceStock(null)}
      />
    </PageLayout>
  );
}

export default DashboardListPage;
