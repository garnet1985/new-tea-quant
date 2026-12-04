import React from 'react';
import { Button, Heading, Section } from 'ui';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import {
  formatScanDate,
  formatStrategyVersionLabel,
  readWorkbenchVersion,
  SHOW_REPORT_GENERATED_AT,
} from './scanHelpers';

const LOCALE_PREFIX = 'ui.scan.';

/** 扫描完成后的摘要报告条。 */
export default function ScanReportSection({
  scanTriggeredAt,
  reportGeneratedAt,
  reportStrategyName,
  reportStrategyId,
  reportCount,
  onOpenDetail,
  reportPayload,
  reportDemo,
  enabledPostProcessors,
}) {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const strategyVersion = formatStrategyVersionLabel(readWorkbenchVersion(reportPayload))
    || String(reportPayload?.strategy_version || reportPayload?.strategyVersion || '').trim();

  const postValue = (() => {
    if (reportPayload?.post_process?.skipped) {
      return t('ui.scan.report.post_skipped', '本次已跳过');
    }
    const ran = Array.isArray(reportPayload?.post_process?.ran)
      ? reportPayload.post_process.ran
      : [];
    const enabled = Array.isArray(reportPayload?.post_process?.enabled)
      ? reportPayload.post_process.enabled
      : enabledPostProcessors.map((row) => row.key);
    if (ran.length) {
      return t('ui.scan.report.post_ran', '已运行 {names}', { names: ran.join('、') });
    }
    if (enabled.length) {
      return t(
        'ui.scan.report.post_enabled_no_result',
        '已启用但未回报运行结果（可能失败或跳过）',
      );
    }
    return t('ui.scan.report.post_off', '未启用');
  })();

  const modeLabel = reportDemo === true
    ? t('ui.scan.report.mode_demo', '演示模式')
    : t('ui.scan.report.mode_strict', '严格模式');

  return (
    <Section className="scan-section scan-section--report" gap="sm">
      <div className="scan-report__head">
        <Heading level="h3" gap="none">
          {t('ui.scan.report.title', '扫描报告')}
        </Heading>
        <span className="ntq-muted">
          {t(
            'ui.scan.report.scan_day',
            '扫描当日：{date}',
            { date: scanTriggeredAt || reportGeneratedAt || '—' },
          )}
        </span>
        {SHOW_REPORT_GENERATED_AT ? (
          <span className="ntq-muted">
            {t(
              'ui.scan.report.generated',
              '报告日期：{date}',
              { date: reportGeneratedAt || '—' },
            )}
          </span>
        ) : null}
      </div>
      <p className="scan-report__lead">
        {t('ui.scan.report.lead_before', '使用策略')}
        {' '}
        <strong>{reportStrategyName || reportStrategyId || '—'}</strong>
        {strategyVersion ? (
          <>
            {' '}
            <span className="ntq-muted">（{strategyVersion}）</span>
          </>
        ) : null}
        {' '}
        {t('ui.scan.report.lead_after', '扫描完成：共找到')}
        {' '}
        <Button
          variant="ghost"
          className="scan-report__count"
          disabled={reportCount == null}
          onClick={(e) => {
            e.stopPropagation();
            if (!reportStrategyId || reportCount == null) return;
            onOpenDetail(reportStrategyId);
          }}
        >
          {reportCount == null ? '—' : reportCount}
        </Button>
        {' '}
        {t('ui.scan.report.lead_unit', '个机会')}
      </p>
      <div className="scan-report__facts ntq-muted">
        <p>
          {t(
            'ui.scan.report.fact_date',
            '- 扫描日期：{value}',
            { value: formatScanDate(reportPayload?.date) || '—' },
          )}
        </p>
        <p>
          {t(
            'ui.scan.report.fact_version',
            '- 策略版本：{value}',
            { value: strategyVersion || '—' },
          )}
        </p>
        <p>
          {t(
            'ui.scan.report.fact_stocks',
            '- 总扫描股票数：{value}',
            { value: Number(reportPayload?.total_stocks ?? 0) || '—' },
          )}
        </p>
        <p>
          {t('ui.scan.report.fact_mode', '- 模式：{value}', { value: modeLabel })}
        </p>
        <p>
          {t('ui.scan.report.fact_post', '- 扫描后处理：{value}', { value: postValue })}
        </p>
      </div>
      <p className="ntq-muted scan-report__hint">
        {t('ui.scan.report.hint', '请点击表格里的机会数量查看详情。')}
      </p>
    </Section>
  );
}
