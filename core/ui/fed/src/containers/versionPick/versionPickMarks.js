import { formatDateTime, formatVersionPickTime } from 'service/format/formatDateTime';

export const VERSION_MARK_READONLY = '仅供查阅';
export const VERSION_MARK_EXPIRES_SOON = '即将清理';
export const SETTINGS_RETENTION_HREF = '/settings/data#retention';
export const SETTINGS_FORCE_RENEW_HREF = '/settings/data#force-renew';

export const VERSION_MARK_READONLY_HINT = [
  '当前版本是在以前的运行环境中生成的并且已经无法在当前环境继续使用。',
  '可能的原因包括软件升级、回测引擎或数据合约更新、代码发生变动等等。',
  '这个版本目录和结果将会变成只读，如果恢复到此版本可能结果将会是无法运行或者产生新的衍生版本。',
].join('');

function applyVars(template, vars) {
  let text = String(template || '');
  if (!vars || typeof vars !== 'object') return text;
  Object.keys(vars).forEach((name) => {
    text = text.split(`{${name}}`).join(String(vars[name]));
  });
  return text;
}

function applyT(t, key, fallback, vars) {
  if (typeof t === 'function') return t(key, fallback, vars);
  return applyVars(fallback, vars);
}

export function versionMarkExpiresHint(retentionMax, t) {
  const n = Number(retentionMax);
  const capText = Number.isFinite(n) && n > 0
    ? applyT(
      t,
      'ui.version_pick.mark.expires_cap',
      '系统目前最多保留 {n} 组过时回测环境。',
      { n },
    )
    : applyT(
      t,
      'ui.version_pick.mark.expires_cap_default',
      '系统只保留有限组数的过时回测环境。',
    );
  return applyT(
    t,
    'ui.version_pick.mark.expires_hint',
    [
      '不是按日历过期，也不是按单个 version 号抽。',
      '{cap}',
      '当前环境整组保留。过时环境累计到上限后再出现新环境时，最旧的那一组会先被删掉。',
      'simulate 和战役结束时会自动清理。调整保留组数请到设置 → 数据范围。',
    ].join(''),
    { cap: capText },
  );
}

export function retentionCapFromVersions(versions) {
  const rows = Array.isArray(versions) ? versions : [];
  for (let i = 0; i < rows.length; i += 1) {
    const n = Number(rows[i]?.retentionMax);
    if (Number.isFinite(n) && n > 0) return n;
  }
  return 0;
}

export function formatRetentionCapLabel(retentionMax, t) {
  const n = Number(retentionMax);
  if (Number.isFinite(n) && n > 0) {
    return applyT(
      t,
      'ui.version_pick.retention_cap',
      '当前设置最多保留 「{n}」组过时环境',
      { n },
    );
  }
  return applyT(
    t,
    'ui.version_pick.retention_cap_default',
    '当前设置按组保留过时环境',
  );
}

export function versionPickMarks(version, t) {
  if (!version || typeof version !== 'object') return [];
  const marks = [];
  if (version.envInvalid) {
    marks.push({
      key: 'readonly',
      label: applyT(t, 'ui.version_pick.mark.readonly', VERSION_MARK_READONLY),
      hint: applyT(t, 'ui.version_pick.mark.readonly_hint', VERSION_MARK_READONLY_HINT),
    });
  }
  if (version.expiresSoon) {
    marks.push({
      key: 'expires',
      label: applyT(t, 'ui.version_pick.mark.expires', VERSION_MARK_EXPIRES_SOON),
      hint: versionMarkExpiresHint(version.retentionMax, t),
    });
  }
  return marks;
}

export function lookupVersionById(versions, id) {
  const vid = String(id ?? '').trim();
  const rows = Array.isArray(versions) ? versions : [];
  return rows.find((row) => row.id === vid) || { id: vid };
}

export function versionPickSearchText(version, t) {
  const marks = versionPickMarks(version, t).map((mark) => mark.label).join(' ');
  const when = formatVersionPickTime(version);
  const absolute = formatDateTime(version?.updatedAt || version?.createdAt, { style: 'absolute' });
  return [
    version?.id,
    version?.createdAt,
    version?.updatedAt,
    when,
    absolute,
    marks,
  ].filter(Boolean).join(' ');
}
