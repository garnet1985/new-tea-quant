/** 回测报告 Accordion 与各 Tab 区块标题 — 文案 SSOT 在 locale。 */

export const REPORT_PANEL_TITLE_KEY = 'ui.strategy.report.panel_title';
export const REPORT_PANEL_TITLE_FALLBACK = '回测报告';

export const REPORT_PANEL_TOOLTIP_KEY = 'ui.strategy.report.panel_tooltip';
export const REPORT_PANEL_TOOLTIP_FALLBACK =
  '回测的详细报告会在这里显示，可以点击每个标题后的？来查看结果的详细意义';

export const REPORT_TAB_SECTION_KEYS = {
  enum: 'ui.strategy.report.tab_enum',
  price: 'ui.strategy.report.tab_price',
  portfolio: 'ui.strategy.report.tab_portfolio',
};

export const REPORT_TAB_SECTION_FALLBACKS = {
  enum: '机会盘点报告',
  price: '价格回测报告',
  portfolio: '投资模拟报告',
};

export function reportTabSectionTitle(t, tabKey) {
  const key = REPORT_TAB_SECTION_KEYS[tabKey];
  const fallback = REPORT_TAB_SECTION_FALLBACKS[tabKey] || '';
  if (!key) return fallback;
  if (typeof t === 'function') return t(key, fallback);
  return fallback;
}

export function reportPanelTitle(t) {
  if (typeof t === 'function') {
    return t(REPORT_PANEL_TITLE_KEY, REPORT_PANEL_TITLE_FALLBACK);
  }
  return REPORT_PANEL_TITLE_FALLBACK;
}

export function reportPanelTooltip(t) {
  if (typeof t === 'function') {
    return t(REPORT_PANEL_TOOLTIP_KEY, REPORT_PANEL_TOOLTIP_FALLBACK);
  }
  return REPORT_PANEL_TOOLTIP_FALLBACK;
}
