import request, { API_VERSION_PREFIX } from 'service/request';
import {
  SLOT_SETTINGS_CONTENT,
  SLOT_SETTINGS_NAV,
} from 'moduleProtocol/slots';

const API_MODULES_SLOTS = `${API_VERSION_PREFIX}/modules/slots`;
const API_MODULES = `${API_VERSION_PREFIX}/modules`;

function unwrapSlotPayload(json, slotId) {
  const root = json && typeof json === 'object' ? json : {};
  const data = root.data && typeof root.data === 'object' ? root.data : root;
  const message = root.message && typeof root.message === 'object' ? root.message : null;
  const body = data.items ? data : (message?.items ? message : data);
  const items = Array.isArray(body.items) ? body.items : [];
  return {
    api_version: root.api_version ?? body.api_version ?? 1,
    slot_id: body.slot_id || slotId,
    section: body.section,
    items,
  };
}

/**
 * @returns {Promise<{ api_version: number, slot_id: string, items: object[] }>}
 */
export async function fetchSettingsNavSlot() {
  const json = await request.getJson(`${API_MODULES_SLOTS}/${SLOT_SETTINGS_NAV}`, { silent: true });
  return unwrapSlotPayload(json, SLOT_SETTINGS_NAV);
}

/**
 * @param {string} section
 * @returns {Promise<{ api_version: number, slot_id: string, section: string, items: object[] }>}
 */
export async function fetchSettingsContentSlot(section) {
  const sec = String(section || '').trim();
  if (!sec) {
    throw new Error('settings_content 需要 section');
  }
  const qs = new URLSearchParams({ section: sec });
  const json = await request.getJson(
    `${API_MODULES_SLOTS}/${SLOT_SETTINGS_CONTENT}?${qs}`,
    { silent: true },
  );
  const payload = unwrapSlotPayload(json, SLOT_SETTINGS_CONTENT);
  return { ...payload, section: payload.section || sec };
}

/**
 * @param {string} moduleName e.g. infra.ai
 * @returns {Promise<{ module: string, values: Record<string, unknown> }>}
 */
export async function fetchModuleConf(moduleName) {
  const name = String(moduleName || '').trim();
  if (!name) throw new Error('需要 module name');
  const json = await request.getJson(`${API_MODULES}/${encodeURIComponent(name)}/conf`);
  const msg = json?.message || {};
  return {
    module: String(msg.module || name),
    values: msg.values && typeof msg.values === 'object' ? msg.values : {},
  };
}

/**
 * @param {string} moduleName
 * @param {Record<string, unknown>} values
 */
export async function saveModuleConf(moduleName, values) {
  const name = String(moduleName || '').trim();
  if (!name) throw new Error('需要 module name');
  const json = await request.putJson(`${API_MODULES}/${encodeURIComponent(name)}/conf`, {
    body: { values: values && typeof values === 'object' ? values : {} },
  });
  const msg = json?.message || {};
  return {
    module: String(msg.module || name),
    values: msg.values && typeof msg.values === 'object' ? msg.values : {},
  };
}

/** 从 content items 收集 conf_bind 模块名。 */
export function confBoundModulesFromItems(items) {
  const out = new Set();
  const walk = (node) => {
    if (!node || typeof node !== 'object') return;
    if (Array.isArray(node)) {
      node.forEach(walk);
      return;
    }
    if (node.meta?.conf_bind && node.module) out.add(String(node.module));
    if (node.ui) walk(node.ui);
    if (node.children) walk(node.children);
  };
  walk(items);
  return [...out];
}

export function navItemsFromSlot(items) {
  const list = Array.isArray(items) ? items : [];
  return list
    .map((item) => {
      const ui = item?.ui || {};
      if (ui.type && ui.type !== 'nav_item') return null;
      const section = String(ui.section || '').trim();
      if (!section) return null;
      return {
        id: section,
        label: String(ui.label || section),
        to: `/settings/${section}`,
        module: String(item.module || ''),
        order: Number(item.order) || 0,
      };
    })
    .filter(Boolean)
    .sort((a, b) => {
      if (a.order !== b.order) return a.order - b.order;
      return a.id.localeCompare(b.id);
    });
}

function unwrapModulesMessage(json) {
  const root = json && typeof json === 'object' ? json : {};
  const message = root.message && typeof root.message === 'object' ? root.message : {};
  const data = root.data && typeof root.data === 'object' ? root.data : null;
  return data && (data.modules || data.module || data.will_disable) ? data : message;
}

/**
 * @returns {Promise<object[]>}
 */
export async function fetchModulesCatalog() {
  const json = await request.getJson(`${API_MODULES}/catalog`, { silent: true });
  const body = unwrapModulesMessage(json);
  return Array.isArray(body.modules) ? body.modules : [];
}

/**
 * @param {string} moduleName
 * @returns {Promise<{ module: string, will_disable: string[], cascade: string[], requires_confirm: boolean }>}
 */
export async function fetchModuleDisablePreview(moduleName) {
  const name = String(moduleName || '').trim();
  if (!name) throw new Error('需要 module name');
  const json = await request.getJson(
    `${API_MODULES}/${encodeURIComponent(name)}/disable-preview`,
    { silent: true },
  );
  const body = unwrapModulesMessage(json);
  const will = Array.isArray(body.will_disable) ? body.will_disable.map(String) : [];
  const cascade = Array.isArray(body.cascade) ? body.cascade.map(String) : [];
  return {
    module: String(body.module || name),
    will_disable: will,
    cascade,
    requires_confirm: Boolean(body.requires_confirm ?? cascade.length),
  };
}

/**
 * @param {string} moduleName
 * @param {boolean} enabled
 * @param {{ cascade?: boolean }} [opts]
 */
export async function setModuleEnabled(moduleName, enabled, opts = {}) {
  const name = String(moduleName || '').trim();
  if (!name) throw new Error('需要 module name');
  const body = { enabled: Boolean(enabled) };
  if (opts.cascade) body.cascade = true;
  const json = await request.putJson(`${API_MODULES}/${encodeURIComponent(name)}/enabled`, {
    body,
  });
  const msg = unwrapModulesMessage(json);
  return {
    module: msg.module && typeof msg.module === 'object' ? msg.module : null,
    disabled: Array.isArray(msg.disabled) ? msg.disabled.map(String) : null,
  };
}
