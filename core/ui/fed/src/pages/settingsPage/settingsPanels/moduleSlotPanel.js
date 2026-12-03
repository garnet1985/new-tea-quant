import React, { useCallback, useEffect, useMemo, useState } from 'react';
import Message from 'ui/message/message';
import Loading from 'ui/progress/loading';
import Section from 'ui/layout/section';
import Button from 'ui/button/button';
import {
  confBoundModulesFromItems,
  fetchModuleConf,
  fetchSettingsContentSlot,
  saveModuleConf,
} from '../../../api/modulesApi';
import { SlotItems, useSlotFieldDraft } from 'moduleProtocol';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';

const SLOT_LOCALE_PREFIX = 'ui.settings.slot.';

function seedValuesFromItems(items) {
  const byModule = {};
  const walkUi = (module, node) => {
    if (!node || typeof node !== 'object') return;
    if (Array.isArray(node.children)) {
      node.children.forEach((child) => walkUi(module, child));
    }
    if (node.key != null && Object.prototype.hasOwnProperty.call(node, 'value')) {
      if (!byModule[module]) byModule[module] = {};
      byModule[module][node.key] = node.value;
    }
  };
  (Array.isArray(items) ? items : []).forEach((item) => {
    if (item?.module && item.ui) walkUi(String(item.module), item.ui);
  });
  return byModule;
}

/**
 * 右侧协议内容槽：settings_content?section=
 */
export function SettingsModuleSlotPanel({ section }) {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [items, setItems] = useState([]);
  const [saveError, setSaveError] = useState('');
  const [saveOk, setSaveOk] = useState('');
  const [saving, setSaving] = useState(false);
  const { valuesByModule, setValuesByModule, onFieldChange } = useSlotFieldDraft({});
  const { t } = useLocaleMessages(SLOT_LOCALE_PREFIX);

  const confModules = useMemo(() => confBoundModulesFromItems(items), [items]);

  const load = useCallback(() => {
    setLoading(true);
    setError('');
    setSaveError('');
    setSaveOk('');
    fetchSettingsContentSlot(section)
      .then(async (payload) => {
        const nextItems = payload.items || [];
        setItems(nextItems);
        const seeded = seedValuesFromItems(nextItems);
        const modules = confBoundModulesFromItems(nextItems);
        await Promise.all(
          modules.map(async (mod) => {
            try {
              const conf = await fetchModuleConf(mod);
              seeded[mod] = { ...(seeded[mod] || {}), ...(conf.values || {}) };
            } catch {
              /* 槽位自带 value 即可 */
            }
          }),
        );
        setValuesByModule(seeded);
      })
      .catch((err) => {
        setError(err?.message || t('ui.settings.slot.load_failed', '加载模块设置失败'));
        setItems([]);
      })
      .finally(() => setLoading(false));
  }, [section, setValuesByModule, t]);

  useEffect(() => {
    load();
  }, [load]);

  const handleSaveConf = async () => {
    if (!confModules.length) return;
    setSaving(true);
    setSaveError('');
    setSaveOk('');
    try {
      await Promise.all(
        confModules.map((mod) => saveModuleConf(mod, valuesByModule[mod] || {})),
      );
      setSaveOk(t('ui.settings.slot.save_ok', '已保存到 userspace/system/config/modules/。'));
      load();
    } catch (err) {
      setSaveError(err?.message || t('ui.settings.slot.save_failed', '保存失败'));
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <Loading
        variant="inline"
        message={t('ui.settings.slot.loading', '加载模块设置…')}
      />
    );
  }

  if (error) {
    return <Message status="error">{error}</Message>;
  }

  if (!items.length) {
    return (
      <Message status="info">
        {t('ui.settings.slot.empty', `本节暂无模块贡献（section=${section}）。`, {
          section,
        })}
      </Message>
    );
  }

  return (
    <Section className="settings-module-slot" gap="md">
      <SlotItems
        items={items}
        valuesByModule={valuesByModule}
        onFieldChange={onFieldChange}
      />
      {confModules.length ? (
        <div className="settings-module-slot__actions">
          {saveError ? <Message status="error">{saveError}</Message> : null}
          {saveOk ? <Message status="success">{saveOk}</Message> : null}
          <Button variant="primary" disabled={saving} onClick={handleSaveConf}>
            {saving
              ? t('ui.settings.slot.saving', '保存中…')
              : t('ui.settings.slot.save', '保存模块配置')}
          </Button>
        </div>
      ) : null}
    </Section>
  );
}

export default SettingsModuleSlotPanel;
