import React from 'react';
import { Button, Dialog, Icon, TextArea } from 'ui';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import { formatMoney } from './decisionFormat';
import {
  cashFromShares,
  lotRule,
  opportunityStockLabel,
  shareStepJump,
} from './decisionPlayHelpers';

export const NOTE_MAX = 2000;
const LOCALE_PREFIX = 'ui.decision.';

export function SuggestedSharesCell({ suggestedCash, suggestedShares, basis, held }) {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  if (held) return '—';
  const hasCash = suggestedCash != null && suggestedCash > 0;
  const hasShares = suggestedShares != null && suggestedShares > 0;
  const basisEl = basis ? <span className="decision-suggest-basis">{basis}</span> : null;
  if (!hasShares) {
    return (
      <span className="decision-suggest-cell">
        —
        {basisEl}
      </span>
    );
  }
  return (
    <span className="decision-suggest-cell">
      {t('ui.decision.invest.shares_unit', '{n} 股', {
        n: Number(suggestedShares).toLocaleString(),
      })}
      {hasCash ? (
        <span className="decision-suggest-shares">
          {t('ui.decision.invest.about_cash', '约 {n} 元', {
            n: Number(suggestedCash).toLocaleString(),
          })}
        </span>
      ) : null}
      {basisEl}
    </span>
  );
}

export function ShareCapsule({
  disabled,
  draft,
  error,
  lotStep,
  ticker,
  onDraftChange,
  onStep,
}) {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const jump = shareStepJump(lotStep);
  const stopRow = (event) => event.stopPropagation();
  return (
    <span className={`decision-shares-capsule${error ? ' is-error' : ''}${disabled ? ' is-disabled' : ''}`}>
      <button
        type="button"
        className="decision-capsule-btn"
        disabled={disabled}
        aria-label={t('ui.decision.invest.dec_aria', '减少 {n} 股', { n: jump })}
        onClick={(event) => {
          event.stopPropagation();
          onStep(-1);
        }}
        onMouseDown={(event) => {
          event.preventDefault();
          event.stopPropagation();
        }}
      >
        −
      </button>
      <input
        className="decision-capsule-input"
        type="text"
        inputMode="numeric"
        disabled={disabled}
        value={draft}
        placeholder={t('ui.decision.invest.shares_ph', '股数')}
        aria-label={t('ui.decision.invest.shares_aria', '投资股数 {ticker}', {
          ticker: ticker || '',
        })}
        onClick={stopRow}
        onMouseDown={stopRow}
        onChange={(event) => onDraftChange(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === 'ArrowUp') {
            event.preventDefault();
            onStep(1);
          }
          if (event.key === 'ArrowDown') {
            event.preventDefault();
            onStep(-1);
          }
        }}
      />
      <button
        type="button"
        className="decision-capsule-btn"
        disabled={disabled}
        aria-label={t('ui.decision.invest.inc_aria', '增加 {n} 股', { n: jump })}
        onClick={(event) => {
          event.stopPropagation();
          onStep(1);
        }}
        onMouseDown={(event) => {
          event.preventDefault();
          event.stopPropagation();
        }}
      >
        +
      </button>
    </span>
  );
}

export function InvestOpenCell({ disabled, shares, note, onOpen }) {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const n = Number(shares) || 0;
  const noteText = String(note || '').trim();
  return (
    <span className="decision-invest-cell">
      <Button
        variant={n > 0 ? 'glass' : 'primary'}
        className="decision-invest-open"
        disabled={disabled}
        onClick={(event) => {
          event.stopPropagation();
          onOpen();
        }}
      >
        {n > 0
          ? t('ui.decision.invest.invested', '已投 {n} 股', {
            n: n.toLocaleString(),
          })
          : t('ui.decision.invest.open', '投资')}
      </Button>
      {n > 0 && noteText ? (
        <span
          className="decision-invest-note-icon"
          title={noteText}
          aria-label={t('ui.decision.invest.note_aria', '买入笔记')}
          onClick={(event) => event.stopPropagation()}
          onMouseDown={(event) => event.stopPropagation()}
        >
          <Icon name="chat" size="sm" />
        </span>
      ) : null}
    </span>
  );
}

export function InvestDialog({
  row,
  open,
  shares,
  note,
  error,
  submitting,
  onSharesChange,
  onNoteChange,
  onStep,
  onApplySuggested,
  onClear,
  onCancel,
  onConfirm,
}) {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const { lotStep } = lotRule(row || {});
  const parsed = Number(shares);
  const notional = Number.isFinite(parsed) && parsed > 0
    ? formatMoney(cashFromShares(parsed, row?.price))
    : '';
  const hasSuggested = row?.suggestedShares != null && Number(row.suggestedShares) > 0;
  const suggestedCash = row?.suggestedCash != null && Number(row.suggestedCash) > 0
    ? Number(row.suggestedCash)
    : null;
  const picked = Number(row?.pickedShares || 0) > 0;
  const suggestedShares = Number(row?.suggestedShares) || 0;
  const usingSuggested = hasSuggested && parsed === suggestedShares;
  const namePart = row
    ? t('ui.decision.invest.title_name', ' {label}', {
      label: opportunityStockLabel(row),
    })
    : '';
  return (
    <Dialog
      open={open}
      onClose={submitting ? undefined : onCancel}
      title={t('ui.decision.invest.title', '投资{name}', { name: namePart })}
      size="sm"
      className="decision-invest-dialog"
      actions={(
        <>
          {picked ? (
            <Button variant="glass" onClick={onClear} disabled={submitting}>
              {t('ui.decision.invest.clear', '取消本次投资')}
            </Button>
          ) : (
            <Button variant="ghost" onClick={onCancel} disabled={submitting}>
              {t('ui.decision.invest.cancel', '取消')}
            </Button>
          )}
          <Button variant="primary" onClick={onConfirm} disabled={submitting}>
            {t('ui.decision.invest.confirm', '确认')}
          </Button>
        </>
      )}
    >
      {row ? (
        <div className="decision-invest-form">
          <div className="decision-invest-metrics">
            <div className="decision-invest-metric">
              <span className="decision-invest-metric__label">
                {t('ui.decision.invest.price_label', '成交价')}
              </span>
              <span className="decision-invest-metric__value">
                {formatMoney(row.price)}
              </span>
            </div>
            <div className="decision-invest-metric">
              <span className="decision-invest-metric__label">
                {t('ui.decision.invest.notional_label', '预计金额')}
              </span>
              <span className="decision-invest-metric__value">
                {notional || '—'}
              </span>
            </div>
          </div>
          {hasSuggested ? (
            <button
              type="button"
              className={`decision-invest-suggest${usingSuggested ? ' is-active' : ''}`}
              onClick={onApplySuggested}
              disabled={submitting}
            >
              <span className="decision-invest-suggest__kicker">
                {t('ui.decision.invest.suggest', '推荐买入')}
              </span>
              <span className="decision-invest-suggest__main">
                {t('ui.decision.invest.suggest_btn', '{shares} 股', {
                  shares: suggestedShares.toLocaleString(),
                })}
                {suggestedCash != null
                  ? t('ui.decision.invest.suggest_cash', '（约 {cash} 元）', {
                    cash: Number(suggestedCash).toLocaleString(),
                  })
                  : ''}
              </span>
              {row.suggestedBasis ? (
                <span className="decision-invest-suggest__basis">
                  {row.suggestedBasis}
                </span>
              ) : null}
            </button>
          ) : (
            <span className="ntq-muted">
              {t('ui.decision.invest.no_suggest', '暂无推荐买入')}
            </span>
          )}
          <div className="decision-invest-shares">
            <span className="ntq-decision-subtitle ntq-decision-strong">
              {t('ui.decision.invest.shares_label', '股数')}
            </span>
            <ShareCapsule
              disabled={submitting}
              draft={shares}
              error={error}
              lotStep={lotStep}
              ticker={row.ticker}
              onDraftChange={onSharesChange}
              onStep={onStep}
            />
            {error ? (
              <div className="ntq-caption ntq-decision-error">
                {error}
              </div>
            ) : null}
          </div>
          <TextArea
            label={t('ui.decision.invest.note_label', '买入笔记（可选）')}
            placeholder={t(
              'ui.decision.invest.note_ph',
              '为什么买、仓位想法、风险…',
            )}
            value={note}
            onChange={(event) => onNoteChange(event.target.value)}
            fullWidth
            disabled={submitting}
            inputProps={{ maxLength: NOTE_MAX }}
            maxWidth={false}
            hint={`${String(note || '').length}/${NOTE_MAX}`}
            rows={2}
          />
        </div>
      ) : null}
    </Dialog>
  );
}
