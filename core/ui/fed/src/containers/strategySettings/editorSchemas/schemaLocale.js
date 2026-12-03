/** Schema 文案：有 t 走 locale，无 t 用中文 fallback（UT / 未注入）。 */

export function applySchemaT(t, key, fallback, vars) {
  if (typeof t === 'function') return t(key, fallback, vars);
  let text = String(fallback || '');
  if (vars && typeof vars === 'object') {
    Object.keys(vars).forEach((name) => {
      text = text.split(`{${name}}`).join(String(vars[name]));
    });
  }
  return text;
}
