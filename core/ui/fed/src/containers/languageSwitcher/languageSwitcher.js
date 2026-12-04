import React, { useCallback, useEffect, useRef, useState } from 'react';
import { fetchLocale, saveLocale } from 'api/localeApi';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import { flagComponent } from './flagAssets';
import './style.scss';

const MENU_CLOSE_DELAY_MS = 280;
const SHELL_PREFIX = 'ui.shell.';

function markFor(option, { className = '' } = {}) {
  const Flag = flagComponent(option?.flag);
  const markClass = ['ntq-lang-switcher__flag', className].filter(Boolean).join(' ');
  if (Flag) {
    return <Flag className={markClass} aria-hidden="true" focusable="false" />;
  }
  return (
    <span className={['ntq-lang-switcher__text-mark', className].filter(Boolean).join(' ')} aria-hidden="true">
      {option?.short || option?.code || '?'}
    </span>
  );
}

/**
 * 顶栏最右侧语言切换：内联圆形国旗（产品仅 en / zh_hans）。
 */
function LanguageSwitcher() {
  const { t } = useLocaleMessages(SHELL_PREFIX);
  const [lang, setLang] = useState('');
  const [available, setAvailable] = useState([]);
  const [open, setOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const closeTimerRef = useRef(null);

  const clearCloseTimer = useCallback(() => {
    if (closeTimerRef.current) {
      window.clearTimeout(closeTimerRef.current);
      closeTimerRef.current = null;
    }
  }, []);

  useEffect(() => () => clearCloseTimer(), [clearCloseTimer]);

  useEffect(() => {
    let cancelled = false;
    fetchLocale()
      .then((payload) => {
        if (cancelled) return;
        setLang(payload.lang);
        setAvailable(payload.available);
      })
      .catch(() => {
        if (!cancelled) {
          setLang('');
          setAvailable([]);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const openMenu = useCallback(() => {
    clearCloseTimer();
    setOpen(true);
  }, [clearCloseTimer]);

  const closeMenu = useCallback(() => {
    clearCloseTimer();
    setOpen(false);
  }, [clearCloseTimer]);

  const scheduleCloseMenu = useCallback(() => {
    clearCloseTimer();
    closeTimerRef.current = window.setTimeout(() => {
      setOpen(false);
      closeTimerRef.current = null;
    }, MENU_CLOSE_DELAY_MS);
  }, [clearCloseTimer]);

  const current = available.find((row) => row.code === lang) || null;

  const handleSelect = async (code) => {
    if (!code || code === lang || saving) {
      closeMenu();
      return;
    }
    setSaving(true);
    try {
      await saveLocale(code);
      window.location.reload();
    } catch (_err) {
      setSaving(false);
      closeMenu();
    }
  };

  if (!available.length) {
    return null;
  }

  return (
    <div
      className={['ntq-lang-switcher', open ? 'is-open' : ''].filter(Boolean).join(' ')}
      onMouseEnter={openMenu}
      onMouseLeave={scheduleCloseMenu}
    >
      <button
        type="button"
        className="ntq-lang-switcher__trigger"
        aria-haspopup="listbox"
        aria-expanded={open ? 'true' : 'false'}
        aria-label={current
          ? t('ui.shell.lang.trigger_current', '语言：{label}', { label: current.label })
          : t('ui.shell.lang.trigger', '切换语言')}
        disabled={saving}
        onClick={() => (open ? closeMenu() : openMenu())}
      >
        <span className="ntq-lang-switcher__orb">
          {markFor(current || { short: '…' }, { className: 'ntq-lang-switcher__flag--trigger' })}
          <span className="ntq-lang-switcher__sheen" aria-hidden="true" />
        </span>
      </button>
      <div
        className="ntq-lang-switcher__panel"
        role="listbox"
        aria-label={t('ui.shell.lang.list_aria', '选择语言')}
        aria-hidden={open ? 'false' : 'true'}
      >
        <div className="ntq-lang-switcher__panel-inner">
          {available.map((option, index) => {
            const selected = option.code === lang;
            return (
              <button
                key={option.code}
                type="button"
                role="option"
                aria-selected={selected ? 'true' : 'false'}
                className={[
                  'ntq-lang-switcher__item',
                  selected ? 'is-selected' : '',
                ].filter(Boolean).join(' ')}
                style={{ '--ntq-lang-i': index }}
                disabled={saving}
                tabIndex={open ? 0 : -1}
                onClick={() => handleSelect(option.code)}
              >
                <span className="ntq-lang-switcher__item-flag">
                  {markFor(option)}
                  <span className="ntq-lang-switcher__sheen" aria-hidden="true" />
                </span>
                <span className="ntq-lang-switcher__label">{option.label}</span>
                {selected ? (
                  <span className="ntq-lang-switcher__check" aria-hidden="true" />
                ) : null}
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}

export default LanguageSwitcher;
