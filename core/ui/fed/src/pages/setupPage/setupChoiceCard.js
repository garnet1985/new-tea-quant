import React, { useEffect, useMemo, useState } from 'react';
import { Button, Message } from 'ui';
import { FALLBACK_REGISTER_URL, fetchSiteUrls, resolveRegisterUrl } from 'api/siteApi';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import { buildSetupChoiceCopy } from './setup.helpers';
import './setupChoiceCard.scss';

const LOCALE_PREFIX = 'ui.setup.';

function SetupChoiceCard({
  stepId,
  errorMessage = '',
  submitting = false,
  packageHint = '',
  onConfirm,
  onSkip,
}) {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const choiceCopy = useMemo(() => buildSetupChoiceCopy(t), [t]);
  const copy = choiceCopy[stepId] || {
    title: t('ui.setup.choice.continue_title', '继续？'),
    layout: 'buttons',
    body: '',
    confirmLabel: t('ui.setup.choice.continue', '继续'),
    skipLabel: t('ui.setup.choice.skip', '跳过'),
  };
  const [registerUrl, setRegisterUrl] = useState(FALLBACK_REGISTER_URL);

  useEffect(() => {
    let cancelled = false;
    fetchSiteUrls()
      .then((urls) => {
        if (!cancelled) {
          setRegisterUrl(resolveRegisterUrl(urls.registerUrl));
        }
      })
      .catch(() => {
        if (!cancelled) {
          setRegisterUrl(FALLBACK_REGISTER_URL);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (copy.layout === 'cards' && Array.isArray(copy.choices) && copy.choices.length > 0) {
    return (
      <section className="setup-choice-card">
        <h3 className="setup-choice-card__title">{copy.title}</h3>
        <p className="setup-choice-card__intro ntq-muted">
          {copy.introBeforeLink}
          <a
            className="ntq-link"
            href={registerUrl}
            target="_blank"
            rel="noopener noreferrer"
          >
            {copy.introLinkLabel}
          </a>
          {copy.introAfterLink}
        </p>
        {packageHint ? (
          <Message status="info">{packageHint}</Message>
        ) : null}
        {errorMessage ? (
          <Message status="error">{errorMessage}</Message>
        ) : null}
        <div className="setup-choice-card__options">
          {copy.choices.map((choice) => {
            const select = () => {
              if (choice.skip) {
                onSkip();
                return;
              }
              onConfirm();
            };
            return (
              <button
                key={choice.id}
                type="button"
                className="setup-choice-card__option"
                disabled={submitting}
                onClick={select}
              >
                <span className="setup-choice-card__option-title">{choice.title}</span>
                <span className="setup-choice-card__option-desc ntq-muted">
                  {choice.description}
                </span>
              </button>
            );
          })}
        </div>
      </section>
    );
  }

  return (
    <section className="setup-choice-card setup-choice-card--simple">
      <h3 className="setup-choice-card__title">{copy.title}</h3>
      {copy.body ? (
        <p className="setup-choice-card__body ntq-muted">{copy.body}</p>
      ) : null}
      {errorMessage ? (
        <Message status="error">{errorMessage}</Message>
      ) : null}
      <div className="setup-choice-card__actions">
        <Button
          variant="primary"
          disabled={submitting}
          onClick={onConfirm}
        >
          {copy.confirmLabel}
        </Button>
        <Button
          variant="glass"
          disabled={submitting}
          onClick={onSkip}
        >
          {copy.skipLabel}
        </Button>
      </div>
    </section>
  );
}

export default SetupChoiceCard;
