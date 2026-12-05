import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link as RouterLink } from 'react-router-dom';
import {
  Button,
  DataGrid,
  Dialog,
  Heading,
  Loading,
  Message,
  SearchField,
  Section,
  ShowMoreList,
  Switch as UiSwitch,
  Tabs,
  Tag,
} from 'ui';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import { isHttpStatusError } from 'service/request/errors';
import {
  fetchModuleDisablePreview,
  fetchModulesCatalog,
  setModuleEnabled,
} from '../../../api/modulesApi';
import { notifyMembershipChanged } from '../../../api/settingsApi';

const NTQ_EXTERNAL_MODULE = 'modules.ntq_external';

function notifyIfNtqToggled(names) {
  const list = Array.isArray(names) ? names : [names];
  if (list.some((n) => String(n) === NTQ_EXTERNAL_MODULE)) {
    notifyMembershipChanged();
  }
}

const LOCALE_PREFIX = 'ui.settings.';

/** 已知 group 的展示顺序。未知 group 排在后。 */
const GROUP_ORDER = { system: 0, core: 1, official: 2 };

const TAB_EXTENSIONS = 'extensions';
const TAB_CORE = 'core';

/** 展示用短名：去掉 modules. / infra.，首字母大写。 */
function moduleDisplayName(fullName) {
  let s = String(fullName || '').trim();
  s = s.replace(/^(modules|infra)\./i, '');
  if (!s) return '';
  return s.charAt(0).toUpperCase() + s.slice(1);
}

/**
 * 模块名列：`{DisplayName}`，有 slogan 时为 `{DisplayName} - {slogan}`。
 * display_title 历史格式多为「解释 - 漂亮名」，只取破折号前的短句作 slogan。
 */
function moduleSlogan(mod) {
  const raw = String(mod?.display_title || '').trim();
  if (!raw) {
    const desc = String(mod?.description || '').trim();
    if (!desc) return '';
    const first = desc.split(/[。.\n]/)[0].trim();
    return first.length <= 48 ? first : `${first.slice(0, 48)}…`;
  }
  const parts = raw.split(/\s+-\s+/);
  if (parts.length >= 2) return parts[0].trim();
  return raw;
}

function moduleLabel(mod) {
  const shortName = moduleDisplayName(mod?.name);
  const slogan = moduleSlogan(mod);
  return slogan ? `${shortName} - ${slogan}` : shortName;
}

function dependencyNames(mod) {
  const raw = Array.isArray(mod?.dependencies) ? mod.dependencies : [];
  return raw
    .map((d) => (typeof d === 'string' ? d : d?.name))
    .map((n) => String(n || '').trim())
    .filter(Boolean);
}

function dependencyLabel(mod) {
  return dependencyNames(mod)
    .map((n) => moduleDisplayName(n))
    .join(', ');
}

/** 依赖列默认露出条数；超出用 ShowMoreList。 */
const DEPS_PREVIEW_COUNT = 2;

function DependencyListCell({ mod, t }) {
  const names = useMemo(
    () => dependencyNames(mod).map((n) => moduleDisplayName(n)),
    [mod],
  );
  return (
    <ShowMoreList
      className="ntq-muted settings-modules__deps-cell"
      items={names}
      previewCount={DEPS_PREVIEW_COUNT}
      empty={<span className="ntq-muted">—</span>}
      moreLabel={(count) => t(
        'ui.settings.modules.deps_show_more',
        '显示其余 {count} 个',
        { count },
      )}
      lessLabel={t('ui.settings.modules.deps_show_less', '收起')}
    />
  );
}

function moduleMatchesQuery(mod, query) {
  const q = String(query || '').trim().toLowerCase();
  if (!q) return true;
  const haystack = [
    mod?.name,
    moduleDisplayName(mod?.name),
    moduleSlogan(mod),
    moduleLabel(mod),
    mod?.description,
    dependencyLabel(mod),
    ...dependencyNames(mod),
    mod?.group,
    mod?.package,
  ]
    .map((v) => String(v || '').toLowerCase())
    .join('\n');
  return haystack.includes(q);
}

/** typed.* 是策略/标签/后处理开关投影，不是包级 custom 模块。 */
function isPackageModule(mod) {
  if (!mod || typeof mod !== 'object') return false;
  if (mod.typed_kind) return false;
  const name = String(mod.name || '');
  if (name.startsWith('typed.')) return false;
  return true;
}

function sortPackageModules(list, orderMap) {
  return [...list].sort((a, b) => {
    const pa = orderMap[a.package] ?? 9;
    const pb = orderMap[b.package] ?? 9;
    if (pa !== pb) return pa - pb;
    const ga = String(a.group || '');
    const gb = String(b.group || '');
    const goa = GROUP_ORDER[ga] ?? 50;
    const gob = GROUP_ORDER[gb] ?? 50;
    if (goa !== gob) return goa - gob;
    if (ga !== gb) return ga.localeCompare(gb);
    return String(a.name || '').localeCompare(String(b.name || ''));
  });
}

/** 按 group 分桶，顺序跟随已排序列表中首次出现。 */
function groupBySection(list) {
  const map = new Map();
  for (const mod of list) {
    const key = String(mod.group || mod.package || 'other').trim() || 'other';
    if (!map.has(key)) map.set(key, []);
    map.get(key).push(mod);
  }
  return [...map.entries()];
}

function groupLabel(groupKey, t) {
  const key = String(groupKey || 'other');
  const known = {
    system: t('ui.settings.modules.group_system', '系统'),
    core: t('ui.settings.modules.group_core', '核心'),
    official: t('ui.settings.modules.group_official', '官网'),
  };
  if (known[key]) return known[key];
  return t('ui.settings.modules.group_other', '{group}', { group: key });
}

function ModuleGroupTable({
  modules,
  busyName,
  cascadeSubmitting,
  onToggle,
  t,
}) {
  const columns = useMemo(() => [
    {
      field: 'name',
      headerName: t('ui.settings.modules.col_name', '模块名'),
      flex: 1.2,
      minWidth: 220,
      valueGetter: (params) => moduleLabel(params.row),
      renderCell: (params) => {
        const label = moduleLabel(params.row);
        const settingsHref = String(params.row.settings_href || '').trim();
        const health = String(params.row.health || 'ok');
        const healthDetail = String(params.row.health_detail || '').trim();
        return (
          <div className="settings-modules__name-cell">
            <span className="settings-modules__name-text">{label}</span>
            {health !== 'ok' ? (
              <Tag status="error" variant="solid" title={healthDetail || health}>
                {t('ui.settings.modules.health_error', '模块异常')}
              </Tag>
            ) : null}
            {settingsHref && health === 'ok' ? (
              <Button
                variant="ghost"
                icon="settings"
                iconSize="sm"
                className="settings-modules__config-btn"
                component={RouterLink}
                to={settingsHref}
                tooltip={t('ui.settings.modules.config_tooltip', '打开模块设置')}
                aria-label={t(
                  'ui.settings.modules.config_aria',
                  '{name} 配置',
                  { name: params.row.name },
                )}
                onClick={(e) => e.stopPropagation()}
              />
            ) : null}
          </div>
        );
      },
    },
    {
      field: 'description',
      headerName: t('ui.settings.modules.col_description', '描述'),
      flex: 1.4,
      minWidth: 180,
      sortable: false,
      renderCell: (params) => {
        const health = String(params.row.health || 'ok');
        const healthDetail = String(params.row.health_detail || '').trim();
        const desc = String(params.row.description || '').trim();
        const text = health !== 'ok' && healthDetail ? healthDetail : (desc || '—');
        return (
          <span className="ntq-muted settings-modules__desc-cell" title={text}>
            {text}
          </span>
        );
      },
    },
    {
      field: 'dependencies',
      headerName: t('ui.settings.modules.col_dependencies', '依赖模块'),
      flex: 1.1,
      minWidth: 160,
      sortable: false,
      valueGetter: (params) => dependencyLabel(params.row),
      renderCell: (params) => (
        <DependencyListCell mod={params.row} t={t} />
      ),
    },
    {
      field: 'enabled',
      headerName: t('ui.settings.modules.col_status', '状态'),
      width: 140,
      sortable: false,
      filterable: false,
      renderCell: (params) => {
        const mod = params.row;
        if (String(mod.health || 'ok') !== 'ok') {
          return (
            <Tag status="error" variant="solid">
              {t('ui.settings.modules.status_unhealthy', '不可用')}
            </Tag>
          );
        }
        if (mod.can_disable) {
          const busy = busyName === mod.name || cascadeSubmitting;
          return (
            <div
              className="settings-modules__status-cell"
              onClick={(e) => e.stopPropagation()}
              onKeyDown={(e) => e.stopPropagation()}
            >
              <UiSwitch
                label={
                  mod.enabled
                    ? t('ui.settings.modules.enabled_on', '已启用')
                    : t('ui.settings.modules.enabled_off', '已关闭')
                }
                checked={Boolean(mod.enabled)}
                disabled={busy}
                onChange={(e) => onToggle(mod, Boolean(e.target.checked))}
                inputProps={{
                  'aria-label': t(
                    'ui.settings.modules.toggle_aria',
                    '启用或关闭 {name}',
                    { name: mod.name },
                  ),
                }}
              />
            </div>
          );
        }
        return (
          <Tag>
            {t('ui.settings.modules.status_always_on', '始终启用')}
          </Tag>
        );
      },
    },
  ], [busyName, cascadeSubmitting, onToggle, t]);

  return (
    <DataGrid
      className="settings-modules__grid"
      autoHeight
      density="sm"
      disableVirtualization
      hideFooter
      columnHeaderHeight={48}
      rows={modules}
      columns={columns}
      getRowId={(row) => `${row.name}::${row.root || ''}::${row.health || 'ok'}`}
      getRowHeight={() => 'auto'}
      cellLayout="wrap"
    />
  );
}

function GroupedModuleSections({
  modules,
  emptyMessage,
  searchEmptyMessage,
  hint,
  searchQuery,
  busyName,
  cascadeSubmitting,
  onToggle,
  t,
}) {
  const filtered = useMemo(
    () => modules.filter((m) => moduleMatchesQuery(m, searchQuery)),
    [modules, searchQuery],
  );
  const sections = useMemo(() => groupBySection(filtered), [filtered]);
  const hasQuery = Boolean(String(searchQuery || '').trim());

  if (modules.length === 0) {
    return <p className="ntq-muted">{emptyMessage}</p>;
  }
  if (filtered.length === 0) {
    return (
      <p className="ntq-muted">
        {searchEmptyMessage
          || t('ui.settings.modules.search_empty', '没有匹配的模块。')}
      </p>
    );
  }

  return (
    <Section className="settings-modules__groups" gap="lg">
      {hint && !hasQuery ? <p className="ntq-muted">{hint}</p> : null}
      {sections.map(([groupKey, items]) => (
        <Section
          key={groupKey}
          className="settings-modules__group"
          gap="sm"
        >
          <Heading level="h4" gap="none">
            {groupLabel(groupKey, t)}
          </Heading>
          <ModuleGroupTable
            modules={items}
            busyName={busyName}
            cascadeSubmitting={cascadeSubmitting}
            onToggle={onToggle}
            t={t}
          />
        </Section>
      ))}
    </Section>
  );
}

export function SettingsModulesPanel() {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const [modules, setModules] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [actionError, setActionError] = useState('');
  const [busyName, setBusyName] = useState('');
  const [cascadeOpen, setCascadeOpen] = useState(false);
  const [cascadeTarget, setCascadeTarget] = useState(null);
  const [cascadeList, setCascadeList] = useState([]);
  const [cascadeSubmitting, setCascadeSubmitting] = useState(false);
  const [tab, setTab] = useState(TAB_EXTENSIONS);
  const [searchQuery, setSearchQuery] = useState('');

  const load = useCallback(() => {
    setLoadError('');
    setLoading(true);
    return fetchModulesCatalog()
      .then((list) => {
        setModules(Array.isArray(list) ? list : []);
      })
      .catch((err) => {
        setLoadError(err?.message || t('ui.settings.modules.load_failed', '无法加载模块清单'));
        setModules([]);
      })
      .finally(() => setLoading(false));
  }, [t]);

  useEffect(() => {
    load();
  }, [load]);

  const packageModules = useMemo(
    () => modules.filter(isPackageModule),
    [modules],
  );

  const extensionModules = useMemo(
    () => sortPackageModules(
      packageModules.filter((m) => m.package === 'custom'),
      { custom: 0 },
    ),
    [packageModules],
  );

  const coreModules = useMemo(
    () => sortPackageModules(
      packageModules.filter((m) => m.package === 'core'),
      { core: 0, system: 1 },
    ),
    [packageModules],
  );

  const applyLocalEnabled = useCallback((names, enabled) => {
    const set = new Set(names);
    setModules((prev) => prev.map((m) => (
      set.has(m.name) ? { ...m, enabled: Boolean(enabled) } : m
    )));
  }, []);

  const closeCascade = useCallback(() => {
    if (cascadeSubmitting) return;
    setCascadeOpen(false);
    setCascadeTarget(null);
    setCascadeList([]);
  }, [cascadeSubmitting]);

  const runEnable = useCallback(async (mod, enabled) => {
    const name = String(mod.name || '');
    setActionError('');
    setBusyName(name);
    try {
      if (!enabled) {
        const preview = await fetchModuleDisablePreview(name);
        if (preview.requires_confirm && preview.cascade.length) {
          setCascadeTarget(mod);
          setCascadeList(preview.cascade);
          setCascadeOpen(true);
          return;
        }
      }
      await setModuleEnabled(name, enabled, { cascade: false });
      applyLocalEnabled([name], Boolean(enabled));
      notifyIfNtqToggled(name);
    } catch (err) {
      if (isHttpStatusError(err) && err.code === 'cascade_required') {
        const cascade = Array.isArray(err.payload?.cascade) ? err.payload.cascade : [];
        setCascadeTarget(mod);
        setCascadeList(cascade.map(String));
        setCascadeOpen(true);
        return;
      }
      setActionError(
        err?.message || t('ui.settings.modules.toggle_failed', '无法更新模块状态'),
      );
    } finally {
      setBusyName('');
    }
  }, [applyLocalEnabled, t]);

  const confirmCascade = useCallback(async () => {
    if (!cascadeTarget) return;
    const name = String(cascadeTarget.name || '');
    setCascadeSubmitting(true);
    setActionError('');
    try {
      const result = await setModuleEnabled(name, false, { cascade: true });
      const closed = Array.isArray(result.disabled) && result.disabled.length
        ? result.disabled
        : [name, ...cascadeList];
      applyLocalEnabled(closed, false);
      notifyIfNtqToggled(closed);
      setCascadeOpen(false);
      setCascadeTarget(null);
      setCascadeList([]);
    } catch (err) {
      setActionError(
        err?.message || t('ui.settings.modules.toggle_failed', '无法更新模块状态'),
      );
    } finally {
      setCascadeSubmitting(false);
      setBusyName('');
    }
  }, [applyLocalEnabled, cascadeList, cascadeTarget, t]);

  const tabItems = useMemo(() => [
    {
      id: TAB_EXTENSIONS,
      label: t('ui.settings.modules.tab_extensions', '扩展模块'),
      content: (
        <Section className="settings-modules__tab-body" gap="md">
          <GroupedModuleSections
            modules={extensionModules}
            emptyMessage={t(
              'ui.settings.modules.custom_empty',
              '当前没有可关的扩展包（package: custom）。策略 / 标签 / 后处理请在各自列表页开关。',
            )}
            searchQuery={searchQuery}
            busyName={busyName}
            cascadeSubmitting={cascadeSubmitting}
            onToggle={runEnable}
            t={t}
          />
        </Section>
      ),
    },
    {
      id: TAB_CORE,
      label: t('ui.settings.modules.tab_core', '核心模块'),
      content: (
        <Section className="settings-modules__tab-body" gap="md">
          <GroupedModuleSections
            modules={coreModules}
            emptyMessage={t('ui.settings.modules.load_failed', '无法加载模块清单')}
            hint={t(
              'ui.settings.modules.builtin_hint',
              '核心与系统模块始终启用，不可在此关闭。',
            )}
            searchQuery={searchQuery}
            busyName={busyName}
            cascadeSubmitting={cascadeSubmitting}
            onToggle={runEnable}
            t={t}
          />
        </Section>
      ),
    },
  ], [
    busyName,
    cascadeSubmitting,
    coreModules,
    extensionModules,
    runEnable,
    searchQuery,
    t,
  ]);

  if (loading) {
    return (
      <Loading
        variant="inline"
        message={t('ui.settings.modules.loading', '加载模块清单…')}
      />
    );
  }

  return (
    <Section className="settings-modules" gap="lg">
      <Section className="settings-modules__intro" gap="md">
        <Heading level="h3" gap="none">
          {t('ui.settings.modules.section_title', '模块')}
        </Heading>
        <p className="ntq-muted">
          {t(
            'ui.settings.modules.intro',
            '管理包级模块。仅扩展包（package: custom，如官网服务）可开关；策略 / 标签 / 后处理请在对应列表页启用。',
          )}
        </p>
        {loadError ? <Message status="error">{loadError}</Message> : null}
        {actionError ? <Message status="error">{actionError}</Message> : null}
        {loadError ? (
          <div className="settings-modules__actions">
            <Button variant="glass" onClick={load}>
              {t('ui.settings.modules.reload', '重新加载')}
            </Button>
          </div>
        ) : null}
        {!loadError ? (
          <SearchField
            className="settings-modules__search"
            fluid
            surface="glass"
            placeholder={t(
              'ui.settings.modules.search_ph',
              '按名称或描述搜索',
            )}
            label={t('ui.settings.modules.search_label', '搜索模块')}
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
        ) : null}
      </Section>

      <Tabs
        variant="top"
        className="settings-modules__tabs"
        value={tab}
        onChange={setTab}
        items={tabItems}
      />

      <Dialog
        open={cascadeOpen}
        onClose={closeCascade}
        title={t('ui.settings.modules.cascade_title', '关闭将影响下游模块')}
        actions={(
          <>
            <Button variant="ghost" onClick={closeCascade} disabled={cascadeSubmitting}>
              {t('ui.settings.common.cancel', '取消')}
            </Button>
            <Button
              variant="danger"
              onClick={confirmCascade}
              disabled={cascadeSubmitting}
            >
              {cascadeSubmitting
                ? t('ui.settings.modules.cascade_working', '关闭中…')
                : t('ui.settings.modules.cascade_confirm', '确认并连带关闭')}
            </Button>
          </>
        )}
      >
        <p className="ntq-muted">
          {t(
            'ui.settings.modules.cascade_body',
            '关闭 {name} 将同时关闭以下依赖它的模块：',
            { name: cascadeTarget?.name || '' },
          )}
        </p>
        <ul className="settings-modules__cascade-list">
          {cascadeList.map((n) => (
            <li key={n}>{n}</li>
          ))}
        </ul>
      </Dialog>
    </Section>
  );
}
