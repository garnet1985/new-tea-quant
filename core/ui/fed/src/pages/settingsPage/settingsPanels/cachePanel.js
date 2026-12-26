import React, { useMemo, useState } from 'react';
import {
  Checkbox as UiCheckbox,
  Dialog,
  Heading,
  Message,
  Button,
  Section,
} from 'ui';
import {
  clearSettingsCache,
} from '../../../api/settingsApi';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';

/** 含 cache.* 与 common.cancel。 */
const LOCALE_PREFIX = 'ui.settings.';


const CACHE_OPTION_DEFS = [
  {
    key: 'clear_backtest_results',
    labelKey: 'ui.settings.cache.opt_backtest',
    labelFallback: '回测结果文件清理',
    hintKey: 'ui.settings.cache.opt_backtest_hint',
    hintFallback: '删除各策略 results/simulations/ 下的回测结果文件。',
  },
  {
    key: 'clear_scan_results',
    labelKey: 'ui.settings.cache.opt_scan',
    labelFallback: '扫描结果文件清理',
    hintKey: 'ui.settings.cache.opt_scan_hint',
    hintFallback: '删除各策略 results/scan/ 下的扫描结果文件。',
  },
  {
    key: 'clear_userspace_ntq',
    labelKey: 'ui.settings.cache.opt_ntq',
    labelFallback: '用户空间文件清理',
    hintKey: 'ui.settings.cache.opt_ntq_hint',
    hintFallback: '删除 userspace/system/.ntq/（进度、导入数据下载包、临时文件等）。不含项目根目录下的 .ntq/。勾选此项时已包含下方静态数据包清理。',
  },
  {
    key: 'clear_static_packages',
    labelKey: 'ui.settings.cache.opt_packages',
    labelFallback: '静态数据包清理',
    hintKey: 'ui.settings.cache.opt_packages_hint',
    hintFallback: '删除 userspace/system/.ntq/packages/ 下已下载的 demo / member / full 数据包。下次导入需重新下载。',
  },
];

const DEFAULT_CACHE_SELECTION = {
  clear_backtest_results: true,
  clear_scan_results: true,
  clear_userspace_ntq: true,
  clear_static_packages: false,
};

export function SettingsCachePanel() {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const cacheOptions = useMemo(
    () => CACHE_OPTION_DEFS.map((opt) => ({
      key: opt.key,
      label: t(opt.labelKey, opt.labelFallback),
      hint: t(opt.hintKey, opt.hintFallback),
    })),
    [t],
  );
  const [selection, setSelection] = useState({ ...DEFAULT_CACHE_SELECTION });
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [clearing, setClearing] = useState(false);
  const [clearError, setClearError] = useState('');
  const [clearOk, setClearOk] = useState('');

  const hasSelection = useMemo(
    () => Object.values(selection).some(Boolean),
    [selection],
  );

  const selectedLabels = useMemo(
    () => cacheOptions.filter((opt) => selection[opt.key]).map((opt) => opt.label),
    [cacheOptions, selection],
  );

  const handleToggle = (key) => (_event, checked) => {
    setSelection((prev) => ({ ...prev, [key]: checked }));
    setClearOk('');
    setClearError('');
  };

  const handleConfirmClear = () => {
    setClearing(true);
    setClearError('');
    setClearOk('');
    clearSettingsCache(selection)
      .then((res) => {
        setClearOk(res.message || t('ui.settings.cache.clear_ok', '缓存已经全部清理'));
        setSelection({ ...DEFAULT_CACHE_SELECTION });
      })
      .catch((e) => {
        setClearError(e?.message || t('ui.settings.cache.clear_failed', '清理失败'));
      })
      .finally(() => {
        setClearing(false);
        setConfirmOpen(false);
      });
  };

  return (
    <Section className="settings-cache" gap="lg">
      <Section className="settings-cache__types" gap="md">
        <Heading level="h3" gap="none">
          {t('ui.settings.cache.section', '缓存管理')}
        </Heading>
        <p className="ntq-muted">
          {t(
            'ui.settings.cache.intro',
            '勾选需要清理的缓存类型，点击「一键清理」来释放更多磁盘空间。',
          )}
        </p>
        {clearError ? <Message status="error">{clearError}</Message> : null}
        {clearOk ? <Message status="success">{clearOk}</Message> : null}
        <div
          className="settings-cache__options"
          role="group"
          aria-label={t('ui.settings.cache.aria', '缓存清理选项')}
        >
          {cacheOptions.map((opt) => (
            <UiCheckbox
              key={opt.key}
              className="settings-cache__option"
              checked={Boolean(selection[opt.key])}
              onChange={handleToggle(opt.key)}
              disabled={clearing}
              label={(
                <span className="settings-cache__option-text">
                  <span className="settings-cache__option-title">{opt.label}</span>
                  <span className="settings-cache__option-hint">{opt.hint}</span>
                </span>
              )}
            />
          ))}
        </div>
      </Section>

      <Section className="settings-cache__form-actions" gap="md">
        <div className="settings-cache__actions">
          <Button
            variant="danger"
            disabled={!hasSelection || clearing}
            onClick={() => setConfirmOpen(true)}
          >
            {clearing
              ? t('ui.settings.cache.clearing', '清理中…')
              : t('ui.settings.cache.clear', '一键清理')}
          </Button>
        </div>
        <Dialog
          open={confirmOpen}
          onClose={() => !clearing && setConfirmOpen(false)}
          title={t('ui.settings.cache.confirm_title', '确认清理缓存')}
          size="sm"
          actions={(
            <>
              <Button
                variant="ghost"
                onClick={() => setConfirmOpen(false)}
                disabled={clearing}
              >
                {t('ui.settings.common.cancel', '取消')}
              </Button>
              <Button
                variant="danger"
                onClick={handleConfirmClear}
                disabled={clearing}
              >
                {clearing
                  ? t('ui.settings.cache.clearing', '清理中…')
                  : t('ui.settings.cache.confirm', '确认清理')}
              </Button>
            </>
          )}
        >
          <div className="settings-cache__dialog-body">
            <p className="ntq-muted">
              {t('ui.settings.cache.confirm_body', '将清理以下项，此操作不可撤销：')}
            </p>
            <ul className="settings-cache__dialog-list">
              {selectedLabels.map((label) => (
                <li key={label}>{label}</li>
              ))}
            </ul>
          </div>
        </Dialog>
      </Section>
    </Section>
  );
}