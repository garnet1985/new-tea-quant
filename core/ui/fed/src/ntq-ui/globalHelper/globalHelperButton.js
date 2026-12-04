import React from 'react';
import PropTypes from 'prop-types';
import RainbowButton from 'ntq-ui/rainbowButton';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import './style.scss';

const LOCALE_PREFIX = 'ui.ntq.';

function GlobalHelperButton({ onClick }) {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  return (
    <div className="ntq-global-helper__fab-slot">
      <RainbowButton
        size="lg"
        ring="still"
        mark="help"
        onClick={onClick}
        aria-label={t('ui.ntq.helper.open_aria', '打开页面引导')}
      />
    </div>
  );
}

GlobalHelperButton.propTypes = {
  onClick: PropTypes.func,
};

export default GlobalHelperButton;
