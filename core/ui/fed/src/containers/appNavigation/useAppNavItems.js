import { useEffect, useMemo, useState } from 'react';
import { getShellSnapshot, subscribeShellSnapshot } from 'service/shellBus';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';

const LOCALE_PREFIX = 'ui.nav.';

/** 产品顶栏路由骨架（label 经 locale；应用层，不进 ntq-ui）。 */
const STATIC_NAV_DEFS = [
  {
    labelKey: 'ui.nav.strategy_design',
    labelFallback: '制定策略',
    to: '/strategy-design',
    icon: 'tactic',
  },
  {
    labelKey: 'ui.nav.scan',
    labelFallback: '策略选股',
    to: '/scan',
    icon: 'monitoring',
  },
  {
    labelKey: 'ui.nav.advanced',
    labelFallback: '高级功能',
    icon: 'dataObject',
    match: '/advanced',
    children: [
      {
        labelKey: 'ui.nav.tags',
        labelFallback: '特征标签',
        to: '/advanced/tags',
      },
      {
        labelKey: 'ui.nav.data_sources',
        labelFallback: '数据源接入',
        to: '/advanced/data-sources',
      },
      {
        labelKey: 'ui.nav.data_contracts',
        labelFallback: '数据契约',
        to: '/advanced/data-contracts',
      },
      {
        labelKey: 'ui.nav.market_rules',
        labelFallback: '市场规则',
        to: '/advanced/market-rules',
      },
      {
        labelKey: 'ui.nav.series_relation',
        labelFallback: '走势关联',
        to: '/advanced/series-relation',
      },
      {
        labelKey: 'ui.nav.dashboard',
        labelFallback: '数据看板',
        to: '/advanced/dashboard',
      },
      {
        labelKey: 'ui.nav.post_process',
        labelFallback: '扫描后机会处理',
        to: '/advanced/post-process',
      },
    ],
  },
];

const SETTINGS_DEF = {
  labelKey: 'ui.nav.settings',
  labelFallback: '设置',
  to: '/settings/membership',
  icon: 'settings',
  match: '/settings',
};

function mapNavDef(def, t) {
  const item = {
    label: t(def.labelKey, def.labelFallback),
    icon: def.icon,
    to: def.to,
    href: def.href,
    match: def.match,
  };
  if (Array.isArray(def.children) && def.children.length) {
    item.children = def.children.map((child) => mapNavDef(child, t));
  }
  return item;
}

function urlsFromShell(snap) {
  const urls = snap?.siteUrls;
  return {
    docsUrl: String(urls?.docsUrl || '').trim(),
    contactUrl: String(urls?.contactUrl || '').trim(),
  };
}

/**
 * 组装顶栏 AppNav items：静态路由（已译）+ 站点文档/反馈外链（壳层 shellBus）。
 */
export function useAppNavItems() {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const [docsUrl, setDocsUrl] = useState(() => urlsFromShell(getShellSnapshot()).docsUrl);
  const [contactUrl, setContactUrl] = useState(
    () => urlsFromShell(getShellSnapshot()).contactUrl,
  );

  useEffect(() => subscribeShellSnapshot((snap) => {
    const next = urlsFromShell(snap);
    setDocsUrl(next.docsUrl);
    setContactUrl(next.contactUrl);
  }), []);

  const items = useMemo(() => {
    const next = STATIC_NAV_DEFS.map((def) => mapNavDef(def, t));
    if (docsUrl) {
      next.push({
        label: t('ui.nav.docs', '文档'),
        href: docsUrl,
        icon: 'help',
      });
    }
    if (contactUrl) {
      next.push({
        label: t('ui.nav.feedback', '反馈'),
        href: contactUrl,
        icon: 'chat',
      });
    }
    next.push(mapNavDef(SETTINGS_DEF, t));
    return next;
  }, [docsUrl, contactUrl, t]);

  const ariaLabel = t('ui.nav.aria', '主导航');

  return { items, ariaLabel };
}

export default useAppNavItems;
