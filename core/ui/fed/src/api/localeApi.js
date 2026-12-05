import request, { API_VERSION_PREFIX } from 'service/request';

const API_LOCALE = `${API_VERSION_PREFIX}/locale`;
const API_LOCALE_MESSAGES = `${API_LOCALE}/messages`;

/**
 * @returns {Promise<{ lang: string, available: Array<{ code: string, label: string, short: string, flag: string|null }> }>}
 * `flag` 为 ISO 3166-1 alpha-2（如 cn/gb），供本地 SVG；非 emoji。
 */
export async function fetchLocale() {
  const json = await request.getJson(API_LOCALE, { silent: true });
  const msg = json?.message || json?.data || json || {};
  const available = Array.isArray(msg.available) ? msg.available : [];
  return {
    lang: String(msg.lang || ''),
    available: available.map((row) => ({
      code: String(row?.code || ''),
      label: String(row?.label || row?.code || ''),
      short: String(row?.short || row?.code || ''),
      flag: row?.flag == null || row?.flag === ''
        ? null
        : String(row.flag).trim().toLowerCase(),
    })).filter((row) => row.code),
  };
}

/**
 * BFF 已译扁平文案（FED 不做第二套 i18n）。
 * @param {string} [prefix]
 * @returns {Promise<{ lang: string, prefix: string, messages: Record<string, string> }>}
 */
export async function fetchLocaleMessages(prefix = '') {
  const qs = new URLSearchParams();
  const needle = String(prefix || '').trim();
  if (needle) qs.set('prefix', needle);
  const url = qs.toString() ? `${API_LOCALE_MESSAGES}?${qs}` : API_LOCALE_MESSAGES;
  const json = await request.getJson(url, { silent: true });
  const msg = json?.message || json?.data || json || {};
  const raw = msg.messages && typeof msg.messages === 'object' ? msg.messages : {};
  const messages = {};
  Object.keys(raw).forEach((key) => {
    messages[key] = String(raw[key] ?? '');
  });
  return {
    lang: String(msg.lang || ''),
    prefix: String(msg.prefix || needle),
    messages,
  };
}


/**
 * @param {string} lang
 */
export async function saveLocale(lang) {
  const code = String(lang || '').trim();
  if (!code) throw new Error('需要 lang');
  const json = await request.putJson(API_LOCALE, { body: { lang: code } });
  const msg = json?.message || {};
  return {
    lang: String(msg.lang || code),
    available: Array.isArray(msg.available) ? msg.available : [],
  };
}
