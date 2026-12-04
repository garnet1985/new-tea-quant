import React from 'react';
import AppBreadcrumbs from 'ntq-ui/appBreadcrumbs';
import PageBanner from 'ntq-ui/pageBanner';
import Loading from 'ui/progress/loading';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import './style.scss';

const SHELL_LOCALE_PREFIX = 'ui.ntq.';

/**
 * 标准页壳：面包屑 + Banner + 正文。
 *
 * 整页 loading 只有一种入口：本组件的 ``loading``（可再叠 ``localePrefix`` 词条就绪）。
 * 应用冷启动的整页 loading 在 ``LocaleBootstrap``（同为 Loading page）。
 * 局部懒加载请用 ``Loading variant="inline"``，不要在此之外再套一层整页 spinner。
 *
 * @example
 * <PageLayout
 *   localePrefix="ui.settings."
 *   breadcrumbsItems={[{ label: '制定策略', to: '/strategy-design' }]}
 *   breadcrumbsCurrent="设置"
 *   bannerTitle="设置"
 *   loading={!pageReady}
 * >
 *   {children}
 * </PageLayout>
 */
function PageLayout({
  breadcrumbsItems = [],
  breadcrumbsCurrent,
  bannerTitle,
  bannerDescription = null,
  bannerRightSlot = null,
  children = null,
  className = '',
  loading = false,
  /** 页面文案前缀：未就绪时并入整页 loading（与 data loading 同一块画面） */
  localePrefix = '',
  loadingMessage,
  showBreadcrumbs = true,
  showBanner = true,
}) {
  const { t } = useLocaleMessages(SHELL_LOCALE_PREFIX);
  const pagePrefix = String(localePrefix || '').trim();
  const { loading: localeLoading } = useLocaleMessages(pagePrefix);
  const busy = Boolean(loading) || Boolean(pagePrefix && localeLoading);

  const resolvedLoading = loadingMessage != null && loadingMessage !== ''
    ? loadingMessage
    : t('ui.ntq.page.loading', '正在加载…');
  const rootClass = ['ntq-page', className].filter(Boolean).join(' ');
  const bodyClass = [
    'ntq-page__body',
    busy ? 'is-loading' : '',
  ].filter(Boolean).join(' ');

  return (
    <div className={rootClass}>
      <div className="ntq-page__shell">
        {showBreadcrumbs ? (
          <AppBreadcrumbs items={breadcrumbsItems} current={breadcrumbsCurrent} />
        ) : null}
        {showBanner ? (
          <PageBanner
            title={bannerTitle}
            description={bannerDescription}
            rightSlot={bannerRightSlot}
          />
        ) : null}
        <div className={bodyClass}>
          {busy ? (
            <Loading variant="page" message={resolvedLoading} />
          ) : children}
        </div>
      </div>
    </div>
  );
}

export default PageLayout;
