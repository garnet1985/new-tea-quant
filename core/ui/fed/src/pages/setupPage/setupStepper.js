import React, { useMemo } from 'react';
import { Stepper } from 'ui';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import { setupStepName } from './setupStepLocale';
import './setupStepper.scss';

const LOCALE_PREFIX = 'ui.setup.';

function SetupStepper({ definition, completedIds, activeStep }) {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const completed = useMemo(() => new Set(completedIds), [completedIds]);
  const activeId = activeStep >= 0 && definition[activeStep]
    ? definition[activeStep].id
    : null;

  const items = useMemo(
    () => (definition || []).map((step, index) => {
      let status = 'idle';
      if (completed.has(step.id)) status = 'done';
      else if (index === activeStep) status = 'running';
      return {
        id: step.id,
        no: index + 1,
        label: setupStepName(step, t),
        status,
      };
    }),
    [activeStep, completed, definition, t],
  );

  return (
    <div className="setup-page__stepper">
      <Stepper
        layout="spread"
        showLabels
        className="setup-page__stepper-track"
        activeId={activeId}
        items={items}
        showProgress={false}
        aria-label={t('ui.setup.stepper.aria', '安装步骤')}
      />
    </div>
  );
}

export default React.memo(SetupStepper);
