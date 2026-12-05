import React, { useEffect, useState } from 'react';
import { TextField as MuiTextField } from '@mui/material';
import Field from 'ui/input/field';
import useControlId from 'ui/input/useControlId';
import { FIELD_LABEL_PLACEMENTS, pickToken } from 'ui/tokens';
import { inputChromeClass } from 'ui/input/controlChrome';
import '../_control.scss';

function parseIncoming(raw, { integer }) {
  if (raw === '' || raw === null || raw === undefined) return null;
  if (typeof raw === 'number') {
    if (!Number.isFinite(raw)) return null;
    return integer ? Math.trunc(raw) : raw;
  }
  const text = String(raw).trim();
  if (!text || text === '-' || text === '.' || text === '-.') return null;
  const n = integer ? Number.parseInt(text, 10) : Number(text);
  if (!Number.isFinite(n)) return null;
  return integer ? Math.trunc(n) : n;
}

function clamp(n, min, max) {
  let out = n;
  if (typeof min === 'number' && Number.isFinite(min) && out < min) out = min;
  if (typeof max === 'number' && Number.isFinite(max) && out > max) out = max;
  return out;
}

function formatValue(value) {
  if (value === null || value === undefined) return '';
  return String(value);
}

/**
 * 数字输入。受控 value 为 number | null；onChange(next) 同样。
 * 空输入 → null。标签布局走 Field（与 TextField 一致）。
 *
 * @example
 * <NumberField label="股数" value={n} onChange={setN} integer min={0} step={100} />
 */
function NumberField({
  label = '',
  labelPlacement = 'above',
  tip = '',
  hint = '',
  error = '',
  required = false,
  value = null,
  onChange,
  placeholder = '',
  disabled = false,
  name = '',
  id = '',
  className = '',
  fullWidth = true,
  maxWidth = true,
  surface = 'solid',
  radius = 'sm',
  min,
  max,
  step,
  integer = false,
  ...rest
}) {
  const controlId = useControlId(id);
  const placement = pickToken(labelPlacement, FIELD_LABEL_PLACEMENTS, 'above');
  const hasFieldChrome = placement !== 'none' || tip || hint || error || label;
  const widthClass = maxWidth ? 'ntq-input--capped' : 'ntq-input--fluid';
  const chromeClass = inputChromeClass({ surface, radius });

  const [focused, setFocused] = useState(false);
  const [draft, setDraft] = useState(() => formatValue(value));

  useEffect(() => {
    if (!focused) setDraft(formatValue(value));
  }, [value, focused]);

  const emit = (next) => {
    if (!onChange) return;
    if (next === null) {
      onChange(null);
      return;
    }
    onChange(clamp(next, min, max));
  };

  const handleChange = (event) => {
    const raw = event.target.value;
    const pattern = integer ? /^-?\d*$/ : /^-?\d*(?:\.\d*)?$/;
    if (raw !== '' && !pattern.test(raw)) return;
    setDraft(raw);
    const parsed = parseIncoming(raw, { integer });
    if (raw === '' || raw === '-' || raw === '.' || raw === '-.') {
      if (raw === '') emit(null);
      return;
    }
    if (parsed === null) return;
    emit(parsed);
  };

  const handleBlur = (event) => {
    setFocused(false);
    const parsed = parseIncoming(draft, { integer });
    const next = parsed === null ? null : clamp(parsed, min, max);
    setDraft(formatValue(next));
    if (next !== value) emit(next);
    if (typeof rest.onBlur === 'function') rest.onBlur(event);
  };

  const { onBlur: _ignoredBlur, ...muiRest } = rest;

  const control = (
    <MuiTextField
      id={controlId}
      name={name || undefined}
      size="small"
      type="text"
      inputMode={integer ? 'numeric' : 'decimal'}
      value={focused ? draft : formatValue(value)}
      onChange={handleChange}
      onFocus={(event) => {
        setFocused(true);
        setDraft(formatValue(value));
        if (typeof rest.onFocus === 'function') rest.onFocus(event);
      }}
      onBlur={handleBlur}
      placeholder={placeholder}
      disabled={disabled}
      fullWidth={fullWidth}
      error={Boolean(error)}
      className={[
        'ntq-text-field',
        'ntq-number-field',
        widthClass,
        chromeClass,
        !hasFieldChrome ? className : '',
      ].filter(Boolean).join(' ')}
      inputProps={{
        'aria-label': placement === 'none' ? (label || rest['aria-label'] || placeholder || '数字') : undefined,
        min,
        max,
        step,
        inputMode: integer ? 'numeric' : 'decimal',
      }}
      {...muiRest}
    />
  );

  if (!hasFieldChrome) {
    return control;
  }

  return (
    <Field
      label={label}
      labelPlacement={placement}
      tip={tip}
      hint={hint}
      error={error}
      htmlFor={controlId}
      required={required}
      bindControlId={false}
      className={[widthClass, className].filter(Boolean).join(' ')}
    >
      {control}
    </Field>
  );
}

NumberField.parseIncoming = parseIncoming;

export default NumberField;
