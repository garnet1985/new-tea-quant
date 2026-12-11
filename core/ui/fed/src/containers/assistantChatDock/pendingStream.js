import React, { useEffect, useState } from 'react';
import PropTypes from 'prop-types';
import LoadingBars from 'ui/progress/loadingBars';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';

const LOCALE_PREFIX = 'ui.assistant.';

function formatElapsed(seconds, t) {
  const total = Math.max(0, Math.floor(Number(seconds) || 0));
  if (total < 15) return '';
  if (total < 60) {
    return t('ui.assistant.pending.wait_sec', '已等待{n}秒', { n: total });
  }
  const minutes = Math.floor(total / 60);
  const rest = total % 60;
  return rest
    ? t('ui.assistant.pending.wait_min_sec', '已等待{m}分{s}秒', { m: minutes, s: rest })
    : t('ui.assistant.pending.wait_min', '已等待{m}分钟', { m: minutes });
}

/**
 * 进行中：显示后端回报的当前步骤，不再轮播假文案。
 */
function PendingStream({ step = '', onTick }) {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const [elapsedSec, setElapsedSec] = useState(0);
  const label = String(step || '').trim()
    || t('ui.assistant.pending.starting', '正在开始');
  const elapsedLabel = formatElapsed(elapsedSec, t);

  useEffect(() => {
    const timer = window.setInterval(() => {
      setElapsedSec((value) => value + 1);
    }, 1000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    onTick?.();
  }, [label, onTick]);

  return (
    <div className="ntq-assistant-dock__waiting" role="status" aria-live="polite">
      <LoadingBars size="sm" aria-label={label} />
      <span key={label} className="ntq-assistant-dock__waiting-text">
        {label}
        {elapsedLabel ? (
          <span className="ntq-assistant-dock__waiting-elapsed">
            {t('ui.assistant.pending.elapsed_wrap', '（{label}）', { label: elapsedLabel })}
          </span>
        ) : null}
      </span>
    </div>
  );
}

PendingStream.propTypes = {
  step: PropTypes.string,
  onTick: PropTypes.func,
};

export default PendingStream;
