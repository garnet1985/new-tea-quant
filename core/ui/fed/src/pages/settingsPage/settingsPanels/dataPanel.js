import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import {
  Heading,
  Loading,
  Message,
  Button,
  Dialog,
  Section,
  Select as UiSelect,
  TextArea as UiTextArea,
  TextField as UiTextField,
} from 'ui';
import { showToast } from 'ui/message/toast';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import {
  fetchDataSourceList,
  getDataSourceDisplayLabel,
  startDataSourceRenew,
} from '../../../api/dataSourceApi';

const LOCALE_PREFIX = 'ui.settings.data.';

function formatFeeRate(rate) {
  const n = Number(rate);
  if (!Number.isFinite(n)) return '—';
  if (n === 0) return '0';
  return String(n);
}

function formatFeeComponents(t, components) {
  if (!Array.isArray(components) || components.length === 0) {
    return t('ui.settings.data.fees_empty', '当前规则包未声明费用项。');
  }
  return components.map((c) => {
    const key = String(c?.key || '').trim() || 'fee';
    const desc = String(c?.description || '').trim();
    const side = String(c?.side || '').trim();
    const rate = formatFeeRate(c?.rate);
    const min = c?.min_amount != null && c?.min_amount !== ''
      ? t('ui.settings.data.fee_min', '，最低 {min}', { min: c.min_amount })
      : '';
    const sideText = side ? `（${side}）` : '';
    const head = desc || key;
    const ratePart = t('ui.settings.data.fee_rate', '：费率 {rate}', { rate });
    return `${head}${sideText}${ratePart}${min}`;
  }).join('\n');
}

function ForceRenewSection() {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [rows, setRows] = useState([]);
  const [sourceKey, setSourceKey] = useState('');
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState('');

  const loadSources = useCallback(() => {
    setLoading(true);
    setLoadError('');
    fetchDataSourceList({ page: 1, limit: 500 })
      .then((res) => {
        const items = Array.isArray(res?.data) ? res.data : [];
        setRows(items);
        setSourceKey((prev) => {
          if (prev && items.some((row) => row.name === prev)) return prev;
          const firstReady = items.find((row) => row.can_renew);
          return firstReady?.name || items[0]?.name || '';
        });
      })
      .catch((err) => {
        setLoadError(err?.message || t('ui.settings.data.force_load_failed', '无法加载数据源列表'));
        setRows([]);
      })
      .finally(() => setLoading(false));
  }, [t]);

  useEffect(() => {
    loadSources();
  }, [loadSources]);

  const options = useMemo(
    () => rows.map((row) => {
      const label = getDataSourceDisplayLabel(row) || row.name;
      const origin = row.is_custom
        ? t('ui.settings.data.force_origin_custom', '自定义')
        : t('ui.settings.data.force_origin_system', '系统');
      const blocked = row.can_renew
        ? ''
        : t('ui.settings.data.force_option_blocked', '（当前不可更新）');
      return {
        value: row.name,
        label: `${label} · ${origin}${blocked}`,
        disabled: !row.can_renew,
      };
    }),
    [rows, t],
  );

  const selected = useMemo(
    () => rows.find((row) => row.name === sourceKey) || null,
    [rows, sourceKey],
  );

  const canForce = Boolean(selected?.can_renew) && !starting;

  const handleConfirm = () => {
    if (!selected?.can_renew || starting) return;
    setStarting(true);
    setStartError('');
    startDataSourceRenew(selected.name, { force: true })
      .then((started) => {
        setConfirmOpen(false);
        showToast({
          status: 'info',
          duration: 5000,
          content: started?.queued
            ? (started.reason || t(
              'ui.settings.data.force_queued',
              '已加入管道队列，当前任务结束后将自动强制更新',
            ))
            : t(
              'ui.settings.data.force_started',
              '已开始强制更新「{name}」',
              { name: getDataSourceDisplayLabel(selected) },
            ),
        });
      })
      .catch((err) => {
        setStartError(
          err?.message || t('ui.settings.data.force_failed', '无法开始强制更新'),
        );
      })
      .finally(() => setStarting(false));
  };

  return (
    <Section className="settings-data__fields" gap="md" id="settings-force-renew">
      <Heading level="h3" gap="none">
        {t('ui.settings.data.section_force', '强制更新数据源')}
      </Heading>
      <p className="ntq-muted">
        {t(
          'ui.settings.data.force_intro',
          '从会员权益起点全量重拉所选数据源（等同 CLI -f）。日常请用数据源页「一键更新」；此处用于排障、自定义源，以及必须重算历史窗的场景。强制更新 K 线等大体量源会很慢。',
        )}
      </p>
      {loadError ? <Message status="error">{loadError}</Message> : null}
      {loading ? (
        <Loading
          variant="inline"
          message={t('ui.settings.data.force_loading', '正在加载数据源…')}
        />
      ) : (
        <>
          <UiSelect
            label={t('ui.settings.data.force_source_label', '数据源')}
            value={sourceKey}
            onChange={(e) => setSourceKey(e.target.value)}
            options={options}
            displayEmpty={false}
            hint={t(
              'ui.settings.data.force_source_hint',
              '含系统与自定义源。不可更新的项通常缺 Token。',
            )}
          />
          <div className="settings-data__actions">
            <Button
              variant="primary"
              icon="play"
              disabled={!canForce || options.length === 0}
              onClick={() => {
                setStartError('');
                setConfirmOpen(true);
              }}
            >
              {t('ui.settings.data.force_action', '强制更新此项')}
            </Button>
            <Button
              variant="glass"
              icon="refresh"
              iconSize="sm"
              onClick={loadSources}
              disabled={loading || starting}
            >
              {t('ui.settings.common.reload', '重新读取')}
            </Button>
          </div>
        </>
      )}

      <Dialog
        open={confirmOpen}
        onClose={() => !starting && setConfirmOpen(false)}
        title={t('ui.settings.data.force_confirm_title', '强制更新「{name}」？', {
          name: getDataSourceDisplayLabel(selected) || sourceKey,
        })}
        size="md"
        actions={(
          <>
            <Button
              variant="ghost"
              onClick={() => setConfirmOpen(false)}
              disabled={starting}
            >
              {t('ui.settings.common.cancel', '取消')}
            </Button>
            <Button
              variant="primary"
              onClick={handleConfirm}
              disabled={starting || !canForce}
            >
              {starting
                ? t('ui.settings.data.force_starting', '正在开始…')
                : t('ui.settings.data.force_confirm', '确认强制更新')}
            </Button>
          </>
        )}
      >
        <div className="settings-data__dialog-body">
          <p>
            {t(
              'ui.settings.data.force_warn1',
              '将跳过日缓存与「是否过期」门控，按会员权益起点重拉。大体量源（如 K 线）可能耗时很长、占用较多流量。',
            )}
          </p>
          <p className="ntq-muted">
            {t(
              'ui.settings.data.force_warn2',
              '日常增量请回数据源页使用一键更新。',
            )}
          </p>
          {startError ? <Message status="error">{startError}</Message> : null}
        </div>
      </Dialog>
    </Section>
  );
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
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const location = useLocation();

  const selectedFeesText = useMemo(() => {
    const mid = String(defaultMarketId || '').trim();
    const row = (marketRulesOptions || []).find((o) => String(o.value) === mid);
    return formatFeeComponents(t, row?.fee_components);
  }, [defaultMarketId, marketRulesOptions, t]);

  useEffect(() => {
    if (loading) return undefined;
    const hash = String(location.hash || '').replace(/^#/, '');
    if (hash !== 'retention' && hash !== 'force-renew') return undefined;
    const el = document.getElementById(
      hash === 'force-renew' ? 'settings-force-renew' : 'settings-retention',
    );
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    return undefined;
  }, [loading, location.hash]);

  if (loading) {
    return (
      <Loading
        variant="inline"
        message={t('ui.settings.data.loading', '正在加载数据配置…')}
      />
    );
  }

  return (
    <Section className="settings-data" gap="lg">
      <Section className="settings-data__intro" gap="md">
        <Heading level="h3" gap="none">
          {t('ui.settings.data.section_intro', '数据范围')}
        </Heading>
        <p className="ntq-muted">
          {t(
            'ui.settings.data.intro',
            '设定默认的数据起点与终点，可收窄或截断实际库内区间。除数据更新外，各功能都按此范围运行。',
          )}
        </p>
        {loadError ? <Message status="error">{loadError}</Message> : null}
        {saveError ? <Message status="error">{saveError}</Message> : null}
        {saveOk ? <Message status="success">{saveOk}</Message> : null}
        <Message status="warning">
          <div className="settings-data__guide">
            {t(
              'ui.settings.data.guide',
              '建议将您的数据区间配置成和数据库一致的区间。如果您是使用演示数据，那么默认起点是2023年1月1日，截止日期（假定最新已经完结的交易日）是2025年12月31日。',
            )}
          </div>
        </Message>
      </Section>

      <Section className="settings-data__fields" gap="md">
        <Heading level="h3" gap="none">
          {t('ui.settings.data.section_market', '市场规则')}
        </Heading>
        <UiSelect
          label={t('ui.settings.data.market_label', '默认市场规则')}
          value={defaultMarketId || 'china_a_stock'}
          onChange={(e) => onDefaultMarketIdChange(e.target.value)}
          options={marketRulesOptions}
          required
          displayEmpty={false}
          hint={t(
            'ui.settings.data.market_hint',
            '策略未单独指定 market_id 时使用；费率 / 涨跌停 / T+N 等均由此规则包提供。',
          )}
        />
        <Button
          variant="ghost"
          component={Link}
          to="/advanced/market-rules"
        >
          {t('ui.settings.data.market_rules_link', '查看各市场规则')}
        </Button>
        <UiTextArea
          label={t('ui.settings.data.fees_label', '当前规则费用（只读）')}
          value={selectedFeesText}
          onChange={() => {}}
          rows={4}
          disabled
          hint={t(
            'ui.settings.data.fees_hint',
            '费用只在 market_rules 的 costs.fee_components 管理；这里只展示，策略 settings 不再配置费率。',
          )}
        />
      </Section>

      <Section className="settings-data__fields" gap="md">
        <Heading level="h3" gap="none">
          {t('ui.settings.data.section_range', '范围与保留')}
        </Heading>
        <UiTextField
          label={t('ui.settings.data.start_label', '默认起始日期')}
          value={defaultStartDate}
          onChange={(e) => onDefaultStartDateChange(e.target.value)}
          placeholder="20080101"
          hint={t('ui.settings.data.start_hint', '格式：YYYYMMDD')}
        />
        <UiTextField
          label={t('ui.settings.data.asof_label', '假定最新已经完结的交易日')}
          value={assumedLatestCompletedDate}
          onChange={(e) => onAssumedLatestCompletedDateChange(e.target.value)}
          placeholder={t('ui.settings.data.asof_ph', '留空表示跟真实日历')}
          hint={t('ui.settings.data.asof_hint', '格式：YYYYMMDD；留空则跟真实交易日历')}
        />
        <div id="settings-retention">
          <UiTextField
            label={t('ui.settings.data.stale_label', '过期回测结果最多保留组数')}
            value={simulationResultsMaxStaleEnvs}
            onChange={(e) => onSimulationResultsMaxStaleEnvsChange(e.target.value)}
            placeholder="5"
            hint={t(
              'ui.settings.data.stale_hint',
              '策略或系统更新后，旧回测不能再跑，只作存档。这里限制这类存档最多留几组；超出会自动删最旧的一组。当前版本的新结果不受限。',
            )}
          />
        </div>
      </Section>

      <ForceRenewSection />

      <Section className="settings-data__form-actions" gap="md">
        <div className="settings-data__actions">
          <Button variant="primary" onClick={onSave} disabled={saving}>
            {saving
              ? t('ui.settings.common.saving', '保存中…')
              : t('ui.settings.data.save', '保存数据设置')}
          </Button>
          <Button
            variant="glass"
            icon="refresh"
            iconSize="sm"
            onClick={onReload}
            disabled={saving}
          >
            {t('ui.settings.common.reload', '重新读取')}
          </Button>
        </div>
      </Section>
    </Section>
  );
}
