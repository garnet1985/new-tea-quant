import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Block,
  Button,
  Column,
  DefinitionList,
  Dialog,
  Heading,
  Loading,
} from 'ui';
import { fetchDashboardFinance } from 'api/dashboardApi';
import { formatCalendarDate } from 'service/format/formatDateTime';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import './dashboardPage.scss';

const HEADLINE_KEYS = ['eps', 'roe', 'netprofit_yoy', 'debt_to_assets'];

const LEFT_GROUPS = ['per_share', 'profitability', 'growth'];
const RIGHT_GROUPS = ['earnings', 'leverage'];

const GROUP_LABELS = {
  per_share: ['ui.dashboard.finance.group_per_share', '每股'],
  profitability: ['ui.dashboard.finance.group_profitability', '盈利'],
  growth: ['ui.dashboard.finance.group_growth', '成长'],
  earnings: ['ui.dashboard.finance.group_earnings', '利润与现金流'],
  leverage: ['ui.dashboard.finance.group_leverage', '偿债与杠杆'],
};

const GROUP_ACCENTS = {
  summary: '#fb923c',
  per_share: '#22d3ee',
  profitability: '#f472b6',
  growth: '#c4b5fd',
  earnings: '#34d399',
  leverage: '#fbbf24',
};

function asNumber(raw) {
  if (raw == null || raw === '') return null;
  const value = Number(raw);
  return Number.isFinite(value) ? value : null;
}

function formatValue(value, unit, t) {
  if (value == null) return '—';
  if (unit === 'pct') return `${value.toFixed(2)}%`;
  if (unit === 'per_share' || unit === 'ratio') return value.toFixed(2);
  if (unit === 'money') {
    const abs = Math.abs(value);
    if (abs >= 1e8) {
      return `${(value / 1e8).toFixed(2)} ${t('ui.dashboard.finance.yi', '亿')}`;
    }
    if (abs >= 1e4) {
      return `${(value / 1e4).toFixed(2)} ${t('ui.dashboard.finance.wan', '万')}`;
    }
    return value.toFixed(2);
  }
  return String(value);
}

function formatDelta(delta, unit, t) {
  if (delta == null) return '—';
  const prefix = delta > 0 ? '+' : '';
  if (unit === 'pct') return `${prefix}${delta.toFixed(2)}`;
  return `${prefix}${formatValue(delta, unit, t)}`;
}

function formatChangePct(current, pinned) {
  if (current == null || pinned == null || pinned === 0) return '—';
  const pct = ((current - pinned) / Math.abs(pinned)) * 100;
  const prefix = pct > 0 ? '+' : '';
  return `${prefix}${pct.toFixed(2)}%`;
}

function changeTone(delta) {
  if (delta == null || delta === 0) return '';
  return delta > 0 ? 'is-up' : 'is-down';
}

function changeMark(delta, t) {
  if (delta == null) return '—';
  if (delta > 0) return t('ui.dashboard.finance.up', '涨');
  if (delta < 0) return t('ui.dashboard.finance.down', '跌');
  return t('ui.dashboard.finance.flat', '平');
}

function parseQuarter(raw) {
  const match = String(raw || '').trim().match(/^(\d{4})Q([1-4])$/i);
  if (!match) return null;
  return { year: match[1], n: match[2] };
}

function formatQuarter(raw, t) {
  const parsed = parseQuarter(raw);
  if (!parsed) return String(raw || '').trim() || '—';
  return t('ui.dashboard.finance.quarter_label', '{year}年第{n}季度', parsed);
}

function metricValue(row, comparing, t) {
  const main = formatValue(row.value, row.unit, t);
  if (!comparing) return main;
  return (
    <span className="ntq-dashboard-finance-value">
      <span>{main}</span>
      <span className={`ntq-dashboard-finance-hint ${row.tone}`.trim()}>
        {formatDelta(row.delta, row.unit, t)}
        {' · '}
        {row.changePct}
        {' · '}
        {row.mark}
      </span>
    </span>
  );
}

function FinanceTiles({ items }) {
  return (
    <div className="ntq-dashboard-finance-tiles">
      {items.map((row) => (
        <div key={row.key} className="ntq-dashboard-finance-tile">
          <span className="ntq-dashboard-finance-tile__label">{row.label}</span>
          <span className="ntq-dashboard-finance-tile__value">
            {row.value == null || row.value === false ? '—' : row.value}
          </span>
        </div>
      ))}
    </div>
  );
}

function FinanceCard({ accent, title, mark, items, tiles = false }) {
  return (
    <Block
      className="ntq-dashboard-finance-card"
      style={{ '--fin-accent': accent }}
      surface="none"
      padding="md"
      gap="sm"
    >
      <header className="ntq-dashboard-finance-card__head">
        <Heading level="h3" gap="none">{title}</Heading>
        {mark ? <span className="ntq-dashboard-finance-card__mark">{mark}</span> : null}
      </header>
      {tiles ? <FinanceTiles items={items} /> : <DefinitionList items={items} />}
    </Block>
  );
}

function DashboardFinanceDialog({ open, stock, onClose }) {
  const { t } = useLocaleMessages('ui.dashboard.');
  const [payload, setPayload] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [index, setIndex] = useState(0);
  const [pinnedQuarter, setPinnedQuarter] = useState('');

  const stockId = stock?.id || '';
  const stockName = stock?.name || stockId;
  const reports = useMemo(
    () => (Array.isArray(payload?.reports) ? payload.reports : []),
    [payload],
  );
  const fields = useMemo(
    () => (Array.isArray(payload?.fields) ? payload.fields : []),
    [payload],
  );
  const current = reports[index] || null;
  const pinned = reports.find((row) => row.quarter === pinnedQuarter) || null;
  const pinnedHere = Boolean(pinned && current && pinned.quarter === current.quarter);
  const comparing = Boolean(pinned && current && pinned.quarter !== current.quarter);

  useEffect(() => {
    if (!open) return;
    setPayload(null);
    setError('');
    setIndex(0);
    setPinnedQuarter('');
  }, [open, stockId]);

  const load = useCallback(async () => {
    if (!open || !stockId) return;
    setLoading(true);
    setError('');
    try {
      const next = await fetchDashboardFinance(stockId);
      const nextReports = Array.isArray(next.reports) ? next.reports : [];
      setPayload(next);
      setIndex(Math.max(0, nextReports.length - 1));
    } catch (err) {
      setPayload(null);
      setError(err?.message || t('ui.dashboard.finance.load_failed', '加载财报失败'));
    } finally {
      setLoading(false);
    }
  }, [open, stockId, t]);

  useEffect(() => {
    load();
  }, [load]);

  const go = useCallback((step) => {
    setIndex((currentIndex) => {
      const next = currentIndex + step;
      if (next < 0 || next >= reports.length) return currentIndex;
      return next;
    });
  }, [reports.length]);

  useEffect(() => {
    if (!open) return undefined;
    const onKey = (event) => {
      if (event.key === 'ArrowLeft') go(-1);
      if (event.key === 'ArrowRight') go(1);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, go]);

  const rows = useMemo(() => fields.map((field) => {
    const value = asNumber(current?.values?.[field.key]);
    const pinValue = asNumber(pinned?.values?.[field.key]);
    const delta = comparing && value != null && pinValue != null ? value - pinValue : null;
    return {
      key: field.key,
      label: field.label,
      unit: field.unit,
      group: field.group || 'other',
      value,
      delta,
      changePct: comparing ? formatChangePct(value, pinValue) : '',
      tone: changeTone(delta),
      mark: comparing ? changeMark(delta, t) : '',
    };
  }), [fields, current, pinned, comparing, t]);

  const rowsByKey = useMemo(() => {
    const map = {};
    rows.forEach((row) => {
      map[row.key] = row;
    });
    return map;
  }, [rows]);

  const grouped = useMemo(() => {
    const map = {};
    rows.forEach((row) => {
      if (!map[row.group]) map[row.group] = [];
      map[row.group].push(row);
    });
    return map;
  }, [rows]);

  const togglePin = () => {
    if (!current) return;
    setPinnedQuarter((prev) => (prev === current.quarter ? '' : current.quarter));
  };

  const renderGroup = (group) => {
    const items = grouped[group] || [];
    if (!items.length) return null;
    const [labelKey, fallback] = GROUP_LABELS[group] || ['', group];
    return (
      <FinanceCard
        key={group}
        accent={GROUP_ACCENTS[group] || '#22d3ee'}
        title={t(labelKey, fallback)}
        mark={String(items.length)}
        items={items.map((row) => ({
          key: row.key,
          label: row.label,
          value: metricValue(row, comparing, t),
        }))}
      />
    );
  };

  const currentPeriod = formatQuarter(current?.quarter, t);
  const pinnedPeriod = pinned ? formatQuarter(pinned.quarter, t) : '';
  const summaryTitle = pinned
    ? t(
      'ui.dashboard.finance.summary_compare',
      '{period}摘要（对比版本 {compare}）',
      { period: currentPeriod, compare: pinnedPeriod },
    )
    : t('ui.dashboard.finance.summary_title', '{period}摘要', { period: currentPeriod });

  const summaryItems = [
    {
      key: 'ann',
      label: t('ui.dashboard.finance.ann_date', '披露'),
      value: formatCalendarDate(current?.annDate) || '—',
    },
    ...HEADLINE_KEYS.map((key) => {
      const row = rowsByKey[key];
      if (!row) return null;
      return {
        key,
        label: row.label,
        value: metricValue(row, comparing, t),
      };
    }),
  ].filter(Boolean);

  return (
    <Dialog
      open={Boolean(open && stock)}
      onClose={onClose}
      fullScreen
      className="ntq-dashboard-finance-dialog"
      title={(
        <span className="ntq-dashboard-chart-title">
          <span>
            {stockId}
            {stockName && stockName !== stockId ? ` · ${stockName}` : ''}
          </span>
          <Button
            variant="ghost"
            icon="close"
            aria-label={t('ui.dashboard.chart.close', '关闭')}
            onClick={onClose}
          />
        </span>
      )}
    >
      {loading ? (
        <Loading variant="inline" message={t('ui.dashboard.finance.loading', '正在加载财报…')} />
      ) : null}
      {error ? <p className="ntq-dashboard-chart-error">{error}</p> : null}
      {!loading && !error && !reports.length ? (
        <p className="ntq-muted">{t('ui.dashboard.finance.empty', '暂无财报数据')}</p>
      ) : null}
      {current ? (
        <div className="ntq-dashboard-finance-board">
          <div className="ntq-dashboard-finance-toolbar">
            <div className="ntq-dashboard-finance-period">
              <strong>{currentPeriod}</strong>
              <span className="ntq-muted">
                {t('ui.dashboard.finance.ann_date', '披露')}
                {' '}
                {formatCalendarDate(current.annDate) || '—'}
                {' · '}
                {t('ui.dashboard.finance.period_index', '{n} / {total}', {
                  n: index + 1,
                  total: reports.length,
                })}
              </span>
            </div>
            <Button
              variant={pinnedHere ? 'attention' : 'glass'}
              icon={pinnedHere ? 'pinFilled' : 'pin'}
              onClick={togglePin}
            >
              {pinnedHere
                ? t('ui.dashboard.finance.unpin', '取消对比基准')
                : t('ui.dashboard.finance.pin', '作为对比基准')}
            </Button>
            <div className="ntq-dashboard-finance-nav">
              <Button
                className="ntq-dashboard-finance-prev"
                variant="glass"
                icon="chevronRight"
                disabled={index <= 0}
                onClick={() => go(-1)}
              >
                {t('ui.dashboard.finance.prev', '上一期')}
              </Button>
              <Button
                variant="glass"
                icon="chevronRight"
                iconPlacement="end"
                disabled={index >= reports.length - 1}
                onClick={() => go(1)}
              >
                {t('ui.dashboard.finance.next', '下一期')}
              </Button>
            </div>
          </div>
          <FinanceCard
            accent={GROUP_ACCENTS.summary}
            title={summaryTitle}
            items={summaryItems}
            tiles
          />
          <Column variant="halves" gap="md" align="start">
            <div className="ntq-dashboard-finance-column">
              {LEFT_GROUPS.map(renderGroup)}
            </div>
            <div className="ntq-dashboard-finance-column">
              {RIGHT_GROUPS.map(renderGroup)}
            </div>
          </Column>
        </div>
      ) : null}
    </Dialog>
  );
}

export default DashboardFinanceDialog;
