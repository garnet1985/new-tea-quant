import { getStrategyDesignPath } from 'api/strategyApi';
import { strategyStepLabel } from 'containers/strategyDesign/constants/strategyDesignSteps';

const STRATEGY_KINDS = new Set([
  'strategy_run',
  'strategy_scan',
  'strategy_attribute',
  'strategy_rolling',
]);

const KIND_TITLE = {
  strategy_run: '制定策略',
  strategy_scan: '策略扫描',
  strategy_attribute: '策略归因',
  strategy_rolling: '滚动对照',
  tag_run: '标签任务',
  data_renew: '数据更新',
  import_data: '导入数据',
};

function tr(t, key, fallback, vars) {
  if (typeof t === 'function') return t(key, fallback, vars);
  if (!vars) return fallback;
  return String(fallback).replace(/\{(\w+)\}/g, (_, name) => (
    Object.prototype.hasOwnProperty.call(vars, name) ? String(vars[name]) : `{${name}}`
  ));
}

function kindTitle(kind, t) {
  const fallback = KIND_TITLE[kind] || kind;
  if (!kind) return fallback;
  return tr(t, `ui.shell.pipeline.kind.${kind}`, fallback);
}

/** 从 strategy_run label（``strategy_run:{name}:{step}``）解析工作台 step。 */
export function strategyStepFromJobLabel(label) {
  const raw = String(label || '').trim();
  const m = /^strategy_run:(.+):([a-z_]+)$/.exec(raw);
  if (!m) return '';
  const step = String(m[2] || '').trim();
  return (step === 'enum' || step === 'price' || step === 'portfolio') ? step : '';
}

/**
 * 完成后快捷跳转路径；无法映射时返回空串。
 * @param {{ kind?: string|null, resource_key?: string|null, label?: string|null }} job
 */
export function jobDeepLink(job) {
  if (!job || typeof job !== 'object') return '';
  const kind = String(job.kind || '').trim();
  const resource = String(job.resource_key || '').trim();
  if (STRATEGY_KINDS.has(kind) && resource) {
    const step = kind === 'strategy_run' ? strategyStepFromJobLabel(job.label) : '';
    return getStrategyDesignPath(resource, step);
  }
  if (kind === 'tag_run') return '/advanced/tags';
  if (kind === 'data_renew') return '/advanced/data-sources';
  if (kind === 'import_data') return '/settings/system';
  return '';
}

/**
 * 人类可读任务名（坞 / toast）。
 * 优先 ``display_title``；否则从 kind / resource / label 拼。
 * @param {object} job
 * @param {(key: string, fallback?: string, vars?: object) => string} [t] locale ``t``
 */
export function jobDisplayName(job, t) {
  if (!job || typeof job !== 'object') {
    return tr(t, 'ui.shell.pipeline.long_job', '长任务');
  }
  const explicit = String(job.display_title || '').trim();
  if (explicit) return explicit;

  const kind = String(job.kind || '').trim();
  const resource = String(job.resource_key || '').trim();
  const label = String(job.label || '').trim();
  const step = strategyStepFromJobLabel(label);
  const stepTitle = step ? strategyStepLabel(step, t) : '';

  if (kind === 'strategy_run' && resource) {
    return stepTitle ? `${resource} · ${stepTitle}` : resource;
  }
  if (kind === 'strategy_attribute' && resource) {
    const attrStep = (() => {
      const m = /^strategy_attribute:(.+):([a-z_]+)$/.exec(label);
      return m ? String(m[2] || '').trim() : '';
    })();
    const attrTitle = attrStep ? strategyStepLabel(attrStep, t) : '';
    if (attrTitle) {
      return tr(
        t,
        'ui.shell.pipeline.attr_with_step',
        '{resource} · {step}归因',
        { resource, step: attrTitle },
      );
    }
    return tr(
      t,
      'ui.shell.pipeline.attr_plain',
      '{resource} · 策略归因',
      { resource },
    );
  }
  if (STRATEGY_KINDS.has(kind) && resource) {
    return `${resource} · ${kindTitle(kind, t)}`;
  }
  if (kind === 'tag_run') {
    return resource
      ? tr(t, 'ui.shell.pipeline.tag_with_resource', '标签 · {resource}', { resource })
      : kindTitle('tag_run', t);
  }
  if (kind === 'data_renew') {
    if (!resource || resource === '*') return kindTitle('data_renew', t);
    return tr(
      t,
      'ui.shell.pipeline.data_renew_with',
      '数据更新 · {resource}',
      { resource },
    );
  }
  if (kind === 'import_data') {
    return label || kindTitle('import_data', t);
  }
  if (resource && KIND_TITLE[kind]) return `${resource} · ${kindTitle(kind, t)}`;
  if (resource && kind) return `${resource} · ${kind}`;
  return resource
    || kindTitle(kind, t)
    || label
    || tr(t, 'ui.shell.pipeline.long_job', '长任务');
}
