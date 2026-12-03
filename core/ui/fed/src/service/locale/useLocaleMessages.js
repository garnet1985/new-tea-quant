import { useEffect, useMemo, useState } from 'react';
import { fetchLocaleMessages } from 'api/localeApi';

function resolveTemplate(messages, key, fallback) {
  const token = String(key || '').trim();
  if (token && messages[token] != null && messages[token] !== '') {
    return String(messages[token]);
  }
  return String(fallback ?? '');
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
 * @param {string} prefix
 */
export function useLocaleMessages(prefix) {
  const needle = String(prefix || '').trim();
  const [messages, setMessages] = useState({});
  const [loading, setLoading] = useState(Boolean(needle));

  useEffect(() => {
    if (!needle) {
      setMessages({});
      setLoading(false);
      return undefined;
    }
    let cancelled = false;
    setLoading(true);
    fetchLocaleMessages(needle)
      .then((payload) => {
        if (cancelled) return;
        setMessages(
          payload.messages && typeof payload.messages === 'object'
            ? payload.messages
            : {},
        );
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
    const t = (key, fallback = '', vars = undefined) => (
      applyVars(resolveTemplate(messages, key, fallback), vars)
    );
    const tRich = (key, fallback = '', nodes = undefined) => (
      interpolateNodes(resolveTemplate(messages, key, fallback), nodes)
    );
    return { messages, t, tRich };
  }, [messages]);

  return { ...api, loading };
}

export default useLocaleMessages;
