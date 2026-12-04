import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Button,
  Dialog,
  Heading,
  Loading,
  Message,
  Section,
  Switch as UiSwitch,
  Tag,
} from 'ui';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import { isHttpStatusError } from 'service/request/errors';
import {
  fetchModuleDisablePreview,
  fetchModulesCatalog,
  setModuleEnabled,
} from '../../../api/modulesApi';

const LOCALE_PREFIX = 'ui.settings.';

const PACKAGE_ORDER = { custom: 0, system: 1, core: 2 };

function moduleTitle(mod) {
  const title = String(mod?.display_title || '').trim();
  return title || String(mod?.name || '');
}

function sortModules(list) {
  return [...list].sort((a, b) => {
    const pa = PACKAGE_ORDER[a.package] ?? 9;
    const pb = PACKAGE_ORDER[b.package] ?? 9;
    if (pa !== pb) return pa - pb;
    const ga = String(a.group || '');
    const gb = String(b.group || '');
    if (ga !== gb) return ga.localeCompare(gb);
    return String(a.name || '').localeCompare(String(b.name || ''));
  });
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

  const load = useCallback(() => {
    setLoadError('');
    setLoading(true);
    return fetchModulesCatalog()
      .then((list) => {
        setModules(sortModules(list));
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

  const customModules = useMemo(
    () => modules.filter((m) => m.can_disable),
    [modules],
  );
  const builtinModules = useMemo(
    () => modules.filter((m) => !m.can_disable),
    [modules],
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
      if (enabled) {
        applyLocalEnabled([name], true);
      } else {
        applyLocalEnabled([name], false);
      }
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

  if (loading) {
    return (
      <Loading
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
            '查看已发现的模块。仅 custom 可开关；关闭有下游依赖的模块时需确认连带关闭。',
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
      </Section>

      <Section className="settings-modules__custom" gap="md">
        <Heading level="h3" gap="none">
          {t('ui.settings.modules.section_custom', '可开关（custom）')}
        </Heading>
        {customModules.length === 0 ? (
          <p className="ntq-muted">
            {t(
              'ui.settings.modules.custom_empty',
              '当前没有 userspace/modules 下的可关模块。',
            )}
          </p>
        ) : (
          <ul className="settings-modules__list">
            {customModules.map((mod) => {
              const busy = busyName === mod.name;
              return (
                <li key={mod.name} className="settings-modules__row">
                  <div className="settings-modules__meta">
                    <strong>{moduleTitle(mod)}</strong>
                    <span className="ntq-muted settings-modules__name">{mod.name}</span>
                    {mod.description ? (
                      <span className="ntq-muted settings-modules__desc">{mod.description}</span>
                    ) : null}
                    {mod.health && mod.health !== 'ok' ? (
                      <Tag status="warning">{mod.health}</Tag>
                    ) : null}
                  </div>
                  <UiSwitch
                    label={
                      mod.enabled
                        ? t('ui.settings.modules.enabled_on', '已启用')
                        : t('ui.settings.modules.enabled_off', '已关闭')
                    }
                    checked={Boolean(mod.enabled)}
                    disabled={busy || cascadeSubmitting}
                    onChange={(e) => runEnable(mod, Boolean(e.target.checked))}
                    inputProps={{
                      'aria-label': t(
                        'ui.settings.modules.toggle_aria',
                        '启用或关闭 {name}',
                        { name: mod.name },
                      ),
                    }}
                  />
                </li>
              );
            })}
          </ul>
        )}
      </Section>

      <Section className="settings-modules__builtin" gap="md">
        <Heading level="h3" gap="none">
          {t('ui.settings.modules.section_builtin', '内置（core / system）')}
        </Heading>
        <p className="ntq-muted">
          {t(
            'ui.settings.modules.builtin_hint',
            '内置模块始终启用，不可在此关闭。',
          )}
        </p>
        <ul className="settings-modules__list settings-modules__list--compact">
          {builtinModules.map((mod) => (
            <li key={mod.name} className="settings-modules__row settings-modules__row--readonly">
              <div className="settings-modules__meta">
                <strong>{moduleTitle(mod)}</strong>
                <span className="ntq-muted settings-modules__name">
                  {mod.name}
                  {mod.version ? ` · ${mod.version}` : ''}
                </span>
              </div>
              <Tag>{mod.package || 'system'}</Tag>
            </li>
          ))}
        </ul>
      </Section>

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
