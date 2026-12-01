import React, { useEffect, useMemo } from 'react';
import { useLocation } from 'react-router-dom';
import {
  Heading,
  Loading,
  Message,
  Button,
  Section,
  Select as UiSelect,
  TextArea as UiTextArea,
  TextField as UiTextField,
} from 'ui';

function formatFeeRate(rate) {
  const n = Number(rate);
  if (!Number.isFinite(n)) return '—';
  if (n === 0) return '0';
  return String(n);
}

function formatFeeComponents(components) {
  if (!Array.isArray(components) || components.length === 0) {
    return '当前规则包未声明费用项。';
  }
  return components.map((c) => {
    const key = String(c?.key || '').trim() || 'fee';
    const desc = String(c?.description || '').trim();
    const side = String(c?.side || '').trim();
    const rate = formatFeeRate(c?.rate);
    const min = c?.min_amount != null && c?.min_amount !== ''
      ? `，最低 ${c.min_amount}`
      : '';
    const sideText = side ? `（${side}）` : '';
    const head = desc || key;
    return `${head}${sideText}：费率 ${rate}${min}`;
  }).join('\n');
}

export function SettingsDataPanel({
  loading,
  loadError,
  saveError,
  saveOk,
  saving,
  defaultStartDate,
  defaultMarketId,
  marketRulesOptions,
  assumedLatestCompletedDate,
  simulationResultsMaxStaleEnvs,
  onDefaultStartDateChange,
  onDefaultMarketIdChange,
  onAssumedLatestCompletedDateChange,
  onSimulationResultsMaxStaleEnvsChange,
  onSave,
  onReload,
}) {
  const location = useLocation();

  const selectedFeesText = useMemo(() => {
    const mid = String(defaultMarketId || '').trim();
    const row = (marketRulesOptions || []).find((o) => String(o.value) === mid);
    return formatFeeComponents(row?.fee_components);
  }, [defaultMarketId, marketRulesOptions]);

  useEffect(() => {
    if (loading) return undefined;
    if (location.hash !== '#retention') return undefined;
    const el = document.getElementById('settings-retention');
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    return undefined;
  }, [loading, location.hash]);

  if (loading) {
    return <Loading variant="inline" message="正在加载数据配置…" />;
  }

  return (
    <Section className="settings-data" gap="lg">
      <Section className="settings-data__intro" gap="md">
        <Heading level="h3" gap="none">数据范围</Heading>
        <p className="ntq-muted">
          设定默认的数据起点与终点，可收窄或截断实际库内区间。除数据更新外，各功能都按此范围运行。
        </p>
        {loadError ? <Message status="error">{loadError}</Message> : null}
        {saveError ? <Message status="error">{saveError}</Message> : null}
        {saveOk ? <Message status="success">{saveOk}</Message> : null}
        <Message status="warning">
          <div className="settings-data__guide">
            建议将您的数据区间配置成和数据库一致的区间。如果您是使用演示数据，那么默认起点是2023年1月1日，截止日期（假定最新已经完结的交易日）是2025年12月31日。
          </div>
        </Message>
      </Section>

      <Section className="settings-data__fields" gap="md">
        <Heading level="h3" gap="none">市场规则</Heading>
        <UiSelect
          label="默认市场规则"
          value={defaultMarketId || 'china_a_stock'}
          onChange={(e) => onDefaultMarketIdChange(e.target.value)}
          options={marketRulesOptions}
          required
          displayEmpty={false}
          hint="策略未单独指定 market_id 时使用；费率 / 涨跌停 / T+N 等均由此规则包提供。"
        />
        <UiTextArea
          label="当前规则费用（只读）"
          value={selectedFeesText}
          onChange={() => {}}
          rows={4}
          disabled
          hint="费用只在 market_rules 的 costs.fee_components 管理；这里只展示，策略 settings 不再配置费率。"
        />
      </Section>

      <Section className="settings-data__fields" gap="md">
        <Heading level="h3" gap="none">范围与保留</Heading>
        <UiTextField
          label="默认起始日期"
          value={defaultStartDate}
          onChange={(e) => onDefaultStartDateChange(e.target.value)}
          placeholder="20080101"
          hint="格式：YYYYMMDD"
        />
        <UiTextField
          label="假定最新已经完结的交易日"
          value={assumedLatestCompletedDate}
          onChange={(e) => onAssumedLatestCompletedDateChange(e.target.value)}
          placeholder="留空表示跟真实日历"
          hint="格式：YYYYMMDD；留空则跟真实交易日历"
        />
        <div id="settings-retention">
          <UiTextField
            label="过期回测结果最多保留组数"
            value={simulationResultsMaxStaleEnvs}
            onChange={(e) => onSimulationResultsMaxStaleEnvsChange(e.target.value)}
            placeholder="5"
            hint="策略或系统更新后，旧回测不能再跑，只作存档。这里限制这类存档最多留几组；超出会自动删最旧的一组。当前版本的新结果不受限。"
          />
        </div>
      </Section>

      <Section className="settings-data__form-actions" gap="md">
        <div className="settings-data__actions">
          <Button variant="primary" onClick={onSave} disabled={saving}>
            {saving ? '保存中…' : '保存数据设置'}
          </Button>
          <Button
            variant="glass"
            icon="refresh"
            iconSize="sm"
            onClick={onReload}
            disabled={saving}
          >
            重新读取
          </Button>
        </div>
      </Section>
    </Section>
  );
}
