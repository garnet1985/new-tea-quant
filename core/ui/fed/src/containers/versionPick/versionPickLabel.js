import React from 'react';
import HelpTooltip from 'ui/message/helpTooltip';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import { versionPickMarks } from './versionPickMarks';
import './style.scss';

const LOCALE_PREFIX = 'ui.version_pick.';

function stopRowAction(event) {
  event.preventDefault();
  event.stopPropagation();
}

function VersionMarkHints({ marks }) {
  return (
    <span className="ntq-version-pick-label__hints">
      {marks.map((mark) => (
        <span key={mark.key} className="ntq-version-pick-label__hint">
          <strong>{mark.label}</strong>
          {mark.hint}
        </span>
      ))}
    </span>
  );
}

export default function VersionPickLabel({ version, id, suffix }) {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const vid = String(id || version?.id || '').trim() || '—';
  const marks = versionPickMarks(version, t);
  return (
    <span className="ntq-version-pick-label">
      <span className="ntq-version-pick-label__id">{vid}</span>
      {suffix ? (
        <span className="ntq-version-pick-label__suffix">{suffix}</span>
      ) : null}
      {marks.map((mark) => (
        <span
          key={mark.key}
          className={`ntq-version-pick-label__mark ntq-version-pick-label__mark--${mark.key}`}
        >
          {mark.label}
        </span>
      ))}
      {marks.length > 0 ? (
        <span
          className="ntq-version-pick-label__help"
          onClick={stopRowAction}
          onMouseDown={stopRowAction}
          onPointerDown={stopRowAction}
          onKeyDown={stopRowAction}
        >
          <HelpTooltip
            title={<VersionMarkHints marks={marks} />}
            variant="help"
            iconSize={18}
            placement="right"
            ariaLabel={t('ui.version_pick.mark.help_aria', '版本标记说明')}
          />
        </span>
      ) : null}
    </span>
  );
}
