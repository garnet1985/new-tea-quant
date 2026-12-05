/** Setup 步骤 name/description：BFF 仍下发中文，FED 按 id 映射 locale。 */

export function setupStepName(step, t) {
  const id = String(step?.id || '').trim();
  const fallback = String(step?.name || id || '');
  if (!id || typeof t !== 'function') return fallback;
  return t(`ui.setup.step.${id}.name`, fallback);
}

export function setupStepDescription(step, t) {
  const id = String(step?.id || '').trim();
  const fallback = String(step?.description || '');
  if (!id || typeof t !== 'function') return fallback;
  return t(`ui.setup.step.${id}.description`, fallback);
}
