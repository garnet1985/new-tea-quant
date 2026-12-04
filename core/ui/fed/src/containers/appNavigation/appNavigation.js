import React from 'react';
import AppBrand from 'ntq-ui/appBrand';
import AppNav from 'ntq-ui/appNav';
import AppVersion from 'containers/appVersion';
import MemberStrip from 'containers/memberStrip';
import LanguageSwitcher from 'containers/languageSwitcher';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import { useAppNavItems } from './useAppNavItems';
import './style.scss';

const SHELL_PREFIX = 'ui.shell.';
const DEFAULT_BRAND_NAME = 'New Tea Quant';

/**
 * 全局顶栏：品牌 + 导航 + 语言（最右）+ 会员条。
 * 壳用语义 HTML；Brand / Nav 用 ntq-ui；会员条仍为业务 container。
 */
function AppNavigation() {
  const { items, ariaLabel } = useAppNavItems();
  const { t } = useLocaleMessages(SHELL_PREFIX);

  return (
    <header className="ntq-app-header">
      <div className="ntq-app-header__toolbar">
        <div className="ntq-content-inner ntq-app-header__band">
          <div className="ntq-app-header__inner">
            <AppBrand
              version={<AppVersion />}
              aria-label={t(
                'ui.shell.brand.home_aria',
                '返回 {name} 首页',
                { name: DEFAULT_BRAND_NAME },
              )}
            />
            <div className="ntq-app-header__end">
              <AppNav items={items} aria-label={ariaLabel} />
              <LanguageSwitcher />
            </div>
          </div>
          <MemberStrip />
        </div>
      </div>
    </header>
  );
}

export default AppNavigation;
