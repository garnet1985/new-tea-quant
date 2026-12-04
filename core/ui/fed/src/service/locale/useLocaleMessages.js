import { useEffect, useMemo, useState } from 'react';
import { useLocaleContext } from './LocaleBootstrap';
import { fetchLocaleMessagesCached } from './localeMessagesCache';

/** 与 BFF ``missing_message_key`` 对齐：缺词条可见，不静默用别的语言。 */
export function missingMessageKey(key) {
  const token = String(key || '').trim();
  return token ? `⟪${token}⟫` : '⟪⟫';
}

/**
 * @param {Record<string, string>} messages
 * @param {string} key
 * @param {string} [fallback] 仅当前语言为 ``zh_hans`` 时可用（产品源文案）
 * @param {string} [lang]
 * @param {{ loading?: boolean }} [opts] loading 且尚无命中时返回空串，避免闪中文 / ⟪key⟫
 */
export function resolveTemplate(
  messages,
  key,
  fallback = '',
  lang = '',
  opts = {},
) {
  const token = String(key || '').trim();
  if (token && messages[token] != null && messages[token] !== '') {
    return String(messages[token]);
  }
  const code = String(lang || '').trim().toLowerCase();
  // 语言尚未就绪或词条仍在拉取：不回落中文 fallback，留给 Loading 盖住
  if (!code || opts.loading) {
    return '';
  }
  if (code === 'zh_hans') {
    const fb = String(fallback ?? '');
    if (fb) return fb;
  }
  return missingMessageKey(token || key);
}

function applyVars(template, vars) {
  let text = String(template || '');
  if (!vars || typeof vars !== 'object') return text;
  Object.keys(vars).forEach((name) => {
    text = text.split(`{${name}}`).join(String(vars[name]));
  });
  return text;
}

/** 把 ``{name}`` 拆成文本与 React 节点交错数组（语序随模板走）。 */
export function interpolateNodes(template, nodes = {}) {
  const text = String(template || '');
  const re = /\{(\w+)\}/g;
  const out = [];
  let last = 0;
  let match = re.exec(text);
  while (match) {
    if (match.index > last) out.push(text.slice(last, match.index));
    const name = match[1];
    out.push(
      Object.prototype.hasOwnProperty.call(nodes, name) ? nodes[name] : match[0],
    );
    last = match.index + match[0].length;
    match = re.exec(text);
  }
  if (last < text.length) out.push(text.slice(last));
  return out;
}

/**
 * 拉 BFF 已译扁平文案。FED 不做第二套 i18n。
 * 与 ``LocaleBootstrap`` 共享当前 ``lang``；壳前缀可命中 bootstrap 缓存。
 * @param {string} prefix
 */
export function useLocaleMessages(prefix) {
  const needle = String(prefix || '').trim();
  const { lang: bootLang, shellMessages, ready: bootReady } = useLocaleContext();
  const [messages, setMessages] = useState(() => (
    needle && shellMessages
      ? Object.fromEntries(
        Object.entries(shellMessages).filter(([key]) => key.startsWith(needle)),
      )
      : {}
  ));
  const [lang, setLang] = useState(() => String(bootLang || ''));
  const [loading, setLoading] = useState(Boolean(needle));

  useEffect(() => {
    if (bootLang) setLang(String(bootLang));
  }, [bootLang]);

  useEffect(() => {
    if (!needle) {
      setMessages({});
      setLoading(false);
      return undefined;
    }
    let cancelled = false;
    setLoading(true);
    fetchLocaleMessagesCached(needle)
      .then((payload) => {
        if (cancelled) return;
        setMessages(
          payload.messages && typeof payload.messages === 'object'
            ? payload.messages
            : {},
        );
        if (payload.lang) setLang(String(payload.lang));
      })
      .catch(() => {
        if (!cancelled) setMessages({});
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [needle]);

  const api = useMemo(() => {
    const merged = { ...shellMessages, ...messages };
    const pending = Boolean(needle) && (loading || !bootReady || !lang);
    const t = (key, fallback = '', vars = undefined) => (
      applyVars(
        resolveTemplate(merged, key, fallback, lang, { loading: pending }),
        vars,
      )
    );
    const tRich = (key, fallback = '', nodes = undefined) => (
      interpolateNodes(
        resolveTemplate(merged, key, fallback, lang, { loading: pending }),
        nodes,
      )
    );
    return { messages: merged, lang, t, tRich, loading: pending };
  }, [messages, lang, shellMessages, loading, bootReady, needle]);

  return { ...api, loading: api.loading };
}

export default useLocaleMessages;
