import React from 'react';
import PropTypes from 'prop-types';
import { Loading } from 'ui';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import StrategyDesignBreadcrumbCurrent from './breadcrumbCurrent';
import StrategyDesignMetaBar from './metaBar';
import StrategyDesignMetaDialogs from './metaDialogs';
import { StrategyDesignProvider } from './strategyDesignContext';
import { StrategyDesignWorkbenchProvider, useStrategyDesignWorkbenchContext } from './strategyDesignWorkbenchContext';
import StrategyDesignShell from './strategyDesignShell';
import StrategyDesignStepPage from './strategyDesignStepPage';

const LOCALE_PREFIX = 'ui.strategy.';

function StrategyDesignBody() {
  const wb = useStrategyDesignWorkbenchContext();
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  if (wb.isLoadingSettings) {
    return (
      <div className="ntq-page__body strategy-design-shell__body is-loading">
        <Loading
          variant="page"
          message={t('ui.strategy.design.loading', '正在加载策略工作台…')}
          className="ntq-loading--min-48vh"
        />
      </div>
    );
  }

  return (
    <>
      <StrategyDesignMetaBar />
      <StrategyDesignMetaDialogs />
      <div className="ntq-page__body strategy-design-shell__body">
        <StrategyDesignStepPage />
      </div>
    </>
  );
}

function StrategyDesign({ strategyName, step }) {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const navLabel = t('ui.strategy.design.nav_label', '制定策略');
  const allLabel = t('ui.strategy.list.breadcrumb_current', '所有策略');

  return (
    <StrategyDesignProvider key={strategyName} strategyName={strategyName} initialStep={step}>
      <StrategyDesignWorkbenchProvider>
        <StrategyDesignShell
          breadcrumbsItems={[
            { label: navLabel, to: '/strategy-design' },
            { label: allLabel, to: '/strategy-design' },
          ]}
          breadcrumbsCurrent={<StrategyDesignBreadcrumbCurrent />}
        >
          <StrategyDesignBody />
        </StrategyDesignShell>
      </StrategyDesignWorkbenchProvider>
    </StrategyDesignProvider>
  );
}

StrategyDesign.propTypes = {
  strategyName: PropTypes.string.isRequired,
  step: PropTypes.string.isRequired,
};

export default StrategyDesign;
