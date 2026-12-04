import React from 'react';
import {
  Button,
  CategoryChipStrip,
  CountBadge,
  DataGrid,
  Heading,
  ListToolbar,
  Loading,
  Message,
  ProgressBar,
  SearchField,
  Section,
} from 'ui';
import { formatStrategyCategoryLabel } from 'containers/strategyCategory';

/** 策略搜索 / 归类 / 表格列表。``t`` 由父页注入。 */
export default function ScanStrategyListSection({
  t,
  nameQuery,
  onNameQueryChange,
  running,
  loading,
  onRefresh,
  catalogGroups,
  rows,
  categoryQuery,
  setCategoryQuery,
  toggleCategoryQuery,
  selectedChipRef,
  loadError,
  readinessError,
  onClearReadinessError,
  readinessLoading,
  mode,
  demoModeHint,
  contextLoading,
  strictBlockReason,
  runError,
  progress,
  catalogHasSelectedCategory,
  groupedRows,
  columns,
}) {
  const translate = typeof t === 'function' ? t : (key, fallback = '') => fallback;

  return (
    <Section className="scan-section scan-section--list" gap="md">
      <Heading level="h3" gap="none">
        {translate('ui.scan.list.title', '选择一个策略来扫描机会')}
      </Heading>
      <ListToolbar
        search={(
          <SearchField
            fluid
            surface="glass"
            placeholder={translate('ui.scan.list.search_ph', '输入策略名称搜索')}
            label={translate('ui.scan.list.search_label', '按策略名搜索')}
            value={nameQuery}
            onChange={onNameQueryChange}
          />
        )}
        actions={(
          <Button
            variant="glass"
            icon="refresh"
            disabled={running || loading}
            onClick={onRefresh}
          >
            {translate('ui.scan.list.refresh', '刷新策略列表')}
          </Button>
        )}
      />

      {catalogGroups.length > 0 ? (
        <CategoryChipStrip
          all={{
            label: translate('ui.scan.list.all', '全部'),
            count: rows.length,
            selected: !categoryQuery,
            onClick: () => setCategoryQuery(''),
          }}
          items={catalogGroups.map(({ category, queryValue, rows: categoryRows }) => {
            const label = formatStrategyCategoryLabel(category, translate);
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
      ) : null}

      {loadError ? <Message status="error">{loadError}</Message> : null}
      {readinessError ? (
        <Message status="warning" onClose={onClearReadinessError}>
          {readinessError}
        </Message>
      ) : null}
      {mode === 'demo' ? (
        <Message status="warning" className="scan-demo-mode-alert">
          {contextLoading ? (
            <Loading
              variant="inlineRow"
              message={translate('ui.scan.list.loading_cutoff', '正在确认假定最新完成交易日…')}
            />
          ) : (
            demoModeHint
          )}
        </Message>
      ) : null}
      {!readinessLoading && mode === 'strict' && strictBlockReason ? (
        <Message status="warning">{strictBlockReason}</Message>
      ) : null}
      {runError && runError !== strictBlockReason ? (
        <Message status="error">{runError}</Message>
      ) : null}

      {running ? (
        <ProgressBar
          className="scan-progress"
          size="md"
          value={progress.pct}
          label={progress.label}
          showPercent
        />
      ) : null}

      <div className={[
        'scan-strategy-list',
        loading && rows.length === 0 ? 'scan-strategy-list--loading' : '',
      ].filter(Boolean).join(' ')}
      >
        {loading && rows.length === 0 ? (
          <Loading
            variant="inline"
            message={translate('ui.scan.list.loading', '正在加载策略列表…')}
          />
        ) : !loading && categoryQuery && !catalogHasSelectedCategory ? (
          <p className="ntq-muted scan-category-empty">
            {translate('ui.scan.list.empty_category', '没有该归类的策略')}
          </p>
        ) : groupedRows.length === 0 ? (
          <p className="ntq-muted scan-category-empty">
            {nameQuery.trim()
              ? translate('ui.scan.list.empty_match', '没有匹配的策略')
              : translate('ui.scan.list.empty', '暂无策略')}
          </p>
        ) : (
          <div className="scan-category-stack">
            {groupedRows.map(({ category, queryValue, rows: categoryRows }, index) => {
              const categoryLabel = formatStrategyCategoryLabel(category, translate);
              return (
              <div
                key={queryValue}
                className="scan-category-section"
                data-ntq-help={index === 0 ? 'scan-strategy-list' : undefined}
              >
                <div className="scan-category">
                  <button
                    type="button"
                    className="scan-category-header-btn"
                    onClick={() => toggleCategoryQuery(queryValue)}
                    aria-pressed={categoryQuery === queryValue}
                    title={categoryQuery === queryValue
                      ? translate('ui.scan.list.show_all', '显示全部归类')
                      : translate('ui.scan.list.show_only', '只看{category}', { category: categoryLabel })}
                  >
                    <span className="scan-category-header-label">{categoryLabel}</span>
                    <CountBadge
                      count={categoryRows.length}
                      label={translate(
                        'ui.scan.list.count',
                        '{count} 个策略',
                        { count: categoryRows.length },
                      )}
                    />
                  </button>
                </div>
                <DataGrid
                  autoHeight
                  rows={categoryRows}
                  columns={columns}
                  loading={false}
                  getRowHeight={() => 'auto'}
                  hideFooter
                  className="scan-strategy-grid"
                  cellLayout="wrap"
                />
              </div>
              );
            })}
          </div>
        )}
      </div>
    </Section>
  );
}
