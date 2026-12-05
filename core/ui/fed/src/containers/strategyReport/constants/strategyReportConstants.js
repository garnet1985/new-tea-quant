/** 报告 Tab 定义（与后端 ``available_tabs`` / 执行步骤 key 对齐；label 由 locale 解析） */
export const STEP_TABS = [
  { key: 'enum' },
  { key: 'price' },
  { key: 'portfolio' },
];

export const COMPARE_EMPTY_OTHER_VERSION_KEY = 'ui.strategy.report.compare_empty';
export const COMPARE_EMPTY_OTHER_VERSION_FALLBACK = '无可对比结果，请选择不同版本';

export const COMPARE_NO_REPORT_FOR_SNAPSHOT_KEY = 'ui.strategy.report.compare_no_report';
export const COMPARE_NO_REPORT_FOR_SNAPSHOT_FALLBACK =
  '无可对比结果，没有可用的报告，请使用相应版本生成报告后再试';
