import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { DataGrid, Select, TextField } from 'ui';
import ReportBlock from 'ntq-ui/reportBlock';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import './style.scss';

/**
 * 搜索 + 排序 + DataGrid（行数据与列定义由调用方传入）
 */
function ReportStockSampleGrid({
  title,
  tip,
  headerAction,
  searchValue,
  onSearchChange,
  searchPlaceholder,
  sortValue,
  onSortChange,
  sortSelectLabelId = 'report-stock-sort-label',
  sortLabel,
  sortMenuItems,
  rows,
  columns,
  gridHeight = 400,
  sortingMode = 'client',
  sortModel,
  onSortModelChange,
  /** 仅 ``sortingMode === 'client'`` 时生效：首屏默认排序（与受控 ``sortModel`` 二选一由调用方约定） */
  initialSortModel,
  pagination = true,
  defaultPageSize = 10,
  pageSizeOptions = [10, 25, 50, 100],
  apiRef,
}) {
  const { t } = useLocaleMessages('ui.strategy.');
  const resolvedSearchPh = searchPlaceholder != null && searchPlaceholder !== ''
    ? searchPlaceholder
    : t('ui.strategy.report.stock_search_ph', '搜索代码或名称...');
  const resolvedSortLabel = sortLabel != null && sortLabel !== ''
    ? sortLabel
    : t('ui.strategy.report.stock_sort', '排序');
  const showSortSelect = Array.isArray(sortMenuItems)
    && sortMenuItems.length > 0
    && typeof onSortChange === 'function';

  const [paginationModel, setPaginationModel] = useState({
    page: 0,
    pageSize: defaultPageSize,
  });

  const mountedRef = useRef(false);
  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const safeSetPaginationModel = useCallback((updater) => {
    if (!mountedRef.current) return;
    setPaginationModel(updater);
  }, []);

  useEffect(() => {
    let cancelled = false;
    const id = requestAnimationFrame(() => {
      if (cancelled || !mountedRef.current) return;
      safeSetPaginationModel((prev) => ({ ...prev, pageSize: defaultPageSize }));
    });
    return () => {
      cancelled = true;
      cancelAnimationFrame(id);
    };
  }, [defaultPageSize, safeSetPaginationModel]);

  const rowsFingerprint = useMemo(() => {
    if (!Array.isArray(rows) || rows.length === 0) return '0';
    const last = rows[rows.length - 1];
    return `${rows.length}:${rows[0]?.id}:${last?.id}`;
  }, [rows]);

  useEffect(() => {
    if (!pagination) return;
    let cancelled = false;
    const id = requestAnimationFrame(() => {
      if (cancelled || !mountedRef.current) return;
      safeSetPaginationModel((prev) => ({ ...prev, page: 0 }));
    });
    return () => {
      cancelled = true;
      cancelAnimationFrame(id);
    };
  }, [pagination, rowsFingerprint, safeSetPaginationModel]);

  const effectiveGridHeight = Array.isArray(rows) && rows.length > 0
    ? gridHeight
    : Math.min(240, gridHeight);

  const sortOptions = useMemo(
    () => (Array.isArray(sortMenuItems) ? sortMenuItems : []),
    [sortMenuItems],
  );

  return (
    <ReportBlock title={title} tip={tip} action={headerAction}>
      <div className="ntq-report-stock-sample-grid">
        <div className="ntq-report-stock-sample-grid__toolbar">
          <TextField
            className="ntq-report-stock-sample-grid__search"
            labelPlacement="none"
            maxWidth={false}
            placeholder={resolvedSearchPh}
            value={searchValue}
            onChange={(event) => onSearchChange(event.target.value)}
          />
          {showSortSelect ? (
            <Select
              className="ntq-report-stock-sample-grid__sort"
              id={sortSelectLabelId}
              label={resolvedSortLabel}
              labelPlacement="none"
              maxWidth={false}
              value={sortValue}
              onChange={(event) => onSortChange(event.target.value)}
              options={sortOptions}
            />
          ) : null}
        </div>
        <div
          className="ntq-report-grid ntq-report-stock-sample-grid__grid"
          style={{ height: effectiveGridHeight }}
        >
          <DataGrid
            apiRef={apiRef}
            rows={rows}
            columns={columns}
            bordered={false}
            density="sm"
            disableColumnMenu
            disableColumnFilter
            sortingOrder={['desc', 'asc']}
            sortingMode={sortingMode}
            {...(pagination
              ? {
                pagination: true,
                paginationMode: 'client',
                paginationModel,
                onPaginationModelChange: (model) => safeSetPaginationModel(model),
                pageSizeOptions,
              }
              : { pagination: false, hideFooter: true })}
            {...(sortingMode === 'server'
              ? {
                sortModel: Array.isArray(sortModel) ? sortModel : [],
                onSortModelChange,
              }
              : Array.isArray(initialSortModel) && initialSortModel.length > 0
                ? {
                  initialState: {
                    sorting: { sortModel: initialSortModel },
                  },
                }
                : {})}
          />
        </div>
      </div>
    </ReportBlock>
  );
}

export default ReportStockSampleGrid;
