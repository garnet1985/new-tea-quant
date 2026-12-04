/** 制定策略设置区 Accordion 标题 — 文案 SSOT 在 locale。 */

export const STRATEGY_DESIGN_SETTINGS_STEP_TITLE_KEY = 'ui.strategy.settings.step_title';
export const STRATEGY_DESIGN_SETTINGS_STEP_TITLE_FALLBACK = '当前步骤设置';

export const STRATEGY_DESIGN_SETTINGS_GLOBAL_TITLE_KEY = 'ui.strategy.settings.global_title';
export const STRATEGY_DESIGN_SETTINGS_GLOBAL_TITLE_FALLBACK = '全局设置';

export const STRATEGY_DESIGN_SETTINGS_GLOBAL_TOOLTIP_KEY = 'ui.strategy.settings.global_tooltip';
export const STRATEGY_DESIGN_SETTINGS_GLOBAL_TOOLTIP_FALLBACK =
  '数据、采样与回测假设会影响多步结果；变更后建议从「机会盘点」重新运行。默认市场规则在「设置 → 数据范围」。';

export const STRATEGY_DESIGN_SETTINGS_PEERS_TITLE_KEY = 'ui.strategy.settings.peers_title';
export const STRATEGY_DESIGN_SETTINGS_PEERS_TITLE_FALLBACK = '同类策略';

export const STRATEGY_DESIGN_SETTINGS_PEERS_TOOLTIP_KEY = 'ui.strategy.settings.peers_tooltip';
export const STRATEGY_DESIGN_SETTINGS_PEERS_TOOLTIP_FALLBACK =
  '同归类的其他策略，便于对照比较。无同类时不显示。';

export function settingsStepTitle(t) {
  return typeof t === 'function'
    ? t(STRATEGY_DESIGN_SETTINGS_STEP_TITLE_KEY, STRATEGY_DESIGN_SETTINGS_STEP_TITLE_FALLBACK)
    : STRATEGY_DESIGN_SETTINGS_STEP_TITLE_FALLBACK;
}

export function settingsGlobalTitle(t) {
  return typeof t === 'function'
    ? t(STRATEGY_DESIGN_SETTINGS_GLOBAL_TITLE_KEY, STRATEGY_DESIGN_SETTINGS_GLOBAL_TITLE_FALLBACK)
    : STRATEGY_DESIGN_SETTINGS_GLOBAL_TITLE_FALLBACK;
}

export function settingsGlobalTooltip(t) {
  return typeof t === 'function'
    ? t(STRATEGY_DESIGN_SETTINGS_GLOBAL_TOOLTIP_KEY, STRATEGY_DESIGN_SETTINGS_GLOBAL_TOOLTIP_FALLBACK)
    : STRATEGY_DESIGN_SETTINGS_GLOBAL_TOOLTIP_FALLBACK;
}

export function settingsPeersTitle(t) {
  return typeof t === 'function'
    ? t(STRATEGY_DESIGN_SETTINGS_PEERS_TITLE_KEY, STRATEGY_DESIGN_SETTINGS_PEERS_TITLE_FALLBACK)
    : STRATEGY_DESIGN_SETTINGS_PEERS_TITLE_FALLBACK;
}

export function settingsPeersTooltip(t) {
  return typeof t === 'function'
    ? t(STRATEGY_DESIGN_SETTINGS_PEERS_TOOLTIP_KEY, STRATEGY_DESIGN_SETTINGS_PEERS_TOOLTIP_FALLBACK)
    : STRATEGY_DESIGN_SETTINGS_PEERS_TOOLTIP_FALLBACK;
}
