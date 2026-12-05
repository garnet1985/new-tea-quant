import React, { useCallback, useEffect, useMemo, useState } from 'react';
import PropTypes from 'prop-types';
import {
  importStrategyPackage,
  previewStrategyPackageImport,
} from 'api/strategyApi';
import { useAsyncAction } from 'service/useAsyncAction';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import { Button, Dialog, Message, RadioGroup } from 'ui';
import './style.scss';

const LOCALE_PREFIX = 'ui.strategy.';

function StrategyPackageImportDialog({ open, onClose, onSuccess = null }) {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const [file, setFile] = useState(null);
  const [policy, setPolicy] = useState('reject');
  const [preview, setPreview] = useState(null);

  const policyOptions = useMemo(() => ([
    { value: 'reject', label: t('ui.strategy.import.policy_reject', '重名拒绝') },
    { value: 'skip_existing', label: t('ui.strategy.import.policy_skip', '跳过已存在') },
    { value: 'overwrite', label: t('ui.strategy.import.policy_overwrite', '覆盖已存在') },
  ]), [t]);

  const statusLabel = useCallback((status) => {
    if (status === 'will_install') return t('ui.strategy.import.status_install', '将安装');
    if (status === 'exists_skip') return t('ui.strategy.import.status_skip', '跳过（已存在）');
    if (status === 'conflict') return t('ui.strategy.import.status_conflict', '冲突');
    return status || '—';
  }, [t]);

  const previewAction = useAsyncAction(
    useCallback(
      ({ importFile, importPolicy }) => previewStrategyPackageImport(importFile, { policy: importPolicy }),
      [],
    ),
  );
  const importAction = useAsyncAction(
    useCallback(
      ({ importFile, importPolicy }) => importStrategyPackage(importFile, { policy: importPolicy }),
      [],
    ),
  );

  const busy = previewAction.busy || importAction.busy;
  const error = previewAction.error || importAction.error;
  const { clearError: clearPreviewError } = previewAction;
  const { clearError: clearImportError } = importAction;

  useEffect(() => {
    if (!open) {
      setFile(null);
      setPolicy('reject');
      setPreview(null);
      clearPreviewError();
      clearImportError();
    }
  }, [open, clearPreviewError, clearImportError]);

  const handleFileChange = (event) => {
    setFile(event.target.files?.[0] || null);
    setPreview(null);
    clearPreviewError();
    clearImportError();
  };

  const handlePreview = async () => {
    if (!file) return;
    try {
      const result = await previewAction.run({ importFile: file, importPolicy: policy });
      setPreview(result);
    } catch {
      setPreview(null);
    }
  };

  const handleImport = async () => {
    if (!file) return;
    try {
      const result = await importAction.run({ importFile: file, importPolicy: policy });
      onSuccess?.(result);
      onClose();
    } catch (e) {
      if (e?.preview) setPreview(e.preview);
    }
  };

  return (
    <Dialog
      open={open}
      onClose={busy ? undefined : onClose}
      title={t('ui.strategy.import.title', '导入策略包')}
      size="sm"
      className="strategy-package-import-dialog"
      actions={(
        <div className="strategy-package-import-dialog__actions">
          <Button
            variant="ghost"
            onClick={onClose}
            disabled={busy}
            className="strategy-package-import-dialog__btn"
          >
            {t('ui.strategy.import.cancel', '取消')}
          </Button>
          <Button
            variant="glass"
            onClick={handlePreview}
            disabled={!file || busy}
            className="strategy-package-import-dialog__btn"
          >
            {t('ui.strategy.import.preview', '预览')}
          </Button>
          <Button
            variant="primary"
            onClick={handleImport}
            disabled={!file || busy}
            className="strategy-package-import-dialog__btn strategy-package-import-dialog__btn--primary"
          >
            {t('ui.strategy.import.submit', '导入策略包')}
          </Button>
        </div>
      )}
    >
      <div className="strategy-package-import-dialog__body">
        <p className="ntq-muted">
          {t(
            'ui.strategy.import.hint',
            '仅支持策略交流包（策略目录及依赖的标签与适配器），文件格式为 .zip。',
          )}
        </p>
        <Button
          variant="glass"
          component="label"
          disabled={busy}
          className="strategy-package-import-dialog__file"
        >
          {t('ui.strategy.import.pick_file', '选择策略包文件')}
          <input type="file" accept=".zip,application/zip" hidden onChange={handleFileChange} />
        </Button>
        {file ? (
          <p className="ntq-muted">
            {t('ui.strategy.import.selected', '已选：{name}', { name: file.name })}
          </p>
        ) : null}

        <RadioGroup
          label={t('ui.strategy.import.policy_label', '重名处理')}
          options={policyOptions}
          value={policy}
          disabled={busy}
          onChange={(e) => {
            setPolicy(e.target.value);
            setPreview(null);
          }}
        />

        {error ? <Message status="error">{error}</Message> : null}

        {preview?.items?.length ? (
          <div className="strategy-package-import-dialog__preview">
            <h4 className="strategy-package-import-dialog__preview-title">
              {t(
                'ui.strategy.import.preview_title',
                '预览（{status}）',
                {
                  status: preview.ok
                    ? t('ui.strategy.import.preview_ok', '可导入')
                    : t('ui.strategy.import.preview_conflict', '存在冲突'),
                },
              )}
            </h4>
            <ul className="strategy-package-import-dialog__list">
              {preview.items.map((row) => (
                <li key={`${row.kind}:${row.name}`} className="strategy-package-import-dialog__item">
                  <span className="strategy-package-import-dialog__item-name">
                    {`${row.kind} / ${row.name}`}
                  </span>
                  <span className="strategy-package-import-dialog__item-status ntq-muted">
                    {statusLabel(row.status)}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        ) : null}
      </div>
    </Dialog>
  );
}

StrategyPackageImportDialog.propTypes = {
  open: PropTypes.bool.isRequired,
  onClose: PropTypes.func.isRequired,
  onSuccess: PropTypes.func,
};

export default StrategyPackageImportDialog;
