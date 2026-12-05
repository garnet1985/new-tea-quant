import React, {
  createContext,
  useContext,
  useEffect,
  useMemo,
  useState,
} from 'react';
import Loading from 'ui/progress/loading';
import { fetchLocale, fetchLocaleMessages } from 'api/localeApi';

/** 壳层首屏常用前缀：bootstrap 时预拉，避免顶栏先中文后英文。 */
const SHELL_PREFIXES = ['ui.nav.', 'ui.shell.', 'ui.ntq.'];

const LocaleContext = createContext({
  ready: false,
  lang: '',
  shellMessages: {},
});

export function useLocaleContext() {
  return useContext(LocaleContext);
}

/**
 * 应用最外层：先拿到当前语言 + 壳文案，再渲染路由。
 * 未就绪时用与 PageLayout 相同的整页 Loading（variant=page），不是第三种 loading。
 */
export function LocaleBootstrap({ children }) {
  const [ready, setReady] = useState(false);
  const [lang, setLang] = useState('');
  const [shellMessages, setShellMessages] = useState({});

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      fetchLocale().catch(() => ({ lang: '' })),
      ...SHELL_PREFIXES.map((prefix) => (
        fetchLocaleMessages(prefix).catch(() => ({ messages: {} }))
      )),
    ])
      .then(([locale, ...bags]) => {
        if (cancelled) return;
        const merged = {};
        bags.forEach((bag) => {
          const messages = bag?.messages && typeof bag.messages === 'object'
            ? bag.messages
            : {};
          Object.assign(merged, messages);
        });
        setLang(String(locale?.lang || bags[0]?.lang || ''));
        setShellMessages(merged);
        setReady(true);
      })
      .catch(() => {
        if (!cancelled) setReady(true);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const value = useMemo(
    () => ({ ready, lang, shellMessages }),
    [ready, lang, shellMessages],
  );

  if (!ready) {
    return (
      <div className="ntq-locale-bootstrap">
        <Loading variant="page" message="" />
      </div>
    );
  }

  return (
    <LocaleContext.Provider value={value}>
      {children}
    </LocaleContext.Provider>
  );
}

export default LocaleBootstrap;
