import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Block,
  Button,
  Column,
  DataGrid,
  DefinitionList,
  Heading,
  Message,
  NumberField,
  Select,
  Tabs,
} from 'ui';
import { showToast } from 'ui/message/toast';
import { PageLayout } from 'ntq-ui';
import { fetchDataSettings, saveDataSettings } from 'api/settingsApi';
import { fetchMarketRules, saveMarketCommission } from 'api/marketRulesApi';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import './marketRulesPage.scss';

const LOCALE_PREFIX = 'ui.market_rules.page.';
const MARKET_ORDER = {
  china_a_stock: 0,
  hong_kong: 1,
  us_stock: 2,
};

function sortMarkets(rows) {
  return [...rows].sort((a, b) => {
    const ai = MARKET_ORDER[a.market_id] ?? 50;
    const bi = MARKET_ORDER[b.market_id] ?? 50;
    if (ai !== bi) return ai - bi;
    return String(a.name || '').localeCompare(String(b.name || ''), 'zh');
  });
}

const GRID_PROPS = {
  autoHeight: true,
  density: 'sm',
  bordered: false,
  hideFooter: true,
  disableColumnMenu: true,
  rowHeight: 48,
  columnHeaderHeight: 40,
};

function yn(value, yes, no) {
  return value ? yes : no;
}

function sellRuleText(days, t) {
  const n = Number(days);
  if (n === 0) return t('ui.market_rules.page.sell_same_day', '当天买入，当天可以卖');
  if (n === 1) return t('ui.market_rules.page.sell_next_day', '当天买入，下一交易日才能卖');
  if (!Number.isFinite(n)) return '—';
  return t('ui.market_rules.page.sell_after_days', '买入后第 {n} 个交易日才能卖', { n });
}

function settleRuleText(days, t) {
  const n = Number(days);
  if (n === 0) return t('ui.market_rules.page.settle_same_day', '成交当天完成交收');
  if (n === 1) return t('ui.market_rules.page.settle_next_day', '成交后下一交易日完成交收');
  if (!Number.isFinite(n)) return '—';
  return t('ui.market_rules.page.settle_after_days', '成交后第 {n} 个交易日完成交收', { n });
}

function lotRuleText(market, t) {
  const min = market.lot?.default_min_lot;
  const step = market.lot?.default_lot_step;
  const fromList = market.lot?.source === 'data';
  if (fromList) {
    return t(
      'ui.market_rules.page.lot_from_list_value',
      '每只股票的一手股数以名单为准；名单没有时，至少 {min} 股，之后每次加 {step} 股',
      { min: min ?? '—', step: step ?? '—' },
    );
  }
  if (Number(min) === 1 && Number(step) === 1) {
    return t('ui.market_rules.page.lot_one_share', '可以按 1 股买卖');
  }
  if (min != null && min === step) {
    return t(
      'ui.market_rules.page.lot_round',
      '默认一手 {min} 股，之后每次加 {step} 股',
      { min, step },
    );
  }
  return t(
    'ui.market_rules.page.lot_min_step',
    '至少 {min} 股才能买，之后每次加 {step} 股',
    { min: min ?? '—', step: step ?? '—' },
  );
}

function MarketPanel({ market, t, onSaved }) {
  const [rate, setRate] = useState(market.commission?.rate ?? 0);
  const [minAmount, setMinAmount] = useState(market.commission?.min_amount ?? 0);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    setRate(market.commission?.rate ?? 0);
    setMinAmount(market.commission?.min_amount ?? 0);
    setError('');
  }, [market]);

  const save = () => {
    setSaving(true);
    setError('');
    saveMarketCommission(market.market_id, {
      rate: rate == null ? 0 : rate,
      minAmount: minAmount == null ? 0 : minAmount,
    })
      .then((next) => {
        if (next) onSaved(next);
        showToast({
          status: 'success',
          content: t('ui.market_rules.page.saved', '已保存佣金'),
        });
      })
      .catch((e) => {
        setError(e?.message || t('ui.market_rules.page.save_failed', '保存佣金失败'));
      })
      .finally(() => setSaving(false));
  };

  const amplitudeRows = (market.amplitude?.rules || []).map((row) => ({
    id: row.key || row.description,
    ...row,
  }));
  const feeRows = (market.fees || []).map((row, index) => ({
    id: `${row.key}-${index}`,
    ...row,
  }));
  const bandRows = (market.amplitude?.bands || []).map((row, index) => ({
    id: `band-${index}`,
    max_price: row.max_price == null ? t('ui.market_rules.page.band_rest', '其余') : row.max_price,
    limit: row.limit,
  }));

  return (
    <Column className="market-rules-page__split" variant="asideMain" gap="md" align="start">
      <div className="market-rules-page__aside">
        <Block className="market-rules-page__card" style={{ '--mr-accent': '#fb923c' }} surface="none" padding="md" gap="sm">
        <header className="market-rules-page__card-head">
          <Heading level="h3" gap="none">{t('ui.market_rules.page.overview', '基本规则')}</Heading>
          <span className="market-rules-page__card-mark">{market.currency || ''}</span>
        </header>
        <p className="market-rules-page__desc">{market.description}</p>
        <DefinitionList
          items={[
            { key: 'ccy', label: t('ui.market_rules.page.currency', '货币'), value: market.currency },
            { key: 'cal', label: t('ui.market_rules.page.calendar', '日历'), value: market.calendar },
            {
              key: 'sell',
              label: t('ui.market_rules.page.sell_t', '何时能卖'),
              value: sellRuleText(market.trading?.sell_restriction_t_plus, t),
            },
            {
              key: 'settle',
              label: t('ui.market_rules.page.settle_t', '何时交收'),
              value: settleRuleText(market.trading?.settlement_t_plus, t),
            },
            {
              key: 'short',
              label: t('ui.market_rules.page.short', '允许做空'),
              value: yn(
                market.trading?.allow_short,
                t('ui.market_rules.page.yes', '是'),
                t('ui.market_rules.page.no', '否'),
              ),
            },
            {
              key: 'ratio',
              label: t('ui.market_rules.page.default_ratio', '普通股票涨跌'),
              value: market.amplitude?.mode === 'absolute_bands'
                ? t('ui.market_rules.page.ratio_by_price', '按价格分档，看右侧价位表')
                : t(
                  'ui.market_rules.page.ratio_vs_prev',
                  '相对昨收 {limit}',
                  { limit: market.amplitude?.default_label || '—' },
                ),
            },
            market.amplitude?.default_risk_label
              ? {
                key: 'risk',
                label: t('ui.market_rules.page.default_risk', '风险警示股涨跌'),
                value: t(
                  'ui.market_rules.page.risk_vs_prev',
                  '相对昨收 {limit}',
                  { limit: market.amplitude.default_risk_label },
                ),
              }
              : null,
            {
              key: 'lot',
              label: t('ui.market_rules.page.lot', '一手股数'),
              value: lotRuleText(market, t),
            },
          ].filter(Boolean)}
        />
        </Block>
        <Block className="market-rules-page__card" style={{ '--mr-accent': '#22d3ee' }} surface="none" padding="md" gap="sm">
        <header className="market-rules-page__card-head">
          <Heading level="h3" gap="none">{t('ui.market_rules.page.commission', '佣金')}</Heading>
          <span className="market-rules-page__card-mark">{t('ui.market_rules.page.editable', '可改')}</span>
        </header>
        {error ? <Message status="error">{error}</Message> : null}
        <NumberField
          label={t('ui.market_rules.page.commission_rate', '佣金率')}
          value={rate}
          onChange={setRate}
          min={0}
          max={0.05}
          step={0.00001}
          hint={t('ui.market_rules.page.commission_rate_hint', '0.00025 表示成交额的万 2.5')}
        />
        <NumberField
          label={t('ui.market_rules.page.commission_min', '最低佣金')}
          value={minAmount}
          onChange={setMinAmount}
          min={0}
          step={1}
        />
        <Button className="market-rules-page__save" variant="primary" onClick={save} disabled={saving}>
          {saving
            ? t('ui.market_rules.page.saving', '保存中…')
            : t('ui.market_rules.page.save', '保存佣金')}
        </Button>
        </Block>
      </div>

      <div className="market-rules-page__main">
        <Block className="market-rules-page__card" style={{ '--mr-accent': '#22d3ee' }} surface="none" padding="md" gap="sm">
        <header className="market-rules-page__card-head">
          <Heading level="h3" gap="none">{t('ui.market_rules.page.amplitude', '涨跌幅')}</Heading>
          <span className="market-rules-page__card-mark">{market.amplitude?.default_label || ''}</span>
        </header>
        {amplitudeRows.length ? (
          <DataGrid
            {...GRID_PROPS}
            rows={amplitudeRows}
            columns={[
              { field: 'description', headerName: t('ui.market_rules.page.col_rule', '规则'), flex: 1.6, minWidth: 160 },
              { field: 'ratio_label', headerName: t('ui.market_rules.page.col_ratio', '幅度'), width: 88 },
              { field: 'risk_label', headerName: t('ui.market_rules.page.col_risk', '风险警示'), flex: 0.9, minWidth: 110 },
              { field: 'period_label', headerName: t('ui.market_rules.page.col_period', '生效'), width: 168 },
            ]}
          />
        ) : (
          <p className="market-rules-page__empty">{t('ui.market_rules.page.amplitude_empty', '没有分档规则。')}</p>
        )}
        {bandRows.length ? (
          <DataGrid
            {...GRID_PROPS}
            rows={bandRows}
            columns={[
              { field: 'max_price', headerName: t('ui.market_rules.page.col_max_price', '昨收不超过'), flex: 1 },
              { field: 'limit', headerName: t('ui.market_rules.page.col_abs_limit', '最多涨跌'), width: 120 },
            ]}
          />
        ) : null}
        </Block>
        {(market.lot?.rules || []).length ? (
          <Block className="market-rules-page__card" style={{ '--mr-accent': '#f472b6' }} surface="none" padding="md" gap="sm">
            <header className="market-rules-page__card-head">
              <Heading level="h3" gap="none">{t('ui.market_rules.page.lot_rules', '手数分档')}</Heading>
            </header>
            <DataGrid
              {...GRID_PROPS}
              rows={(market.lot.rules || []).map((row) => ({ id: row.key, ...row }))}
              columns={[
                { field: 'description', headerName: t('ui.market_rules.page.col_rule', '规则'), flex: 1, minWidth: 160 },
                { field: 'min_lot', headerName: t('ui.market_rules.page.min_lot', '最小交易股数'), flex: 0.55, minWidth: 148 },
                { field: 'lot_step', headerName: t('ui.market_rules.page.lot_step', '每次加几股'), flex: 0.55, minWidth: 168 },
              ]}
            />
          </Block>
        ) : null}
        <Block className="market-rules-page__card" style={{ '--mr-accent': '#c4b5fd' }} surface="none" padding="md" gap="sm">
        <header className="market-rules-page__card-head">
          <Heading level="h3" gap="none">{t('ui.market_rules.page.fees', '费用')}</Heading>
          <span className="market-rules-page__card-mark">{t('ui.market_rules.page.readonly', '只读')}</span>
        </header>
        {feeRows.length ? (
          <DataGrid
            {...GRID_PROPS}
            rows={feeRows}
            columns={[
              { field: 'description', headerName: t('ui.market_rules.page.col_rule', '规则'), flex: 1.5, minWidth: 180 },
              { field: 'side_label', headerName: t('ui.market_rules.page.col_side', '方向'), width: 80 },
              { field: 'rate_label', headerName: t('ui.market_rules.page.col_rate', '费率'), width: 96 },
              { field: 'period_label', headerName: t('ui.market_rules.page.col_period', '生效'), width: 168 },
            ]}
          />
        ) : (
          <p className="market-rules-page__empty">{t('ui.market_rules.page.fees_empty', '未声明费用。')}</p>
        )}
        </Block>
      </div>
    </Column>
  );
}

export default function MarketRulesPage() {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const [markets, setMarkets] = useState([]);
  const [active, setActive] = useState('');
  const [dataSettings, setDataSettings] = useState(null);
  const [defaultMarketId, setDefaultMarketId] = useState('');
  const [savingDefault, setSavingDefault] = useState(false);
  const [loading, setLoading] = useState(true);
  const [pageReady, setPageReady] = useState(false);
  const [loadError, setLoadError] = useState('');

  const load = useCallback(() => {
    setLoading(true);
    setLoadError('');
    Promise.all([fetchMarketRules(), fetchDataSettings()])
      .then(([rows, settings]) => {
        const ordered = sortMarkets(rows);
        const preferred = String(settings?.default_market_id || '').trim();
        setMarkets(ordered);
        setDataSettings(settings);
        setDefaultMarketId(preferred);
        setActive((prev) => prev || preferred || ordered[0]?.market_id || '');
      })
      .catch((e) => {
        setMarkets([]);
        setLoadError(e?.message || t('ui.market_rules.page.load_failed', '加载市场规则失败'));
      })
      .finally(() => {
        setLoading(false);
        setPageReady(true);
      });
  }, [t]);

  useEffect(() => {
    load();
  }, [load]);

  const replaceMarket = (next) => {
    setMarkets((rows) => rows.map((row) => (
      row.market_id === next.market_id ? next : row
    )));
  };

  const changeDefaultMarket = (event) => {
    const next = String(event.target.value || '').trim();
    if (!next || next === defaultMarketId || !dataSettings || savingDefault) return;
    const previous = defaultMarketId;
    setDefaultMarketId(next);
    setActive(next);
    setSavingDefault(true);
    saveDataSettings({
      default_start_date: dataSettings.default_start_date || '',
      default_market_id: next,
      assumed_latest_completed_trading_date: dataSettings.assumed_latest_completed_trading_date || '',
      simulation_results_max_stale_envs: dataSettings.simulation_results_max_stale_envs ?? '',
    })
      .then((saved) => {
        setDataSettings(saved);
        setDefaultMarketId(saved.default_market_id || next);
        showToast({
          status: 'success',
          content: t('ui.market_rules.page.default_saved', '已更新默认市场'),
        });
      })
      .catch((e) => {
        setDefaultMarketId(previous);
        showToast({
          status: 'error',
          content: e?.message || t('ui.market_rules.page.default_save_failed', '默认市场没有保存'),
        });
      })
      .finally(() => setSavingDefault(false));
  };

  const marketOptions = useMemo(() => markets.map((market) => ({
    value: market.market_id,
    label: market.name || market.market_id,
  })), [markets]);

  const items = useMemo(() => markets.map((market) => ({
    id: market.market_id,
    label: market.name || market.market_id,
    content: (
      <MarketPanel market={market} t={t} onSaved={replaceMarket} />
    ),
  })), [markets, t]);

  return (
    <PageLayout
      className="market-rules-page"
      localePrefix={LOCALE_PREFIX}
      breadcrumbsItems={[{
        label: t('ui.market_rules.page.breadcrumb_advanced', '高级功能'),
        to: '/advanced/tags',
      }]}
      breadcrumbsCurrent={t('ui.market_rules.page.breadcrumb_current', '市场规则')}
      bannerTitle={t('ui.market_rules.page.title', '市场规则')}
      bannerDescription={t(
        'ui.market_rules.page.description',
        '查看每个市场当前生效的涨跌幅、手数和费用。幅度与税率只读，佣金可改。',
      )}
      bannerRightSlot={(
        <Select
          className="market-rules-page__default"
          label={t('ui.market_rules.page.default_market', '默认市场')}
          labelPlacement="inline"
          value={defaultMarketId}
          onChange={changeDefaultMarket}
          options={marketOptions}
          disabled={!defaultMarketId || savingDefault}
          displayEmpty={false}
          fullWidth={false}
        />
      )}
      loading={!pageReady || loading}
      loadingMessage={t('ui.market_rules.page.loading', '正在加载市场规则…')}
    >
      {loadError ? <Message status="error">{loadError}</Message> : null}
      {items.length ? (
        <Tabs variant="top" gap="sm" items={items} value={active} onChange={setActive} />
      ) : null}
    </PageLayout>
  );
}
