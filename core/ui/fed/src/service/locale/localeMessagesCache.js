import { fetchLocaleMessages } from 'api/localeApi';

/** prefix → { promise?, data? }；同页多处 useLocaleMessages 共用一次请求。 */
const cache = new Map();

/**
 * @param {string} [prefix]
 * @returns {Promise<{ lang: string, prefix: string, messages: Record<string, string> }>}
 */
export function fetchLocaleMessagesCached(prefix = '') {
  const needle = String(prefix || '').trim();
  const hit = cache.get(needle);
  if (hit?.data) return Promise.resolve(hit.data);
  if (hit?.promise) return hit.promise;

  const entry = { promise: null, data: null };
  entry.promise = fetchLocaleMessages(needle)
    .then((payload) => {
      entry.data = payload;
      entry.promise = null;
      return payload;
    })
    .catch((err) => {
      cache.delete(needle);
      throw err;
    });
  cache.set(needle, entry);
  return entry.promise;
}

export function clearLocaleMessagesCache() {
  cache.clear();
}
