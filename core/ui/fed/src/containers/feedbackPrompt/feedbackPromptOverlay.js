import React, { useEffect, useState } from 'react';
import PropTypes from 'prop-types';
import { Button, Icon, TextArea } from 'ui';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import './feedbackPromptOverlay.scss';

const LOCALE_PREFIX = 'ui.feedback_prompt.';

/**
 * Lightweight soft-feedback toast (bottom-right; not a consent gate).
 */
function FeedbackPromptOverlay({
  open = false,
  onSubmit,
  onLater,
}) {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const [rating, setRating] = useState('');
  const [text, setText] = useState('');
  const [mounted, setMounted] = useState(false);
  const [phase, setPhase] = useState('enter'); // enter | leave

  useEffect(() => {
    if (open) {
      setRating('');
      setText('');
      setMounted(true);
      setPhase('enter');
      return undefined;
    }
    if (!mounted) return undefined;
    setPhase('leave');
    return undefined;
  }, [open, mounted]);

  if (!mounted) return null;

  const canSend = rating === 'up' || rating === 'down';

  return (
    <div
      className="feedback-prompt-overlay"
      role="dialog"
      aria-modal="false"
      aria-labelledby="feedback-prompt-title"
    >
      <div
        className={`feedback-prompt-overlay__panel is-${phase}`}
        onAnimationEnd={() => {
          if (phase === 'leave') {
            setMounted(false);
          }
        }}
      >
        <h2
          id="feedback-prompt-title"
          className="feedback-prompt-overlay__title"
        >
          {t('ui.feedback_prompt.title', '这次体验怎么样？')}
        </h2>
        <p className="feedback-prompt-overlay__copy">
          {t(
            'ui.feedback_prompt.lead',
            '可选：点一下并写一句（也可跳过）。发送不需要额外授权。',
          )}
        </p>

        <div
          className="feedback-prompt-overlay__rating"
          role="group"
          aria-label={t('ui.feedback_prompt.aria_rating', '评价')}
        >
          <button
            type="button"
            aria-label={t('ui.feedback_prompt.up_aria', '满意')}
            aria-pressed={rating === 'up'}
            className={[
              'feedback-prompt-overlay__rate-btn',
              rating === 'up' ? 'is-active' : '',
            ].filter(Boolean).join(' ')}
            onClick={() => setRating('up')}
          >
            <Icon
              name="sentimentSatisfied"
              size={18}
              tone={rating === 'up' ? 'warning' : 'muted'}
              className="feedback-prompt-overlay__rate-icon"
            />
            <span>{t('ui.feedback_prompt.up', '满意')}</span>
          </button>
          <button
            type="button"
            aria-label={t('ui.feedback_prompt.down_aria', '不满意')}
            aria-pressed={rating === 'down'}
            className={[
              'feedback-prompt-overlay__rate-btn',
              rating === 'down' ? 'is-active' : '',
            ].filter(Boolean).join(' ')}
            onClick={() => setRating('down')}
          >
            <Icon
              name="sentimentDissatisfied"
              size={18}
              tone={rating === 'down' ? 'warning' : 'muted'}
              className="feedback-prompt-overlay__rate-icon"
            />
            <span>{t('ui.feedback_prompt.down', '不满意')}</span>
          </button>
        </div>

        <TextArea
          label={t('ui.feedback_prompt.text_label', '想说的话（可选）')}
          value={text}
          onChange={(e) => setText(e.target.value.slice(0, 2000))}
          rows={2}
          maxWidth={false}
          hint={t('ui.feedback_prompt.text_hint', '{n}/2000', { n: text.length })}
        />

        <div className="feedback-prompt-overlay__actions">
          <Button variant="ghost" onClick={onLater}>
            {t('ui.feedback_prompt.later', '以后再说')}
          </Button>
          <Button
            variant="primary"
            disabled={!canSend}
            onClick={() => onSubmit({ rating, text })}
          >
            {t('ui.feedback_prompt.send', '发送')}
          </Button>
        </div>
      </div>
    </div>
  );
}

FeedbackPromptOverlay.propTypes = {
  open: PropTypes.bool,
  onSubmit: PropTypes.func.isRequired,
  onLater: PropTypes.func.isRequired,
};

export default FeedbackPromptOverlay;
