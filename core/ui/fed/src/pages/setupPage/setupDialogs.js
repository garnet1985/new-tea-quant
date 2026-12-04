import React from 'react';
import { Button, Dialog } from 'ui';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';

const LOCALE_PREFIX = 'ui.setup.';

function SetupDialogs({
  overwriteConfirmOpen,
  setOverwriteConfirmOpen,
  dbRiskConfirmOpen,
  setDbRiskConfirmOpen,
  dbRiskContext,
  onConfirmOverwrite,
  onConfirmDbRisk,
}) {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const isDuckdb = Boolean(dbRiskContext.isDuckdb) || dbRiskContext.dbType === 'duckdb';
  const dbLabel = dbRiskContext.dbType || dbRiskContext.database
    ? t(
      'ui.setup.dialog.db_id',
      '（{type}:{name}）',
      {
        type: dbRiskContext.dbType || t('ui.setup.dialog.db_generic', '数据库'),
        name: dbRiskContext.database || t('ui.setup.dialog.db_unnamed', '未命名'),
      },
    )
    : '';

  return (
    <>
      <Dialog
        open={overwriteConfirmOpen}
        onClose={() => setOverwriteConfirmOpen(false)}
        title={t('ui.setup.dialog.overwrite_title', '确认覆盖用户空间')}
        size="sm"
        actions={(
          <>
            <Button variant="ghost" onClick={() => setOverwriteConfirmOpen(false)}>
              {t('ui.setup.dialog.cancel', '取消')}
            </Button>
            <Button
              variant="danger"
              onClick={() => {
                setOverwriteConfirmOpen(false);
                onConfirmOverwrite();
              }}
            >
              {t('ui.setup.dialog.overwrite_confirm', '确认覆盖')}
            </Button>
          </>
        )}
      >
        <p className="ntq-muted">
          {t(
            'ui.setup.dialog.overwrite_body',
            '您已选择“覆盖用户空间”。此操作会删除目标目录中的现有内容，并重新初始化，可能覆盖现有策略、标签和用户配置。确定继续吗？',
          )}
        </p>
      </Dialog>

      <Dialog
        open={dbRiskConfirmOpen}
        onClose={() => setDbRiskConfirmOpen(false)}
        title={t('ui.setup.dialog.db_risk_title', '确认是否覆盖已有数据')}
        size="sm"
        actions={(
          <>
            <Button variant="ghost" onClick={() => setDbRiskConfirmOpen(false)}>
              {t('ui.setup.dialog.db_risk_back', '返回检查')}
            </Button>
            <Button
              variant="attention"
              onClick={() => {
                setDbRiskConfirmOpen(false);
                onConfirmDbRisk();
              }}
            >
              {t('ui.setup.dialog.db_risk_continue', '我已确认，继续')}
            </Button>
          </>
        )}
      >
        <p className="ntq-muted">
          {isDuckdb
            ? t(
              'ui.setup.dialog.db_risk_duckdb',
              '系统检测到本地数据库目录中已有数据文件。继续安装后，导入演示数据可能覆盖其中部分内容，且通常无法撤销。请确认要继续。',
            )
            : t(
              'ui.setup.dialog.db_risk_server',
              '系统检测到目标数据库{id}已存在。继续安装后，导入演示数据可能覆盖其中部分内容，且通常无法撤销。请确认要继续。',
              { id: dbLabel },
            )}
        </p>
      </Dialog>
    </>
  );
}

export default SetupDialogs;
