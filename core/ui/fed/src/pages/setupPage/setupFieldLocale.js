/** Setup 表单字段 label/options：BFF meta 仍下发中文，FED 按 field.key 映射 locale。 */

export function setupFieldLabel(field, t) {
  const key = String(field?.key || '').trim();
  const fallback = String(field?.label || key || '');
  if (!key || typeof t !== 'function') return fallback;
  return t(`ui.setup.field.${key}`, fallback);
}

export function setupFieldEditableLabel(field, t) {
  const key = String(field?.key || '').trim();
  const fallback = String(field?.editableLabel || '');
  if (!key || !fallback || typeof t !== 'function') {
    return fallback || (typeof t === 'function'
      ? t('ui.setup.interact.allow_edit_path', '允许修改该路径')
      : '允许修改该路径');
  }
  return t(`ui.setup.field.${key}.editable`, fallback);
}

export function setupFieldPlaceholder(field, t) {
  const key = String(field?.key || '').trim();
  const fallback = String(field?.placeholder || '');
  if (!key || !fallback || typeof t !== 'function') return fallback;
  return t(`ui.setup.field.${key}.placeholder`, fallback);
}

export function setupFieldOptions(field, t) {
  const key = String(field?.key || '').trim();
  const options = Array.isArray(field?.options) ? field.options : [];
  if (!key || typeof t !== 'function') return options;
  return options.map((opt) => {
    const value = String(opt?.value ?? '');
    const fallback = String(opt?.label || value);
    if (!value) return { ...opt, label: fallback };
    return {
      ...opt,
      label: t(`ui.setup.field.${key}.option.${value}`, fallback),
    };
  });
}
