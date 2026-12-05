/**
 * 协议 `ui.type` → 渲染器注册表（v1 种子；按 core 模块需要再扩）。
 * 键名与 docs/backlog/user_extensibility/PROTOCOL.md 白名单对齐。
 */

/** 展示型 `text` ≠ 输入型 `text_input`。 */
export const MODULE_UI_TYPES = Object.freeze([
  'nav_item',
  'section',
  'message',
  'text',
  'button',
  'text_input',
  'number',
  'switch',
  'select',
]);


export function isKnownUiType(type) {
  return MODULE_UI_TYPES.includes(type);
}
