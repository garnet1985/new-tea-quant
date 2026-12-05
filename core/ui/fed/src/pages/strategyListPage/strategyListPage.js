import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link as RouterLink, useNavigate, useSearchParams } from 'react-router-dom';
import {
  Button,
  CategoryChipStrip,
  CountBadge,
  DataGrid,
  HelpTooltip,
  Icon,
  ListToolbar,
  Loading,
  Message,
  SearchField,
  Section,
  Switch,
  Tag,
} from 'ui';
import { showToast } from 'ui/message/toast';
import { PageLayout } from 'ntq-ui';
import {
  downloadStrategyPackage,
  fetchStrategyList,
  getStrategyDesignPath,
  getStrategyDisplayLabel,
  setStrategyEnabled,
} from '../../api/strategyApi';
import {
  formatStrategyCategoryLabel,
  groupStrategiesByCategory,
  readStrategyListCategoryQuery,
  STRATEGY_LIST_CATEGORY_PARAM,
} from 'containers/strategyCategory';
import StrategyPackageImportDialog from '../../containers/strategyPackageImport';
import StrategyDisclaimer from 'containers/strategyDisclaimer';
import {
  buildStrategyDesignNavState,
  STRATEGY_DESIGN_DEFAULT_STEP,
} from 'containers/strategyDesign';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import './strategyListPage.scss';

/**
 * @param {object} props
 * @param {string} [props.listBasePath] 列表页路由（面包屑）
 * @param {(name: string) => string} [props.getEnterPath] 进入单策略调试页
 * @param {string} [props.navLabel] 主导航/面包屑标签
 * @param {string} [props.bannerTitle]
 * @param {string} [props.bannerDescription]
 */
const LOCALE_PREFIX = 'ui.strategy.';

/** 列表进入固定机会盘点；不带 step 会恢复 session 里上次停留的步。 */
function defaultEnterPath(name) {
  return getStrategyDesignPath(name, STRATEGY_DESIGN_DEFAULT_STEP);
}

function StrategyListPage({
  listBasePath = '/strategy-design',
  getEnterPath = defaultEnterPath,
  navLabel,
  bannerTitle,
  bannerDescription,
}) {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const resolvedNav = navLabel ?? t('ui.strategy.design.nav_label', '制定策略');
  const resolvedBannerTitle = bannerTitle ?? t('ui.strategy.list.banner_title', '所有策略');
  const resolvedBannerDescription = bannerDescription ?? t(
    'ui.strategy.list.banner_description',
    '显示当前所有策略，可以在表格内选择一个进行参数调试与分步回测。',
  );
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [pageReady, setPageReady] = useState(false);
  const [loadError, setLoadError] = useState(null);
  const [nameQuery, setNameQuery] = useState('');
  const [importOpen, setImportOpen] = useState(false);
  const [exportingName, setExportingName] = useState('');
  const [togglingName, setTogglingName] = useState('');

  const categoryQuery = readStrategyListCategoryQuery(searchParams);
  const selectedChipRef = useRef(null);

  const catalogGroups = useMemo(
    () => groupStrategiesByCategory(rows),
    [rows],
  );

  const categoryFilteredRows = useMemo(() => {
    if (!categoryQuery) return rows;
    const match = catalogGroups.find((g) => g.queryValue === categoryQuery);
    return match ? match.rows : [];
  }, [rows, categoryQuery, catalogGroups]);

  const catalogHasSelectedCategory = Boolean(
    !categoryQuery || catalogGroups.some((g) => g.queryValue === categoryQuery),
  );

  const displayRows = useMemo(() => {
    const q = nameQuery.trim().toLowerCase();
    if (!q) return categoryFilteredRows;
    return categoryFilteredRows.filter((r) => {
      const id = String(r.name || '').toLowerCase();
      const path = String(r.path || '').toLowerCase();
      const key = String(r.key || '').toLowerCase();
      const label = String(r.display_name || '').toLowerCase();
      const desc = String(r.description || '').toLowerCase();
      const category = String(r.category || '').toLowerCase();
      const keywords = (Array.isArray(r.keywords) ? r.keywords : [])
        .map((k) => String(k || '').toLowerCase())
        .join(' ');
      return (
        id.includes(q)
        || path.includes(q)
        || key.includes(q)
        || label.includes(q)
        || desc.includes(q)
        || category.includes(q)
        || keywords.includes(q)
      );
    });
  }, [categoryFilteredRows, nameQuery]);

  const groupedRows = useMemo(
    () => groupStrategiesByCategory(displayRows),
    [displayRows],
  );

  const setCategoryQuery = useCallback((nextQuery) => {
    const q = String(nextQuery || '').trim();
    if (q === categoryQuery) return;
    setSearchParams((prev) => {
      const next = new URLSearchParams(prev);
      if (q) next.set(STRATEGY_LIST_CATEGORY_PARAM, q);
      else next.delete(STRATEGY_LIST_CATEGORY_PARAM);
      return next;
    });
  }, [categoryQuery, setSearchParams]);

  const toggleCategoryQuery = useCallback((queryValue) => {
    const q = String(queryValue || '').trim();
    setCategoryQuery(q && q === categoryQuery ? '' : q);
  }, [categoryQuery, setCategoryQuery]);

  const load = useCallback(() => {
    setLoading(true);
    setLoadError(null);
    fetchStrategyList()
      .then((res) => {
        setRows(res.data);
      })
      .catch((e) => {
        setLoadError(e?.message || t('ui.strategy.list.load_failed', '加载失败'));
        setRows([]);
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
    selectedChipRef.current?.scrollIntoView({
      behavior: 'smooth',
      inline: 'nearest',
      block: 'nearest',
    });
  }, [categoryQuery]);

  const handleExportStrategyPackage = useCallback(async (strategyName) => {
    if (!strategyName || exportingName) return;
    setExportingName(strategyName);
    try {
      await downloadStrategyPackage(strategyName, { scope: 'bundle' });
    } catch (e) {
      showToast({
        status: 'error',
        content: e?.message || t('ui.strategy.list.export_failed', '导出失败'),
      });
    } finally {
      setExportingName('');
    }
  }, [exportingName, t]);

  const handleToggleEnabled = useCallback(async (row, nextEnabled) => {
    const name = String(row?.name || '').trim();
    if (!name || togglingName) return;
    const prev = Boolean(row.is_enabled);
    setTogglingName(name);
    setRows((list) => list.map((r) => (
      r.name === name ? { ...r, is_enabled: nextEnabled } : r
    )));
    try {
      const res = await setStrategyEnabled(row.key || name, nextEnabled);
      setRows((list) => list.map((r) => (
        r.name === name ? { ...r, is_enabled: Boolean(res.is_enabled) } : r
      )));
    } catch (e) {
      setRows((list) => list.map((r) => (
        r.name === name ? { ...r, is_enabled: prev } : r
      )));
      showToast({
        status: 'error',
        content: e?.message || t('ui.strategy.list.toggle_failed', '更新可用状态失败'),
      });
    } finally {
      setTogglingName('');
    }
  }, [t, togglingName]);

  const enterNavState = useCallback((row) => buildStrategyDesignNavState(row), []);

  const columns = useMemo(() => ([
    {
      field: 'display_name',
      headerName: t('ui.strategy.list.col_name', '策略名'),
      minWidth: 220,
      flex: 1.2,
      valueGetter: (params) => getStrategyDisplayLabel(params.row),
      renderCell: (params) => {
        const label = params.value || params.row.name;
        const description = String(params.row.description || '').trim();
        return (
          <div className="strategy-list-cell-name">
            <RouterLink
              to={getEnterPath(params.row.name)}
              state={enterNavState(params.row)}
              className="ntq-link strategy-list-name-link"
              onClick={(e) => e.stopPropagation()}
            >
              {label}
            </RouterLink>
            {description ? (
              <span
                className="strategy-list-cell-name__tip"
                onClick={(e) => e.stopPropagation()}
                onKeyDown={(e) => e.stopPropagation()}
              >
                <HelpTooltip
                  title={description}
                  shine
                  ariaLabel={t('ui.strategy.list.desc_aria', '{name} 简介', { name: label })}
                />
              </span>
            ) : null}
          </div>
        );
      },
    },
    {
      field: 'actions',
      headerName: t('ui.strategy.list.col_actions', '操作'),
      width: 220,
      sortable: false,
      filterable: false,
      renderCell: (params) => {
        const name = params.row.name;
        const exportId = params.row.key || name;
        const isExporting = exportingName === exportId;
        const exportBusy = Boolean(exportingName);
        return (
          <div
            className="strategy-list-cell-actions"
            data-ntq-help="strategy-list-enter"
          >
            <RouterLink
              to={getEnterPath(name)}
              state={enterNavState(params.row)}
              className="ntq-link strategy-list-enter"
              onClick={(e) => e.stopPropagation()}
            >
              {t('ui.strategy.list.enter', '进入制定')}
              <Icon name="chevronRight" size="sm" />
            </RouterLink>
            <span className="strategy-list-actions-sep" aria-hidden>|</span>
            <button
              type="button"
              className="ntq-link strategy-list-export"
              disabled={exportBusy}
              onClick={(e) => {
                e.stopPropagation();
                handleExportStrategyPackage(exportId);
              }}
            >
              {isExporting
                ? t('ui.strategy.list.exporting', '导出中…')
                : t('ui.strategy.list.export', '导出')}
            </button>
          </div>
        );
      },
    },
    {
      field: 'is_enabled',
      headerName: t('ui.strategy.list.col_enabled', '可用'),
      width: 120,
      sortable: false,
      filterable: false,
      renderCell: (params) => {
        const enabled = Boolean(params.row.is_enabled);
        return (
          <div
            className="strategy-list-cell-enabled"
            onClick={(e) => e.stopPropagation()}
            onKeyDown={(e) => e.stopPropagation()}
          >
            <Switch
              checked={enabled}
              disabled={Boolean(togglingName)}
              label={enabled
                ? t('ui.strategy.list.enabled', '可用')
                : t('ui.strategy.list.disabled', '不可用')}
              aria-label={enabled
                ? t('ui.strategy.list.set_disabled', '设为不可用')
                : t('ui.strategy.list.set_enabled', '设为可用')}
              onChange={(e) => {
                handleToggleEnabled(params.row, e.target.checked);
              }}
            />
          </div>
        );
      },
    },
    {
      field: 'keywords',
      headerName: t('ui.strategy.list.col_keywords', '关键词'),
      minWidth: 180,
      flex: 1,
      sortable: false,
      renderCell: (params) => {
        const keywords = (Array.isArray(params.value) ? params.value : [])
          .map((k) => String(k || '').trim())
          .filter(Boolean);
        if (keywords.length === 0) {
          return <span className="ntq-muted">—</span>;
        }
        return (
          <div className="strategy-list-cell-keywords">
            {keywords.map((word) => (
              <Tag key={word} status="neutral" variant="outline" size="sm">
                {word}
              </Tag>
            ))}
          </div>
        );
      },
    },
  ]), [
    enterNavState,
    exportingName,
    getEnterPath,
    handleExportStrategyPackage,
    handleToggleEnabled,
    t,
    togglingName,
  ]);

  return (
    <PageLayout
      className="strategy-list-page"
      localePrefix={LOCALE_PREFIX}
      breadcrumbsItems={[{ label: resolvedNav, to: listBasePath }]}
      breadcrumbsCurrent={t('ui.strategy.list.breadcrumb_current', '所有策略')}
      bannerTitle={resolvedBannerTitle}
      bannerDescription={resolvedBannerDescription}
      loading={!pageReady}
      loadingMessage={t('ui.strategy.list.loading', '正在加载策略列表…')}
    >
      <Section className="strategy-list-page__stack" gap="md">
        {loadError ? <Message status="error">{loadError}</Message> : null}
        <StrategyDisclaimer />

        <Section className="strategy-list-grid" gap="md">
          <ListToolbar
            search={(
              <SearchField
                fluid
                surface="glass"
                placeholder={t('ui.strategy.list.search_ph', '输入策略名称搜索')}
                label={t('ui.strategy.list.search_label', '按策略名搜索')}
                value={nameQuery}
                onChange={(e) => setNameQuery(e.target.value)}
              />
            )}
            actions={(
              <div
                className="strategy-list-toolbar-actions"
                data-ntq-help="strategy-list-refresh-import"
              >
                <Button
                  variant="glass"
                  icon="refresh"
                  onClick={load}
                  disabled={loading}
                >
                  {t('ui.strategy.list.refresh', '刷新策略')}
                </Button>
                <Button
                  variant="primary"
                  icon="uploadFile"
                  onClick={() => setImportOpen(true)}
                  disabled={loading}
                >
                  {t('ui.strategy.list.import', '导入策略包')}
                </Button>
              </div>
            )}
          />

          {catalogGroups.length > 0 ? (
            <div data-ntq-help="strategy-list-filter">
              <CategoryChipStrip
                all={{
                  label: t('ui.strategy.list.all', '全部'),
                  count: rows.length,
                  selected: !categoryQuery,
                  onClick: () => setCategoryQuery(''),
                }}
                items={catalogGroups.map(({ category, queryValue, rows: categoryRows }) => {
                  const label = formatStrategyCategoryLabel(category, t);
                  return {
                    key: queryValue,
                    label,
                    count: categoryRows.length,
                    title: label,
                    selected: categoryQuery === queryValue,
                    onClick: () => toggleCategoryQuery(queryValue),
                  };
                })}
                selectedItemRef={selectedChipRef}
              />
            </div>
          ) : null}

          <div
            className={[
              'strategy-list-grid-body',
              loading && rows.length === 0 ? 'strategy-list-grid-body--loading' : '',
            ].filter(Boolean).join(' ')}
          >
            {loading && rows.length === 0 ? (
              <Loading
                variant="inline"
                message={t('ui.strategy.list.loading', '正在加载策略列表…')}
              />
            ) : !loading && categoryQuery && !catalogHasSelectedCategory ? (
              <p className="ntq-muted strategy-list-category-empty">
                {t('ui.strategy.list.empty_category', '没有该归类的策略')}
              </p>
            ) : groupedRows.length === 0 ? (
              <p className="ntq-muted strategy-list-category-empty">
                {nameQuery.trim()
                  ? t('ui.strategy.list.empty_match', '没有匹配的策略')
                  : t('ui.strategy.list.empty', '暂无策略')}
              </p>
            ) : (
              <div className="strategy-list-category-stack">
                {groupedRows.map(({ category, queryValue, rows: categoryRows }, index) => {
                  const categoryLabel = formatStrategyCategoryLabel(category, t);
                  return (
                  <div
                    key={queryValue}
                    className="strategy-list-category-section"
                    data-ntq-help={index === 0 ? 'strategy-list-table' : undefined}
                  >
                    <div className="strategy-list-category">
                      <button
                        type="button"
                        className="strategy-list-category-header-btn"
                        onClick={() => toggleCategoryQuery(queryValue)}
                        aria-pressed={categoryQuery === queryValue}
                        title={categoryQuery === queryValue
                          ? t('ui.strategy.list.show_all_categories', '显示全部归类')
                          : t('ui.strategy.list.show_only', '只看{category}', { category: categoryLabel })}
                      >
                        <span className="strategy-list-category-header-label">{categoryLabel}</span>
                        <CountBadge
                          count={categoryRows.length}
                          label={t(
                            'ui.strategy.list.count',
                            '{count} 个策略',
                            { count: categoryRows.length },
                          )}
                        />
                      </button>
                    </div>
                    <DataGrid
                      autoHeight
                      density="sm"
                      disableVirtualization
                      rows={categoryRows}
                      columns={columns}
                      loading={false}
                      getRowHeight={() => 'auto'}
                      cellLayout="wrap"
                      hideFooter
                      className="strategy-list-data-grid"
                      onRowDoubleClick={(params) => {
                        navigate(getEnterPath(params.row.name), {
                          state: enterNavState(params.row),
                        });
                      }}
                    />
                  </div>
                  );
                })}
              </div>
            )}
          </div>
        </Section>
      </Section>

      <StrategyPackageImportDialog
        open={importOpen}
        onClose={() => setImportOpen(false)}
        onSuccess={(result) => {
          const name = result?.strategy_name
            || t('ui.strategy.list.import_fallback_name', '策略包');
          showToast({
            status: 'success',
            content: t(
              'ui.strategy.list.import_ok',
              '已导入 {name}，列表已刷新',
              { name },
            ),
          });
          load();
        }}
      />
    </PageLayout>
  );
}

export default StrategyListPage;
