import React, { useEffect, useMemo, useState } from 'react';
import { Accordion, Button, Dialog, Icon, SettingsAccordionTitle, Tabs, Loading } from 'ui';
import { VersionPickLabel, VersionPickerDialog, lookupVersionById } from 'containers/versionPick';
import OpportunityEnumrateReport from './opportunityEnumerateReport';
import PriceFactorReport from './priceFactorReport';
import CapitalAllocationReport from './capitalAllocationReport';
import {
  normalizeCapitalMetricsFromSummary,
  normalizeEnumMetricsFromSummary,
  normalizePriceMetricsFromSummary,
  REPORT_BLOCK_UNAVAILABLE_KEY,
  REPORT_BLOCK_UNAVAILABLE_ZH,
} from './mocks/strategyReportMetrics';
import SettingsJsonDiff from './settingsJsonDiff';
import {
  COMPARE_EMPTY_OTHER_VERSION_FALLBACK,
  COMPARE_EMPTY_OTHER_VERSION_KEY,
  COMPARE_NO_REPORT_FOR_SNAPSHOT_FALLBACK,
  COMPARE_NO_REPORT_FOR_SNAPSHOT_KEY,
  STEP_TABS,
} from './constants/strategyReportConstants';
import { useStrategyReportCompareDialog } from './hooks/useStrategyReportCompareDialog';
import { useStrategyReportRemoteData } from './hooks/useStrategyReportRemoteData';
import {
  slotFromResultReport,
} from './lib/strategyReportSlotResolve';
import {
  reportPanelTitle,
  reportPanelTooltip,
  reportTabSectionTitle,
} from './reportSectionMeta';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import BacktestPeriodBanner from './backtestPeriodBanner';
import ReportStockDetailView from './reportStockDetailView';
import './strategyReportPanel.scss';

function StrategyReportPanel({
  strategyName,
  executionState,
  /** 完整版本列表，供版本选择器选择对比快照 */
  configVersions = [],
  /** V2-01 / V2-08 工作台快照；执行/报告/对比左侧同源 */
  workbenchSnapshot = null,
  /** ``{ step: 'enum'|'price'|'portfolio', tick }``：单步跑完后由工作台页注入，切到对应报告 */
  reportTabFocusRequest = null,
  onForceEnumerate,
  /** 至少两条快照时可对比报告；仅一条时隐藏「对比结果」 */
  showReportCompare = true,
  /** 制定策略：固定展示某一 Tab，隐藏 Tab 切换 */
  lockedTab = '',
  /** 制定策略：无 Accordion 外壳，嵌入右侧报告区 */
  embedded = false,
}) {
  const { t } = useLocaleMessages('ui.strategy.');
  const activeWorkbenchVersionId = useMemo(
    () => String(workbenchSnapshot?.versionId || '').trim(),
    [workbenchSnapshot],
  );
  const resultReport = workbenchSnapshot?.result_report ?? null;

  const comparePickerEmptyHint = (Array.isArray(configVersions) && configVersions.length > 0)
    ? t('ui.strategy.report.compare_picker_empty_other', '没有其它可对比版本（已排除当前工作台快照）。')
    : t('ui.strategy.report.compare_picker_empty', '暂无可选版本。');

  const [activeTab, setActiveTab] = useState('');
  const [selectedStock, setSelectedStock] = useState(null);
  const [stockNavRows, setStockNavRows] = useState([]);

  const {
    enumRefStatus,
    enumRefRows,
    priceRefStatus,
    priceRefRows,
    availableTabs,
    resolvedActiveTab,
  } = useStrategyReportRemoteData({
    strategyName,
    reportVersionId: activeWorkbenchVersionId,
    activeTab,
    executionState,
    resultReport,
    reportTabFocusRequest,
    lockedTab,
  });

  const {
    compareDialogOpen,
    setCompareDialogOpen,
    compareDialogSubTab,
    setCompareDialogSubTab,
    comparePickerOpen,
    setComparePickerOpen,
    compareVersion,
    setCompareVersion,
    compareError,
    compareSnapshot,
    compareSideReportBusy,
    baseSettings,
    compareSettings,
  } = useStrategyReportCompareDialog({
    strategyName,
    workbenchSnapshot,
    resolvedActiveTab,
    showReportCompare,
    configVersions,
  });

  useEffect(() => {
    if (lockedTab) {
      setActiveTab(lockedTab);
      return;
    }
    if (availableTabs.length === 0) return;
    const keys = availableTabs.map((t) => t.key);
    if (!keys.includes(activeTab)) {
      setActiveTab(keys[0]);
    }
  }, [availableTabs, activeTab, lockedTab]);

  useEffect(() => {
    if (!reportTabFocusRequest || typeof reportTabFocusRequest.step !== 'string') return;
    const step = reportTabFocusRequest.step;
    if (!STEP_TABS.some((t) => t.key === step)) return;
    if (!availableTabs.some((tab) => tab.key === step)) return;
    setActiveTab(step);
  }, [reportTabFocusRequest, availableTabs]);

  const buildMetricsPayloadForTab = (tabKey, { compareResultReport = null } = {}) => {
    const reportSource = compareResultReport ?? resultReport;
    if (tabKey === 'enum') {
      const slot = slotFromResultReport(reportSource, 'enum');
      return { enumMetrics: normalizeEnumMetricsFromSummary(slot), stockRows: enumStockRowsForGrid };
    }
    if (tabKey === 'price') {
      const slot = slotFromResultReport(reportSource, 'price');
      return { priceMetrics: normalizePriceMetricsFromSummary(slot), stockRows: priceStockRowsForGrid };
    }
    const slot = slotFromResultReport(reportSource, 'portfolio');
    const stockRows = Array.isArray(slot?.stockRows) ? slot.stockRows : [];
    return {
      capitalMetrics: normalizeCapitalMetricsFromSummary(slot),
      stockRows,
    };
  };

  const openStockDetail = (row, navRows) => {
    setStockNavRows(Array.isArray(navRows) ? navRows : []);
    setSelectedStock(row);
  };

  const handleTabChange = (nextValue) => {
    setActiveTab(nextValue);
    setSelectedStock(null);
    setStockNavRows([]);
  };

  const closeStockDetail = () => {
    setSelectedStock(null);
    setStockNavRows([]);
  };

  /** 对比弹窗内报告区块副标题：仅报告类型，版本号在列头「当前版本（vx）」展示 */
  const compareDialogReportKindLabel = useMemo(() => {
    if (!STEP_TABS.some((tab) => tab.key === resolvedActiveTab)) {
      return t('ui.strategy.report.kind_fallback', '报告');
    }
    return reportTabSectionTitle(t, resolvedActiveTab);
  }, [resolvedActiveTab, t]);

  const enumStockRowsForGrid = useMemo(() => {
    if (enumRefStatus === 'ok' && Array.isArray(enumRefRows) && enumRefRows.length > 0) {
      return enumRefRows;
    }
    return [];
  }, [enumRefRows, enumRefStatus]);

  const priceStockRowsForGrid = useMemo(() => {
    if (priceRefStatus === 'ok' && Array.isArray(priceRefRows) && priceRefRows.length > 0) {
      return priceRefRows;
    }
    return [];
  }, [priceRefRows, priceRefStatus]);

  const unavailableClass = (options) => (
    options.unavailableHintZh
      ? 'ntq-report-panel__hint'
      : 'ntq-report-panel__hint ntq-muted'
  );

  const renderReportByTab = (tabKey, reportData, title, options = {}) => {
    const unavailableZh = options.unavailableHintZh
      ?? t(REPORT_BLOCK_UNAVAILABLE_KEY, REPORT_BLOCK_UNAVAILABLE_ZH);
    if (tabKey === 'enum') {
      if (!reportData?.enumMetrics) {
        return <p className={unavailableClass(options)}>{unavailableZh}</p>;
      }
      return (
        <OpportunityEnumrateReport
          metrics={reportData.enumMetrics}
          stockRows={reportData.stockRows}
          title={title}
          showStockGrid={options.showStockGrid !== false}
          stockGridOverlay={options.stockGridOverlay}
          enumRefStockTotal={options.enumRefStockTotal}
          hideTitle={Boolean(options.hideTitle)}
          stockGridLoading={Boolean(options.stockGridLoading)}
          onStockSelect={options.onStockSelect}
          stockLinkEnabled={Boolean(options.stockLinkEnabled)}
        />
      );
    }
    if (tabKey === 'price') {
      if (!reportData?.priceMetrics) {
        return <p className={unavailableClass(options)}>{unavailableZh}</p>;
      }
      return (
        <PriceFactorReport
          metrics={reportData.priceMetrics}
          stockRows={reportData.stockRows}
          title={title}
          showStockGrid={options.showStockGrid !== false}
          stockGridOverlay={options.stockGridOverlay}
          priceRefStockTotal={options.priceRefStockTotal}
          stockGridLoading={Boolean(options.stockGridLoading)}
          hideTitle={Boolean(options.hideTitle)}
          onStockSelect={options.onStockSelect}
          stockLinkEnabled={Boolean(options.stockLinkEnabled)}
        />
      );
    }
    if (tabKey === 'portfolio') {
      if (!reportData?.capitalMetrics) {
        return <p className={unavailableClass(options)}>{unavailableZh}</p>;
      }
      return (
        <CapitalAllocationReport
          metrics={reportData.capitalMetrics}
          stockRows={reportData?.stockRows}
          title={title}
          showStockGrid={options.showStockGrid !== false}
          showTradeChart={options.showTradeChart !== false}
          hideTitle={Boolean(options.hideTitle)}
          onStockSelect={options.onStockSelect}
          stockLinkEnabled={Boolean(options.stockLinkEnabled)}
        />
      );
    }
    return null;
  };

  const activeTabSectionTitle = reportTabSectionTitle(t, resolvedActiveTab);

  const embeddedPanelTitle = useMemo(() => {
    const lt = String(lockedTab || '').trim();
    if (lt && STEP_TABS.some((tab) => tab.key === lt)) return reportTabSectionTitle(t, lt);
    return reportPanelTitle(t);
  }, [lockedTab, t]);

  const showSectionHead = Boolean(
    resolvedActiveTab
    && activeTabSectionTitle
    && !(embedded && lockedTab),
  );

  const activeReportSlotForPeriod = useMemo(
    () => slotFromResultReport(resultReport, resolvedActiveTab),
    [resultReport, resolvedActiveTab],
  );

  const tabItems = useMemo(
    () => availableTabs.map((tab) => ({
      id: tab.key,
      label: reportTabSectionTitle(t, tab.key),
      content: null,
    })),
    [availableTabs, t],
  );

  const compareTabItems = useMemo(() => ([
    { id: 'report', label: t('ui.strategy.report.compare_tab_report', '报告'), content: null },
    { id: 'settings', label: t('ui.strategy.report.compare_tab_settings', '设置'), content: null },
  ]), [t]);

  const renderTabContent = () => {
    if (lockedTab && executionState?.stepStatus?.[lockedTab] !== 'done') {
      return (
        <p className="ntq-report-panel__hint ntq-muted">
          {t('ui.strategy.report.need_run', '在上方执行面板点击“开始模拟”来产出报告')}
        </p>
      );
    }

    if (!resolvedActiveTab) {
      return (
        <p className="ntq-report-panel__hint ntq-muted">
          {t('ui.strategy.report.need_any_step', '先执行任一步，系统会在这里自动新增对应报告页签。')}
        </p>
      );
    }

    if (resolvedActiveTab === 'enum') {
      let stockGridOverlay = null;
      if (activeWorkbenchVersionId && enumRefStatus === 'missing' && typeof onForceEnumerate === 'function') {
        stockGridOverlay = (
          <div
            role="button"
            tabIndex={0}
            onClick={() => onForceEnumerate()}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                onForceEnumerate();
              }
            }}
            className="ntq-stock-grid-overlay"
          >
            <div className="ntq-stock-grid-overlay__inner">
              <Icon name="refresh" size="xl" className="ntq-stock-grid-overlay__icon" />
              <p className="ntq-report-panel__hint ntq-muted">
                {t('ui.strategy.report.rerun_for_stocks', '需重新执行本步后才能查看逐股明细，点击重新执行')}
              </p>
            </div>
          </div>
        );
      } else if (activeWorkbenchVersionId && enumRefStatus === 'error') {
        stockGridOverlay = (
          <div className="ntq-stock-grid-overlay ntq-stock-grid-overlay--static">
            <div className="ntq-stock-grid-overlay__inner">
              <p className="ntq-report-panel__hint ntq-report-panel__hint--error">
                {t('ui.strategy.report.stocks_load_failed', '逐股明细加载失败（网络或服务异常），请稍后重试。')}
              </p>
            </div>
          </div>
        );
      }
      return renderReportByTab(
        'enum',
        buildMetricsPayloadForTab('enum'),
        reportTabSectionTitle(t, 'enum'),
        {
          stockGridOverlay,
          enumRefStockTotal: enumRefStatus === 'ok' ? enumRefRows.length : undefined,
          stockGridLoading: Boolean(activeWorkbenchVersionId) && enumRefStatus === 'loading',
          hideTitle: true,
          stockLinkEnabled: executionState?.stepStatus?.enum === 'done' && enumRefStatus === 'ok',
          onStockSelect: openStockDetail,
        },
      );
    }

    if (resolvedActiveTab === 'price') {
      return renderReportByTab(
        'price',
        buildMetricsPayloadForTab('price'),
        reportTabSectionTitle(t, 'price'),
        {
          hideTitle: true,
          priceRefStockTotal: priceRefStatus === 'ok' ? priceRefRows.length : undefined,
          stockGridLoading: Boolean(activeWorkbenchVersionId) && priceRefStatus === 'loading',
          stockLinkEnabled: executionState?.stepStatus?.price === 'done' && priceRefStatus === 'ok',
          onStockSelect: openStockDetail,
        },
      );
    }

    return renderReportByTab(
      'portfolio',
      buildMetricsPayloadForTab('portfolio'),
      reportTabSectionTitle(t, 'portfolio'),
      {
        hideTitle: true,
        stockLinkEnabled: executionState?.stepStatus?.portfolio === 'done',
        onStockSelect: openStockDetail,
      },
    );
  };

  const reportPanelBody = (
    <div className={[
      'ntq-report-panel__body',
      embedded ? 'ntq-report-panel__embedded-body' : '',
    ].filter(Boolean).join(' ')}
    >
      {!lockedTab && availableTabs.length > 0 ? (
        <Tabs
          className="ntq-report-panel__tabs ntq-tabs--list-only"
          gap="sm"
          value={resolvedActiveTab}
          onChange={handleTabChange}
          items={tabItems}
        />
      ) : null}
      {showSectionHead ? (
        <div className="ntq-report-section-head">
          <h3 className="ntq-report-section-head__title">
            {activeTabSectionTitle}
          </h3>
          {showReportCompare ? (
            <Button
              variant="attention"
              className="ntq-report-section-head__compare"
              onClick={() => {
                setCompareDialogSubTab('report');
                setCompareDialogOpen(true);
              }}
            >
              {t('ui.strategy.report.compare_results', '对比结果')}
            </Button>
          ) : null}
        </div>
      ) : null}
      {resolvedActiveTab ? (
        <BacktestPeriodBanner slot={activeReportSlotForPeriod} />
      ) : null}
      {renderTabContent()}
      <ReportStockDetailView
        open={Boolean(selectedStock)}
        strategyName={strategyName}
        versionId={activeWorkbenchVersionId}
        stock={selectedStock}
        navRows={stockNavRows}
        onSelectStock={setSelectedStock}
        initialStep={
          resolvedActiveTab === 'price' || resolvedActiveTab === 'portfolio'
            ? resolvedActiveTab
            : 'enum'
        }
        stepStatus={executionState?.stepStatus || {}}
        onClose={closeStockDetail}
      />
    </div>
  );

  const reportPanelDialogs = (
    <>
      <Dialog
        open={compareDialogOpen}
        onClose={() => setCompareDialogOpen(false)}
        fullScreen
        className="ntq-report-compare-dialog"
        title={(
          <span className="ntq-report-compare-dialog__title">
            <span className="ntq-report-compare-dialog__title-text">{t('ui.strategy.report.compare_title', '报告对比')}</span>
            <Button
              variant="ghost"
              icon="close"
              aria-label={t('ui.strategy.report.close', '关闭')}
              onClick={() => setCompareDialogOpen(false)}
            />
          </span>
        )}
      >
        <div className="ntq-report-compare-dialog__body">
          <div className="ntq-report-compare__picker-row">
            <span className="ntq-caption ntq-muted">{t('ui.strategy.report.compare_version', '对比版本')}</span>
            <Button
              variant="glass"
              className="ntq-report-compare__picker-trigger"
              onClick={() => setComparePickerOpen(true)}
            >
              {compareVersion
                ? <VersionPickLabel version={lookupVersionById(configVersions, compareVersion)} />
                : t('ui.strategy.report.pick_compare', '选择对比版本')}
            </Button>
          </div>
          <div className="ntq-report-compare">
            <Tabs
              className="ntq-report-compare__tabs ntq-tabs--list-only"
              gap="sm"
              value={compareDialogSubTab}
              onChange={setCompareDialogSubTab}
              items={compareTabItems}
            />

            <div className="ntq-report-compare__panel">
              <div className="ntq-report-compare__scroll">
                {compareDialogSubTab === 'report' ? (
                  <div className="ntq-report-compare__grid">
                    <div className="ntq-report-compare__col">
                      <p className="ntq-report-compare__col-title">
                        {t('ui.strategy.report.current_version', '当前版本（{id}）', { id: activeWorkbenchVersionId || '—' })}
                      </p>
                      {renderReportByTab(
                        resolvedActiveTab,
                        buildMetricsPayloadForTab(resolvedActiveTab),
                        compareDialogReportKindLabel,
                        { showStockGrid: false, showTradeChart: false },
                      )}
                    </div>
                    <div className="ntq-report-compare__col">
                      <p className="ntq-report-compare__col-title">
                        {t('ui.strategy.report.compare_version_id', '对比版本（{id}）', { id: compareVersion || '—' })}
                      </p>
                      {compareVersion ? (
                        <>
                          {compareError ? (
                            <p className="ntq-caption ntq-report-panel__hint--error">{compareError}</p>
                          ) : null}
                          {!compareError && compareSideReportBusy ? (
                            <Loading variant="inline" message={t('ui.strategy.report.compare_loading', '正在加载对比报告…')} className="is-block" />
                          ) : null}
                          {!compareError && !compareSideReportBusy
                            ? renderReportByTab(
                              resolvedActiveTab,
                              buildMetricsPayloadForTab(resolvedActiveTab, {
                                compareResultReport: compareSnapshot?.result_report ?? null,
                              }),
                              compareDialogReportKindLabel,
                              {
                                showStockGrid: false,
                                showTradeChart: false,
                                unavailableHintZh: t(COMPARE_NO_REPORT_FOR_SNAPSHOT_KEY, COMPARE_NO_REPORT_FOR_SNAPSHOT_FALLBACK),
                              },
                            )
                            : null}
                        </>
                      ) : (
                        <p className="ntq-report-panel__hint">
                          {t(COMPARE_EMPTY_OTHER_VERSION_KEY, COMPARE_EMPTY_OTHER_VERSION_FALLBACK)}
                        </p>
                      )}
                    </div>
                  </div>
                ) : (
                  <div className="ntq-report-compare__settings">
                    {!activeWorkbenchVersionId ? (
                      <p className="ntq-report-panel__hint ntq-muted">
                        {t('ui.strategy.report.no_snapshot', '暂无绑定工作台快照版本，无法加载当前设置。')}
                      </p>
                    ) : null}
                    {compareVersion && compareSideReportBusy ? (
                      <Loading variant="inlineRow" message={t('ui.strategy.report.snapshot_loading', '正在加载对比快照…')} />
                    ) : null}
                    {compareError ? (
                      <p className="ntq-caption ntq-report-panel__hint--error">{compareError}</p>
                    ) : null}

                    {activeWorkbenchVersionId && baseSettings && !compareVersion ? (
                      <div className="ntq-report-compare__settings-block">
                        <h4 className="ntq-report-compare__settings-heading">{t('ui.strategy.report.snapshot_heading', '当前快照配置')}</h4>
                        <pre className="ntq-report-compare__pre">
                          {JSON.stringify(baseSettings, null, 2)}
                        </pre>
                      </div>
                    ) : null}

                    {!compareVersion ? (
                      <div className="ntq-report-compare__hint">
                        <p className="ntq-report-panel__hint ntq-muted">
                          {t('ui.strategy.report.diff_hint', '选择对比版本后，左右两栏将并排高亮配置差异。')}
                        </p>
                      </div>
                    ) : null}

                    {compareVersion && activeWorkbenchVersionId && baseSettings && compareSettings ? (
                      <SettingsJsonDiff
                        left={baseSettings}
                        right={compareSettings}
                        leftTitle={t('ui.strategy.report.current_version', '当前版本（{id}）', { id: activeWorkbenchVersionId || '—' })}
                        rightTitle={t('ui.strategy.report.compare_version_id', '对比版本（{id}）', { id: compareVersion || '—' })}
                      />
                    ) : null}
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      </Dialog>

      <VersionPickerDialog
        open={comparePickerOpen}
        onClose={() => setComparePickerOpen(false)}
        title={t('ui.strategy.report.pick_compare', '选择对比版本')}
        versions={configVersions}
        selectedId={compareVersion}
        excludeIds={activeWorkbenchVersionId ? [activeWorkbenchVersionId] : []}
        emptyHint={comparePickerEmptyHint}
        allowClear={Boolean(compareVersion)}
        clearLabel={t('ui.strategy.report.clear_compare', '不对比')}
        onSelect={setCompareVersion}
        dialogSx={{ zIndex: (theme) => theme.zIndex.modal + 2 }}
      />
    </>
  );

  if (embedded) {
    return (
      <div className="ntq-report-panel ntq-report-panel--embedded">
        <div className="ntq-report-panel__embedded-head">
          <SettingsAccordionTitle
            title={embeddedPanelTitle}
            tooltip={reportPanelTooltip(t)}
            context={{ defaultTooltipShine: true }}
          />
          {showReportCompare && lockedTab ? (
            <Button
              variant="attention"
              className="ntq-report-panel__embedded-compare"
              data-ntq-help="strategy-report-compare"
              onClick={() => {
                setCompareDialogSubTab('report');
                setCompareDialogOpen(true);
              }}
            >
              {t('ui.strategy.report.compare_results', '对比结果')}
            </Button>
          ) : null}
        </div>
        {reportPanelBody}
        {reportPanelDialogs}
      </div>
    );
  }

  return (
    <>
      <Accordion
        title={reportPanelTitle(t)}
        tooltip={reportPanelTooltip(t)}
        shine
        defaultExpanded
      >
        {reportPanelBody}
      </Accordion>
      {reportPanelDialogs}
    </>
  );
}

export default StrategyReportPanel;
