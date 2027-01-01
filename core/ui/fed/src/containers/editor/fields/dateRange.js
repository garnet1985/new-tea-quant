import React from 'react';
import DateRangeInput from '../dateRangeInput';
import { getByPath, setByPath } from '../editor.helper';
import { toDateInputValue, toYyyymmdd } from 'service/format/formatDateTime';

function DateRangeField({ field, value, errors, onChange, emitChangeMeta, context = {} }) {
  if (typeof field?.visibleWhen === 'function' && !field.visibleWhen({ values: value })) {
    return null;
  }

  const startPath = field.startName;
  const endPath = field.endName;
  const startValue = toDateInputValue(getByPath(value, startPath) || '');
  const endValue = toDateInputValue(getByPath(value, endPath) || '');
  const startError = errors?.[startPath] || '';
  const endError = errors?.[endPath] || '';

  const apply = (nextStart, nextEnd, changedKey) => {
    if (!onChange) return;
    const storedStart = toYyyymmdd(nextStart);
    const storedEnd = toYyyymmdd(nextEnd);
    let updated = setByPath(value, startPath, storedStart);
    updated = setByPath(updated, endPath, storedEnd);

    const syncTargets = Array.isArray(field.syncTargets) ? field.syncTargets : [];
    syncTargets.forEach((target) => {
      if (!target?.startName || !target?.endName) return;
      updated = setByPath(updated, target.startName, storedStart);
      updated = setByPath(updated, target.endName, storedEnd);
    });

    onChange(updated);
    if (emitChangeMeta) {
      emitChangeMeta(updated, {
        name: field.name,
        value: { start: storedStart, end: storedEnd },
        changedKey,
      });
    }
  };

  return (
    <DateRangeInput
      label={field.label}
      tooltipTitle={field.tooltip}
      context={context}
      layout={field.layout || 'horizontal'}
      startLabel={field.startLabel}
      endLabel={field.endLabel}
      startValue={startValue}
      endValue={endValue}
      onStartChange={(nextStart) => apply(nextStart, endValue, 'start')}
      onEndChange={(nextEnd) => apply(startValue, nextEnd, 'end')}
      startError={startError}
      endError={endError}
    />
  );
}

export default DateRangeField;
