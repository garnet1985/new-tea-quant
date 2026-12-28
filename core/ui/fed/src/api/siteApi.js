import request, { API_VERSION_PREFIX } from 'service/request';

const API_SITE = `${API_VERSION_PREFIX}/setup/site`;

/** Drupal 官网注册页；API 未返回时用此兜底。 */
export const FALLBACK_REGISTER_URL = 'https://www.new-tea.cn/zh-hans/user/register';

/** 文档总入口；API 未返回时用此兜底（与 site_target.docs_url 默认一致）。 */
export const FALLBACK_DOCS_URL = 'https://www.new-tea.cn/zh-hans/docs';

export function resolveRegisterUrl(url) {
  const next = String(url || '').trim();
  return next || FALLBACK_REGISTER_URL;
}

function readUrls(json) {
  const message = json?.message || {};
  const docs = message.docs && typeof message.docs === 'object' ? message.docs : {};
  return {
    disclaimerUrl: String(message.disclaimer_url || ''),
    licenseUrl: String(message.license_url || ''),
    contactUrl: String(message.contact_url || ''),
    docsUrl: String(message.docs_url || '').trim() || FALLBACK_DOCS_URL,
    registerUrl: String(message.register_url || ''),
    docs: {
      strategy: String(docs.strategy || ''),
      opportunities: String(docs.opportunities || ''),
      tag: String(docs.tag || ''),
      datasource: String(docs.datasource || ''),
      contract: String(docs.contract || ''),
    },
  };
}

/** 进页多处同时要站点 URL：合并成一次请求，短缓存避免 StrictMode/多挂载连打。 */
let _siteUrlsInflight = null;
let _siteUrlsCached = null;
let _siteUrlsCachedAt = 0;
const SITE_URLS_TTL_MS = 60_000;

export function fetchSiteUrls() {
  const now = Date.now();
  if (_siteUrlsCached && now - _siteUrlsCachedAt < SITE_URLS_TTL_MS) {
    return Promise.resolve(_siteUrlsCached);
  }
  if (_siteUrlsInflight) return _siteUrlsInflight;
  _siteUrlsInflight = request.getJson(API_SITE)
    .then((json) => {
      const urls = readUrls(json);
      _siteUrlsCached = urls;
      _siteUrlsCachedAt = Date.now();
      return urls;
    })
    .finally(() => {
      _siteUrlsInflight = null;
    });
  return _siteUrlsInflight;
}
