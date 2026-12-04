import React from 'react';
import { NumberField } from 'ui';
import { getByPath, runFieldEvents, setByPath } from '../editor.helper';
import EditorFieldLabel from './editorFieldLabel';
import './style.scss';

function NumberEditorField({ field, value, errors, onChange, emitChangeMeta, context = {} }) {
  if (typeof field?.visibleWhen === 'function' && !field.visibleWhen({ values: value })) {
    return null;
  }
  const current = getByPath(value, field.name);
  const fieldError = errors?.[field.name] || '';
  const isReadonly = typeof field?.readonlyWhen === 'function'
    ? Boolean(field.readonlyWhen({ values: value }))
    : Boolean(field?.readonly);

  const numericValue = current === '' || current === undefined ? null : current;

  const applyChange = (next) => {
    if (!onChange) return;
    let updated = setByPath(value, field.name, next === null ? '' : next);
    updated = runFieldEvents(updated, field, next);
    onChange(updated);
    if (emitChangeMeta) {
      emitChangeMeta(updated, { name: field.name, value: next });
    }
  };

  const helperBelow = fieldError
    || (field.description && !field.tooltip ? field.description : '')
    || '';

  return (
    <div key={field.name} className="ntq-editor-input-field">
      <EditorFieldLabel field={field} context={context} />
      <NumberField
        labelPlacement="none"
        maxWidth={false}
        value={typeof numericValue === 'number' ? numericValue : null}
        error={fieldError || undefined}
        disabled={isReadonly}
        onChange={applyChange}
        placeholder={field.placeholder || ''}
        aria-label={field.label || field.name || '数字'}
        min={field.min}
        max={field.max}
        step={field.step}
        integer={Boolean(field.integer)}
      />
      {helperBelow ? (
        <p
          className={[
            'ntq-editor-input-field__hint',
            fieldError ? 'is-error' : '',
          ].filter(Boolean).join(' ')}
        >
          {helperBelow}
        </p>
      ) : null}
    </div>
  );
}

export default NumberEditorField;
