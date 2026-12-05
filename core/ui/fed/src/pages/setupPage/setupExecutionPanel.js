import React from 'react';
import { Icon, Message } from 'ui';
import { progressRatio } from 'service/progress/ratio';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import { SETUP_ROW_STATE, setupRowStateLabel } from './setup.helpers';
import './setupExecutionPanel.scss';

const LOCALE_PREFIX = 'ui.setup.';

function stateIcon(row, runningStep, t) {
  if (runningStep && row.id === runningStep) {
    return (
      <span className="setup-step-state">
        <Icon name="refresh" size="md" spin />
        <span>{t('ui.setup.state.running', '执行中...')}</span>
      </span>
    );
  }
  if (row.state === SETUP_ROW_STATE.SUCCESS) {
    return (
      <span className="setup-step-state">
        <Icon name="success" size="md" tone="success" />
        <span>{setupRowStateLabel(row.state, t)}</span>
      </span>
    );
  }
  if (row.state === SETUP_ROW_STATE.FAILED) {
    return (
      <span className="setup-step-state">
        <Icon name="cancel" size="md" tone="error" />
        <span>{setupRowStateLabel(row.state, t)}</span>
      </span>
    );
  }
  if (row.state === SETUP_ROW_STATE.WAITING_INPUT) {
    return (
      <span className="setup-step-state">
        <Icon name="timer" size="md" tone="warning" />
        <span>{setupRowStateLabel(row.state, t)}</span>
      </span>
    );
  }
  return (
    <span className="setup-step-state">
      <Icon name="timer" size="md" tone="disabled" />
      <span>{setupRowStateLabel(row.state, t)}</span>
    </span>
  );
}

function SetupExecutionPanel({
  flowStage,
  progressText,
  runningStep,
  importProgress,
  pollWarning,
  rows,
}) {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  if (flowStage !== 'executing') return null;

  let importMessage = t('ui.setup.exec.import_preparing', '准备导入…');
  if (importProgress.phase === 'downloading' || importProgress.phase === 'preparing') {
    importMessage = importProgress.statusText
      || (importProgress.phase === 'downloading'
        ? t('ui.setup.exec.import_downloading', '数据下载中…')
        : t('ui.setup.exec.import_preparing', '准备导入…'));
  } else if (importProgress.totalTables > 0) {
    importMessage = t(
      'ui.setup.exec.import_tables',
      '导入进度：{done}/{total}（{pct}%）{table}',
      {
        done: importProgress.completedCount,
        total: importProgress.totalTables,
        pct: Math.round(progressRatio(importProgress.ratio) * 100),
        table: importProgress.currentTable
          ? t('ui.setup.exec.import_table_cur', '，正在处理：{name}', {
            name: importProgress.currentTable,
          })
          : '',
      },
    );
  }

  return (
    <section className="setup-exec-panel">
      <h3 className="setup-exec-panel__title">{t('ui.setup.exec.title', '正在安装')}</h3>
      <p className="setup-exec-panel__text ntq-muted">{progressText}</p>
      {pollWarning ? (
        <Message status="warning">
          {pollWarning}
        </Message>
      ) : null}
      {runningStep === 'import_data' && importProgress.running ? (
        <Message status="info">
          {importMessage}
        </Message>
      ) : null}
      <div className="setup-page__step-list">
        {rows.map((row) => (
          <div key={row.id} className="setup-page__step-row">
            <span className="setup-page__step-row-index">{row.order}</span>
            <div className="setup-page__step-row-main">
              <p className="setup-page__step-row-name">{row.name}</p>
            </div>
            {stateIcon(row, runningStep, t)}
          </div>
        ))}
      </div>
    </section>
  );
}

export default SetupExecutionPanel;
