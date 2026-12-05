import React from 'react';
import { Link as RouterLink } from 'react-router-dom';
import Message from 'ui/message/message';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import './style.scss';

const LOCALE_PREFIX = 'ui.data_end.';

function settingsLinkLabel(path, t) {
  const p = String(path || '').trim();
  if (p.includes('/membership')) {
    return t('ui.data_end.link_membership', '前往设置 → 会员');
  }
  if (p.includes('/settings/data') || p.endsWith('/data')) {
    return t('ui.data_end.link_settings_data', '前往设置 → 数据范围');
  }
  return t('ui.data_end.link_settings', '前往设置');
}

/**
 * 演示档 / as-of 截断提示。链接文案跟 ``truncation_settings_path`` 对齐
 *（会员页 vs 数据范围），扫描 / 数据源 / 标签列表共用。
 */
export default function DataEndTruncationAlert({ dataEnd, className = '' }) {
  const { t } = useLocaleMessages(LOCALE_PREFIX);

  if (!dataEnd?.is_end_date_truncated || !dataEnd?.truncation_hint) {
    return null;
  }

  const settingsPath = String(dataEnd.truncation_settings_path || '').trim();

  return (
    <Message status="warning" className={className}>
      {dataEnd.truncation_hint}
      {settingsPath ? (
        <>
          {' '}
          <RouterLink
            to={settingsPath}
            className="ntq-link ntq-data-end-truncation-alert__link"
          >
            {settingsLinkLabel(settingsPath, t)}
          </RouterLink>
          {' '}
          {t('ui.data_end.link_edit', '修改。')}
        </>
      ) : null}
    </Message>
  );
}
