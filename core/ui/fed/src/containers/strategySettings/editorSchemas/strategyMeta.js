import { coerceMetaDescription } from 'service/format/formatStrategyDescription';
import { applySchemaT } from './schemaLocale';

export function normalizeMeta(rawMeta, rootSettings = {}) {
  const meta = rawMeta && typeof rawMeta === 'object' ? rawMeta : {};
  const root = rootSettings && typeof rootSettings === 'object' ? rootSettings : {};
  return {
    key: String(meta.key || '').trim(),
    display_name: meta.display_name || '',
    description: coerceMetaDescription(meta.description),
    category: String(meta.category || '').trim(),
    keywords: Array.isArray(meta.keywords) ? meta.keywords : [],
    details: meta.details && typeof meta.details === 'object' ? meta.details : { entry: [] },
    is_enabled: Boolean(root.is_enabled),
  };
}

/** 从 V2-01 settings 中取出策略说明（``meta.description``）。 */
export function extractStrategyDescription(settings) {
  if (!settings || typeof settings !== 'object') return '';
  const meta = settings.meta && typeof settings.meta === 'object' ? settings.meta : {};
  return coerceMetaDescription(meta.description);
}

/** 从 settings 中取出 ``meta.details.entry``（入场条件文案列表）。 */
export function extractStrategyEntryConditions(settings) {
  if (!settings || typeof settings !== 'object') return [];
  const meta = settings.meta && typeof settings.meta === 'object' ? settings.meta : {};
  const details = meta.details && typeof meta.details === 'object' ? meta.details : {};
  const entry = Array.isArray(details.entry) ? details.entry : [];
  return entry
    .map((item) => String(item || '').trim())
    .filter(Boolean);
}

export function extractStrategyDisplayName(settings) {
  if (!settings || typeof settings !== 'object') return '';
  const meta = settings.meta && typeof settings.meta === 'object' ? settings.meta : {};
  return String(meta.display_name || '').trim();
}

/** 从 settings 取出 ``meta.key``（短 ID，如 ``low_price_v1``）。 */
export function extractStrategyKey(settings) {
  if (!settings || typeof settings !== 'object') return '';
  const meta = settings.meta && typeof settings.meta === 'object' ? settings.meta : {};
  return String(meta.key || '').trim();
}

/**
 * 面包屑 / 短标题：优先 display_name → key → 路径末段。
 * @param {{ displayName?: string, key?: string, name?: string }} parts
 */
export function resolveStrategyShortLabel({ displayName, key, name } = {}) {
  const dn = String(displayName || '').trim();
  if (dn) return dn;
  const k = String(key || '').trim();
  if (k) return k;
  const path = String(name || '').trim();
  if (!path) return '';
  const parts = path.split('/').filter(Boolean);
  return parts[parts.length - 1] || path;
}

/** 策略启用开关（市场规则改到系统「设置 → 数据范围」默认 market_id）。 */
export function buildStrategyMetaSchema(t) {
  return {
    name: 'strategyMeta',
    label: applySchemaT(t, 'ui.strategy.schema.meta.section', '基本设定'),
    type: 'section',
    defaultExpanded: true,
    children: [
      {
        name: 'is_enabled',
        label: applySchemaT(t, 'ui.strategy.schema.meta.enabled', '策略启用开关'),
        tooltip: applySchemaT(
          t,
          'ui.strategy.schema.meta.enabled_tip',
          '是否启用该策略：启用的策略可以在扫描中使用',
        ),
        type: 'switch',
      },
    ],
  };
}

const strategyMetaSchema = buildStrategyMetaSchema();

export default strategyMetaSchema;
