import React from 'react';
import { Button, DefinitionList, Dialog } from 'ui';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import {
  buildMonthCells,
  calendarActionDetail,
  calendarActionLabel,
  calendarActionNote,
  calendarDayKey,
  formatMoney,
  monthTitle,
} from './decisionFormat';

const LOCALE_PREFIX = 'ui.decision.';
const WEEKDAY_HEAD_KEYS = [
  ['ui.decision.cal.head_mon', '一'],
  ['ui.decision.cal.head_tue', '二'],
  ['ui.decision.cal.head_wed', '三'],
  ['ui.decision.cal.head_thu', '四'],
  ['ui.decision.cal.head_fri', '五'],
  ['ui.decision.cal.head_sat', '六'],
  ['ui.decision.cal.head_sun', '日'],
];

export function CalendarActionDialog({ action, open, onClose }) {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const closeLabel = t('ui.decision.cal.close', '关闭');
  if (!action) {
    return (
      <Dialog
        open={open}
        onClose={onClose}
        title={t('ui.decision.cal.fill', '成交')}
        size="sm"
        actions={<Button variant="ghost" onClick={onClose}>{closeLabel}</Button>}
      />
    );
  }
  const note = String(action.note || '').trim();
  const sideTitle = action.side === 'sell'
    ? t('ui.decision.cal.detail_sell', '卖出明细')
    : t('ui.decision.cal.detail_buy', '买入明细');
  return (
    <Dialog
      open={open}
      onClose={onClose}
      title={sideTitle}
      size="sm"
      actions={<Button variant="primary" onClick={onClose}>{closeLabel}</Button>}
    >
      <DefinitionList
        items={[
          {
            label: t('ui.decision.cal.symbol', '标的'),
            value: action.name || action.ticker || '—',
          },
          action.ticker && action.ticker !== action.name
            ? { label: t('ui.decision.cal.code', '代码'), value: action.ticker }
            : null,
          {
            label: t('ui.decision.cal.shares', '股数'),
            value: t('ui.decision.cal.shares_val', '{n} 股', {
              n: Number(action.shares || 0).toLocaleString(),
            }),
          },
          { label: t('ui.decision.cal.amount', '金额'), value: formatMoney(action.amount) },
        ].filter(Boolean)}
      />
      {note ? (
        <>
          <span className="ntq-decision-subtitle ntq-decision-strong">
            {t('ui.decision.cal.buy_note', '买入笔记')}
          </span>
          <span className="decision-buy-note">
            {note}
          </span>
        </>
      ) : null}
    </Dialog>
  );
}

export function CalendarEventChip({ className, label, detail, note, onClick }) {
  const chipClass = `decision-cal-event ${className || ''}`.trim();
  const noteText = String(note || '').trim();
  const tip = [detail || label, noteText].filter(Boolean).join('\n');
  const body = onClick ? (
    <button type="button" className={chipClass} title={tip || undefined} onClick={onClick}>
      {label}
    </button>
  ) : (
    <span className={chipClass} title={tip || undefined}>{label}</span>
  );
  return body;
}

export function MonthGrid({ year, month, clockDate, days, rangeStart, rangeEnd, onActionClick }) {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const cells = buildMonthCells(year, month);
  const title = monthTitle(year, month, t);
  return (
    <div
      className="decision-month-grid"
      role="grid"
      aria-label={t('ui.decision.cal.grid_aria', '{title} 事件日历', { title })}
    >
      {WEEKDAY_HEAD_KEYS.map(([key, fallback]) => {
        const label = t(key, fallback);
        return (
          <div key={key} className="decision-month-head">
            {label}
          </div>
        );
      })}
      {cells.map((date, index) => {
        if (!date) {
          return <div key={`empty-${index}`} className="decision-month-cell is-pad" />;
        }
        const clockDay = calendarDayKey(clockDate);
        const rangeStartDay = calendarDayKey(rangeStart);
        const rangeEndDay = calendarDayKey(rangeEnd);
        const outOfRange = (rangeStartDay && date < rangeStartDay)
          || (rangeEndDay && date > rangeEndDay);
        const future = Boolean(clockDay && date > clockDay);
        const day = !outOfRange && !future ? days[date] : null;
        const oppCount = Number(day?.oppCount) || 0;
        const actions = Array.isArray(day?.actions) ? day.actions : [];
        const hasEvents = oppCount > 0 || actions.length > 0;
        return (
          <div key={date} className={[
              'decision-month-cell',
              clockDay && date === clockDay ? 'is-now' : '',
              outOfRange ? 'is-out' : '',
              future ? 'is-future' : '',
              hasEvents ? 'has-events' : '',
            ].filter(Boolean).join(' ')}>
            <span className="decision-month-cell__num">{Number(date.slice(8))}</span>
            <span className="decision-month-cell__events">
              {oppCount > 0 ? (
                <CalendarEventChip
                  className="is-opp"
                  label={t('ui.decision.cal.opp_count', '发现{n}个机会', { n: oppCount })}
                />
              ) : null}
              {actions.map((action, actionIndex) => (
                <CalendarEventChip
                  key={`${action.side}-${action.ticker}-${actionIndex}`}
                  className={`is-${action.side}`}
                  label={calendarActionLabel(action, t)}
                  detail={calendarActionDetail(action, t)}
                  note={calendarActionNote(action)}
                  onClick={onActionClick ? () => onActionClick(action) : undefined}
                />
              ))}
            </span>
          </div>
        );
      })}
    </div>
  );
}
