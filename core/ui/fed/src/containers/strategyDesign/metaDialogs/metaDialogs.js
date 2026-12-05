import React from 'react';
import { Button, Dialog } from 'ui';
import {
  VersionPickerDialog,
  SETTINGS_RETENTION_HREF,
  lookupVersionById,
  retentionCapFromVersions,
} from 'containers/versionPick';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import { useStrategyDesignWorkbenchContext } from '../strategyDesignWorkbenchContext';
import './style.scss';

const LOCALE_PREFIX = 'ui.strategy.';

function StrategyDesignMetaDialogs() {
  const { t, tRich } = useLocaleMessages(LOCALE_PREFIX);
  const wb = useStrategyDesignWorkbenchContext();
  const pendingVersion = lookupVersionById(wb.configVersions, wb.pendingVersionId);
  const pendingDeleteVersion = lookupVersionById(wb.configVersions, wb.pendingDeleteVersionId);
  const retentionCap = retentionCapFromVersions(wb.configVersions);
  const pendingDeleteId = pendingDeleteVersion.id || wb.pendingDeleteVersionId;
  const cancelLabel = t('ui.strategy.meta.cancel', '取消');
  const busyLabel = t('ui.strategy.meta.busy', '处理中...');

  return (
    <>
      <Dialog
        open={wb.confirmOpen}
        onClose={() => wb.setConfirmOpen(false)}
        title={t('ui.strategy.meta.restore_title', '恢复历史版本配置')}
        size="sm"
        actions={(
          <>
            <Button variant="ghost" onClick={() => wb.setConfirmOpen(false)}>
              {cancelLabel}
            </Button>
            <Button
              variant="primary"
              disabled={wb.isSavingSettings}
              onClick={wb.confirmRestoreVersion}
            >
              {wb.isSavingSettings
                ? busyLabel
                : t('ui.strategy.meta.restore_confirm', '确认恢复')}
            </Button>
          </>
        )}
      >
        <p>
          {tRich(
            'ui.strategy.meta.restore_body',
            '将把版本 {id} 当时冻结的配置写回 settings.py，并刷新当前编辑器。未保存的草稿将被覆盖。',
            { id: <strong>{wb.pendingVersionId}</strong> },
          )}
        </p>
        {pendingVersion.envInvalid ? (
          <p className="ntq-muted">
            {t(
              'ui.strategy.meta.restore_env_invalid',
              '该版本产物仅供查阅。恢复配置后运行会按当前环境查找或新建 version，不会写回此目录。',
            )}
          </p>
        ) : null}
        {pendingVersion.expiresSoon ? (
          <p className="ntq-muted">
            {t(
              'ui.strategy.meta.restore_expires',
              '该版本所在的过时环境已接近保留上限，下次再出现新环境时可能整组被清理。恢复配置不受影响。',
            )}
          </p>
        ) : null}
      </Dialog>

      <VersionPickerDialog
        open={wb.moreVersionsOpen}
        onClose={wb.closeVersionsDialog}
        title={t('ui.strategy.meta.versions_title', '恢复到历史版本')}
        titleExtra={(
          <div className="ntq-meta-dialogs__retention ntq-muted">
            {tRich(
              'ui.strategy.meta.retention',
              '当前设置最多保留 「{cap}」组过时环境 · {settings}',
              {
                cap: (
                  <span className="ntq-meta-dialogs__retention-cap">
                    {retentionCap > 0 ? retentionCap : '—'}
                  </span>
                ),
                settings: (
                  <a
                    className="ntq-link"
                    href={SETTINGS_RETENTION_HREF}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    {t('ui.strategy.meta.go_settings', '去设置')}
                  </a>
                ),
              },
            )}
          </div>
        )}
        versions={wb.configVersions}
        selectedId={wb.selectedConfigVersion}
        emptyHint={t('ui.strategy.meta.versions_empty', '暂无可应用的工作台版本。')}
        onSelect={(versionId) => wb.requestApplyVersion(versionId)}
        renderSecondaryAction={(version) => (
          <div className="ntq-version-row-actions">
            <Button
              variant="ghost"
              icon="trash"
              className="ntq-version-row-action ntq-version-row-action--danger"
              aria-label={t('ui.strategy.meta.delete_aria', '删除 {id}', { id: version.id })}
              tooltip={t('ui.strategy.meta.delete_tip', '删除此版本产物')}
              disabled={wb.disableMetaActions || wb.isDeletingVersion}
              onClick={(event) => {
                event.preventDefault();
                event.stopPropagation();
                wb.requestDeleteVersion(version.id);
              }}
            />
          </div>
        )}
      />

      <Dialog
        open={wb.deleteConfirmOpen}
        onClose={() => {
          if (!wb.isDeletingVersion) wb.setDeleteConfirmOpen(false);
        }}
        title={t('ui.strategy.meta.delete_title', '确认删除 {id}？', { id: pendingDeleteId })}
        size="sm"
        elevated
        actions={(
          <>
            <Button
              variant="ghost"
              onClick={() => wb.setDeleteConfirmOpen(false)}
              disabled={wb.isDeletingVersion}
            >
              {cancelLabel}
            </Button>
            <Button
              variant="danger"
              disabled={wb.isDeletingVersion}
              onClick={wb.confirmDeleteVersion}
            >
              {wb.isDeletingVersion
                ? t('ui.strategy.meta.deleting', '删除中...')
                : t('ui.strategy.meta.delete_confirm', '确认删除')}
            </Button>
          </>
        )}
      >
        <p>
          {t(
            'ui.strategy.meta.delete_body',
            '将永久删除这份回测的报告、缓存目录和版本登记，删除后无法恢复。',
          )}
        </p>
        <p className="ntq-muted">
          {t(
            'ui.strategy.meta.delete_hint',
            '不会改 settings.py，也不会改当前编辑器里的配置。',
          )}
        </p>
      </Dialog>

      <Dialog
        open={Boolean(wb.diskConflict)}
        onClose={() => {
          if (!wb.diskConflictBusy) wb.closeDiskConflict();
        }}
        title={t('ui.strategy.meta.conflict_title', '文件已更新')}
        size="sm"
        actions={(
          <>
            <Button
              variant="ghost"
              onClick={wb.closeDiskConflict}
              disabled={wb.diskConflictBusy}
            >
              {cancelLabel}
            </Button>
            <Button
              variant="glass"
              onClick={wb.confirmDiskConflictTakeFile}
              disabled={wb.diskConflictBusy}
            >
              {t('ui.strategy.meta.conflict_take_file', '用文件覆盖编辑器')}
            </Button>
            <Button
              variant="primary"
              onClick={wb.confirmDiskConflictOverwriteFile}
              disabled={wb.diskConflictBusy}
            >
              {wb.diskConflictBusy
                ? busyLabel
                : (wb.diskConflict?.intent === 'restore'
                  ? t('ui.strategy.meta.conflict_force_restore', '仍要恢复历史版本')
                  : t('ui.strategy.meta.conflict_overwrite', '用编辑器覆盖文件'))}
            </Button>
          </>
        )}
      >
        <p>
          {t(
            'ui.strategy.meta.conflict_body',
            'settings.py 已在别处修改，与当前编辑器草稿不一致。',
          )}
        </p>
        {wb.diskConflict?.intent === 'restore' ? (
          <p className="ntq-muted">
            {t(
              'ui.strategy.meta.conflict_restore_hint',
              '继续恢复会丢掉当前草稿，并用历史版本覆盖磁盘上的新改动。',
            )}
          </p>
        ) : null}
        {wb.diskConflict?.intent === 'run' ? (
          <p className="ntq-muted">
            {t(
              'ui.strategy.meta.conflict_run_hint',
              '用编辑器覆盖文件后才会继续运行。',
            )}
          </p>
        ) : null}
      </Dialog>
    </>
  );
}

export default StrategyDesignMetaDialogs;
