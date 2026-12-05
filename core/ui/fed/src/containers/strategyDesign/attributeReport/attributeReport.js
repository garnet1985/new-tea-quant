import React, { useMemo, useState } from 'react';
import PropTypes from 'prop-types';
import {
  Accordion,
  ChartPanel,
  Loading,
  Message,
  TipLabel,
} from 'ui';
import {
  REPORT_CHART_AXIS_LABEL,
  REPORT_CHART_AXIS_LINE,
  REPORT_CHART_SPLIT_LINE,
  REPORT_CHART_TOOLTIP,
} from 'containers/strategyReport';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import './style.scss';

const LOCALE_PREFIX = 'ui.strategy.attr.';

const SECTION_ORDER = [
  'opportunity',
  'stock_distribution',
  'dispersion',
  'exit_quality',
  'after_take_profit',
  'edge',
  'profit_concentration',
  'exit_profit',
];

const SECTION_TITLE_KEYS = {
  opportunity: 'ui.strategy.attr.section.opportunity',
  stock_distribution: 'ui.strategy.attr.section.stock_distribution',
  dispersion: 'ui.strategy.attr.section.dispersion',
  exit_quality: 'ui.strategy.attr.section.exit_quality',
  after_take_profit: 'ui.strategy.attr.section.after_take_profit',
  edge: 'ui.strategy.attr.section.edge',
  profit_concentration: 'ui.strategy.attr.section.profit_concentration',
  exit_profit: 'ui.strategy.attr.section.exit_profit',
};

const SECTION_TITLE_FALLBACKS = {
  opportunity: '各个参数是如何影响回测找到的机会总数？',
  stock_distribution: '各个参数是如何影响机会在股票间的分布？',
  dispersion: '各个参数是如何影响单只票的所有机会在回测区间的分散度？',
  exit_quality: '止损与止盈的不同取值是如何影响股票亏损与盈利的比例？',
  after_take_profit: '止盈后面还有没有涨（仅当分档或动态止盈真跑过）',
  edge: '去噪后每个代表机会等权投一笔，整体能不能赚、赚得够不够？',
  profit_concentration: '利润是不是靠少数几笔 / 少数票撑起来的（是否普遍）？',
  exit_profit: '钱从止盈 / 止损 / 到期哪边来？（只描述结构）',
};

function sectionTitle(sectionKey, t) {
  const key = SECTION_TITLE_KEYS[sectionKey];
  if (!key) return sectionKey;
  return t(key, SECTION_TITLE_FALLBACKS[sectionKey] || sectionKey);
}

function asList(value) {
  return Array.isArray(value) ? value : [];
}

function nestedReport(payload) {
  const report = payload?.report;
  if (report && typeof report === 'object') {
    const inner = report.report;
    if (inner && typeof inner === 'object' && inner.sections) {
      return inner;
    }
    return report;
  }
  return {};
}

function resolveSections(payload, summary) {
  if (payload?.sections && typeof payload.sections === 'object') {
    return payload.sections;
  }
  if (summary?.sections && typeof summary.sections === 'object') {
    return summary.sections;
  }
  return {};
}

function isPortfolioReport(payload) {
  const step = String(payload?.step || payload?.layer || '').trim();
  return step === 'portfolio';
}

function isAllocationKnob(knob) {
  return String(knob || '').startsWith('portfolio.');
}

function resolveScopeNote(payload, summary, t) {
  const fromReport = String(
    payload?.scope_note || summary?.scope_note || '',
  ).trim();
  if (fromReport) return fromReport;
  const mode = String(
    payload?.analysis_mode
    || summary.analysis_mode
    || payload?.mode
    || summary.mode
    || '',
  ).trim();
  if (mode === 'cross') {
    // TODO: 全轴 cross 能展开，但报告仍按单因素讲，产品还没完成。
    return t(
      'ui.strategy.attr.scope_cross',
      '联合/交叉扫描：多个参数同时变化时的共同影响。',
    );
  }
  return t(
    'ui.strategy.attr.scope_single',
    '单因素扫描：每次只改一个参数，其余保持当前配置；看曲线与敏感度排名决定该调多少。',
  );
}

function resolveSweeps(payload, summary) {
  const sweeps = payload?.sweeps || summary?.sweeps;
  return Array.isArray(sweeps) ? sweeps : [];
}

function resolveSensitivityRank(payload, summary) {
  const rank = payload?.sensitivity_rank || summary?.sensitivity_rank;
  return Array.isArray(rank) ? rank : [];
}

function EffectConclusion({ effect, t }) {
  const label = String(effect?.knob_label || '').trim()
    || String(effect?.knob || '').split('.').pop()
    || t('ui.strategy.attr.param_fallback', '参数');
  const outcome = String(effect?.outcome_label || '').trim();
  const lines = [
    String(effect?.max_line || '').trim(),
    String(effect?.min_line || '').trim(),
    String(effect?.trend_line || '').trim(),
  ].filter(Boolean);
  if (!lines.length) return null;

  return (
    <div className="ntq-design-attr-report__effect-conclusion">
      <p className="ntq-design-attr-report__effect-name">
        {label}
        {outcome ? (
          <span className="ntq-design-attr-report__effect-outcome">
            {` · ${outcome}`}
          </span>
        ) : null}
      </p>
      <ul className="ntq-design-attr-report__list">
        {lines.map((line) => (
          <li key={line} className="ntq-design-attr-report__list-item">
            {line}
          </li>
        ))}
      </ul>
    </div>
  );
}

EffectConclusion.propTypes = {
  effect: PropTypes.object.isRequired,
  t: PropTypes.func.isRequired,
};

function EffectTable({ effect, t }) {
  const table = asList(effect?.table).filter((row) => row && typeof row === 'object');
  if (!table.length) return null;
  const knob = String(effect?.knob_label || '').trim()
    || String(effect?.knob || '').split('.').pop()
    || t('ui.strategy.attr.param_fallback', '参数');
  const outcome = String(effect?.outcome_label || effect?.outcome || '').trim()
    || t('ui.strategy.attr.outcome_fallback', '结果');

  return (
    <div className="ntq-design-attr-report__effect-table">
      <p className="ntq-design-attr-report__effect-table-title">
        {knob}
        {outcome ? ` · ${outcome}` : ''}
      </p>
      <div className="ntq-design-attr-report__table-wrap ntq-design-attr-report__table-wrap--effect">
        <table className="ntq-design-attr-report__table">
          <thead>
            <tr>
              <th>{t('ui.strategy.attr.col_when_param', '当{knob}为', { knob })}</th>
              <th>{outcome}</th>
              <th>{t('ui.strategy.attr.col_delta', '与当前策略配置的变化')}</th>
            </tr>
          </thead>
          <tbody>
            {table.map((row) => (
              <tr
                key={`${String(row.value_label)}-${String(row.metric_label)}`}
                className={row.is_baseline ? 'ntq-design-attr-report__row--baseline' : undefined}
              >
                <td>{row.value_label ?? '—'}</td>
                <td>{row.metric_label ?? '—'}</td>
                <td>{row.delta_label ?? '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

EffectTable.propTypes = {
  effect: PropTypes.object.isRequired,
  t: PropTypes.func.isRequired,
};

function DetailsBlock({ effects, t }) {
  const [open, setOpen] = useState(false);
  const usable = asList(effects).filter(
    (item) => item && typeof item === 'object' && asList(item.table).length > 0,
  );
  if (!usable.length) return null;

  return (
    <Accordion
      variant="nested"
      title={t('ui.strategy.attr.details', '具体细节')}
      expanded={open}
      onExpandedChange={setOpen}
      className="ntq-design-attr-report__details"
    >
      <div className="ntq-design-attr-report__details-body">
        {usable.map((effect) => (
          <EffectTable
            key={`${effect.knob || ''}-${effect.outcome || ''}`}
            effect={effect}
            t={t}
          />
        ))}
      </div>
    </Accordion>
  );
}

DetailsBlock.propTypes = {
  effects: PropTypes.array,
  t: PropTypes.func.isRequired,
};

function ThemeSection({ sectionKey, block, t }) {
  const [open, setOpen] = useState(true);
  const title = String(block?.question || '').trim()
    || sectionTitle(sectionKey, t)
    || sectionKey;
  const effects = asList(block?.effects).filter((item) => item && typeof item === 'object');
  const baselineFacts = asList(block?.facts)
    .map((item) => String(item || '').trim())
    .filter((line) => line && !line.includes('— 最好情况') && !line.includes('最好情况：'));
  // 有 effects 时，facts 里可能混了阶梯摘要；结论区优先展示非阶梯的基准事实
  const summaryFacts = effects.length
    ? asList(block?.facts)
      .map((item) => String(item || '').trim())
      .filter((line) => line && !line.includes('最好情况') && !line.includes('最差情况') && !line.includes('趋势：'))
    : [];
  const fallback = String(block?.conclusion || '').trim();

  return (
    <Accordion
      variant="nested"
      title={title}
      expanded={open}
      onExpandedChange={setOpen}
      className="ntq-design-attr-report__theme"
    >
      <div className="ntq-design-attr-report__theme-body">
        <div className="ntq-design-attr-report__conclusion-block">
          <p className="ntq-design-attr-report__label">
            {t('ui.strategy.attr.conclusion', '结论')}
          </p>
          {summaryFacts.length ? (
            <ul className="ntq-design-attr-report__list">
              {summaryFacts.map((line) => (
                <li key={line} className="ntq-design-attr-report__list-item">
                  {line}
                </li>
              ))}
            </ul>
          ) : null}
          {effects.length ? (
            <div className="ntq-design-attr-report__conclusion-list">
              {effects.map((effect) => (
                <EffectConclusion
                  key={`${effect.knob || ''}-${effect.outcome || ''}`}
                  effect={effect}
                  t={t}
                />
              ))}
            </div>
          ) : (!summaryFacts.length ? (
            <p className="ntq-muted">
              {fallback || baselineFacts[0] || t('ui.strategy.attr.no_conclusion', '暂无结论。')}
            </p>
          ) : null)}
        </div>
        <DetailsBlock effects={effects} t={t} />
      </div>
    </Accordion>
  );
}

ThemeSection.propTypes = {
  sectionKey: PropTypes.string.isRequired,
  block: PropTypes.object.isRequired,
  t: PropTypes.func.isRequired,
};

function displayKnobValue(value, t) {
  const text = value == null ? '' : String(value).trim();
  if (text === '未使用') return t('ui.strategy.attr.unused_display', '不使用');
  return text || '—';
}

function sweepKey(knob, outcome) {
  return `${String(knob || '')}::${String(outcome || '')}`;
}

function trendForSweep(sweep, sections, t) {
  const knob = String(sweep?.knob || '');
  const outcome = String(sweep?.primary_outcome || '');
  if (!knob || !sections || typeof sections !== 'object') return '';
  const unused = t('ui.strategy.attr.unused_display', '不使用');
  const blocks = Object.values(sections);
  for (let i = 0; i < blocks.length; i += 1) {
    const block = blocks[i];
    if (!block || typeof block !== 'object') continue;
    const hit = asList(block.effects).find((effect) => (
      String(effect?.knob || '') === knob
      && String(effect?.outcome || '') === outcome
      && String(effect?.trend_line || '').trim()
    ));
    if (hit) {
      return String(hit.trend_line).trim().split('未使用').join(unused);
    }
  }
  return '';
}

function omitSweepEffects(block, sweeps) {
  const covered = new Set(
    asList(sweeps)
      .filter((item) => item && item.knob && item.primary_outcome)
      .map((item) => sweepKey(item.knob, item.primary_outcome)),
  );
  if (!covered.size) return block;
  const effects = asList(block?.effects);
  const remaining = effects.filter(
    (effect) => !covered.has(sweepKey(effect?.knob, effect?.outcome)),
  );
  if (remaining.length === effects.length) return block;
  const facts = asList(block?.facts)
    .map((item) => String(item || '').trim())
    .filter((line) => (
      line
      && !line.includes('最好情况')
      && !line.includes('最差情况')
      && !line.includes('趋势：')
    ));
  return {
    ...block,
    effects: remaining,
    facts,
    conclusion: remaining.length ? block.conclusion : '',
  };
}

function sectionHasContent(block) {
  if (!block || typeof block !== 'object') return false;
  if (asList(block.effects).length) return true;
  if (asList(block.facts).some((item) => String(item || '').trim())) return true;
  if (String(block.conclusion || '').trim()) return true;
  if (block.baseline && typeof block.baseline === 'object' && Object.keys(block.baseline).length) {
    return true;
  }
  return false;
}

function isBestLevel(level, best) {
  if (!level || !best || typeof best !== 'object') return false;
  const levelLabel = level.value_label;
  const bestLabel = best.value_label;
  if (levelLabel != null && bestLabel != null && String(levelLabel) !== '' && String(bestLabel) !== '') {
    return String(levelLabel) === String(bestLabel);
  }
  return Object.is(level.value, best.value);
}

function levelMark(level, best) {
  if (isBestLevel(level, best)) return 'best';
  if (level?.is_baseline) return 'baseline';
  return '';
}

const SWEEP_LINE = '#93c5fd';
const SWEEP_CURRENT = '#fcd34d';
const SWEEP_BEST = '#4ade80';

function buildSweepChartOption(sweep, levels, outcome, t) {
  const metricLabel = sweep?.primary_outcome_label
    || outcome
    || t('ui.strategy.attr.metric_fallback', '指标');
  const legendCurrent = t('ui.strategy.attr.legend_current', '当前取值');
  const legendBest = t('ui.strategy.attr.legend_best', '最佳取值');
  const tagBestCurrent = t('ui.strategy.attr.tag_best_current', '（当前，最佳）');
  const tagBest = t('ui.strategy.attr.tag_best', '（最佳）');
  const tagCurrent = t('ui.strategy.attr.tag_current', '（当前）');
  const lineData = [];
  const currentData = [];
  const bestData = [];
  levels.forEach((level) => {
    const value = Number(level.metrics[outcome]);
    const mark = levelMark(level, sweep.best);
    lineData.push({ value, symbolSize: mark ? 0 : 8 });
    currentData.push(mark === 'baseline' ? value : null);
    bestData.push(mark === 'best' ? value : null);
  });

  return {
    animation: false,
    grid: { left: 48, right: 16, top: 36, bottom: 28 },
    legend: {
      top: 0,
      right: 8,
      itemWidth: 8,
      itemHeight: 8,
      icon: 'circle',
      selectedMode: false,
      textStyle: { color: 'rgba(255, 255, 255, 0.84)', fontSize: 12 },
      data: [legendCurrent, legendBest],
    },
    tooltip: {
      ...REPORT_CHART_TOOLTIP,
      trigger: 'axis',
      formatter: (params) => {
        const list = Array.isArray(params) ? params : [params];
        const point = list.find((item) => item && item.seriesType === 'line')
          || list.find((item) => item && item.value != null);
        if (!point) return '';
        const level = levels[point.dataIndex];
        if (!level) return '';
        const mark = levelMark(level, sweep.best);
        let tag = '';
        if (mark === 'best' && level.is_baseline) tag = tagBestCurrent;
        else if (mark === 'best') tag = tagBest;
        else if (mark === 'baseline') tag = tagCurrent;
        const raw = point.value && typeof point.value === 'object' ? point.value.value : point.value;
        return t(
          'ui.strategy.attr.tooltip_line',
          '{label}{tag}<br/>{metric}：{value}',
          {
            label: displayKnobValue(level.value_label, t),
            tag,
            metric: metricLabel,
            value: raw,
          },
        );
      },
    },
    xAxis: {
      type: 'category',
      data: levels.map((_, index) => String(index)),
      axisTick: { show: false },
      axisLine: REPORT_CHART_AXIS_LINE,
      axisLabel: {
        ...REPORT_CHART_AXIS_LABEL,
        formatter: (raw) => {
          const level = levels[Number(raw)];
          if (!level) return '';
          const text = displayKnobValue(level.value_label, t);
          const mark = levelMark(level, sweep.best);
          if (mark === 'best') return `{best|${text}}`;
          if (mark === 'baseline') return `{current|${text}}`;
          return text;
        },
        rich: {
          best: { color: SWEEP_BEST, fontSize: 11, fontWeight: 650 },
          current: { color: SWEEP_CURRENT, fontSize: 11, fontWeight: 650 },
        },
      },
    },
    yAxis: {
      type: 'value',
      scale: true,
      splitNumber: 3,
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: REPORT_CHART_AXIS_LABEL,
      splitLine: REPORT_CHART_SPLIT_LINE,
    },
    series: [
      {
        name: metricLabel,
        type: 'line',
        data: lineData,
        symbol: 'circle',
        showSymbol: true,
        lineStyle: { width: 2, color: SWEEP_LINE },
        itemStyle: { color: SWEEP_LINE },
        z: 2,
      },
      {
        name: legendCurrent,
        type: 'scatter',
        data: currentData,
        symbol: 'circle',
        symbolSize: 11,
        itemStyle: { color: SWEEP_CURRENT },
        z: 3,
      },
      {
        name: legendBest,
        type: 'scatter',
        data: bestData,
        symbol: 'circle',
        symbolSize: 11,
        itemStyle: { color: SWEEP_BEST },
        z: 4,
      },
    ],
  };
}

function SweepCurve({ sweep, t }) {
  const outcome = sweep?.primary_outcome || '';
  const levels = asList(sweep?.levels).filter((level) => {
    const metrics = level?.metrics && typeof level.metrics === 'object' ? level.metrics : {};
    return Number.isFinite(Number(metrics[outcome]));
  });
  if (levels.length < 2) return null;

  return (
    <ChartPanel
      option={buildSweepChartOption(sweep, levels, outcome, t)}
      height={200}
      framed={false}
    />
  );
}

SweepCurve.propTypes = {
  sweep: PropTypes.object.isRequired,
  t: PropTypes.func.isRequired,
};

function SweepPanel({ rank, sweeps, scopeNote, sections, t }) {
  const usableRank = asList(rank).filter((item) => item && typeof item === 'object');
  const usableSweeps = asList(sweeps).filter(
    (item) => item && typeof item === 'object' && asList(item.levels).length >= 2,
  );
  if (!usableRank.length && !usableSweeps.length) {
    if (!scopeNote) return null;
    return (
      <Message status="info" className="ntq-design-attr-report__scope-alert">
        {scopeNote}
      </Message>
    );
  }

  const outcomeLabel = String(
    usableSweeps.find((item) => item.primary_outcome_label)?.primary_outcome_label
    || '',
  ).trim() || t('ui.strategy.attr.primary_metric', '主指标');
  const tagBestCurrent = t('ui.strategy.attr.tag_best_current', '（当前，最佳）');
  const tagBest = t('ui.strategy.attr.tag_best', '（最佳）');
  const tagCurrent = t('ui.strategy.attr.tag_current', '（当前）');

  return (
    <div className="ntq-design-attr-report__sweeps">
      {scopeNote ? (
        <Message status="info" className="ntq-design-attr-report__scope-alert">
          {scopeNote}
        </Message>
      ) : null}
      {usableRank.length ? (
        <div>
          <TipLabel
            tip={t(
              'ui.strategy.attr.rank_tip',
              '当其余参数不变，只变动当前的参数时，「{outcome}」在不同取值间的差异，影响程度以及最优的取值。',
              { outcome: outcomeLabel },
            )}
            shine
            component="h3"
            className="ntq-design-attr-report__rank-heading-row"
            textClassName="ntq-design-attr-report__rank-heading"
          >
            {t('ui.strategy.attr.rank_heading', '敏感度排名')}
          </TipLabel>
          <div className="ntq-design-attr-report__table-wrap">
            <table className="ntq-design-attr-report__table">
              <thead>
                <tr>
                  <th>#</th>
                  <th>{t('ui.strategy.attr.col_param', '参数')}</th>
                  <th>{t('ui.strategy.attr.rank_diff', '{outcome}的差异', { outcome: outcomeLabel })}</th>
                  <th>{t('ui.strategy.attr.impact_header', '对{outcome}的影响', { outcome: outcomeLabel })}</th>
                  <th>{t('ui.strategy.attr.rank_opt', '{outcome}最优取值', { outcome: outcomeLabel })}</th>
                </tr>
              </thead>
              <tbody>
                {usableRank.map((item) => (
                  <tr key={`${item.rank}-${item.knob}`}>
                    <td>{item.rank ?? '—'}</td>
                    <td>{item.knob_label || item.knob || '—'}</td>
                    <td>{item.span_label ?? item.span ?? '—'}</td>
                    <td>{item.impact || '—'}</td>
                    <td>
                      {displayKnobValue(item.best_value_label ?? item.best_value, t)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : null}
      {usableSweeps.map((sweep, index) => {
        const outcome = sweep.primary_outcome || '';
        const levels = asList(sweep.levels);
        const knobLabel = sweep.knob_label
          || sweep.knob
          || t('ui.strategy.attr.param_fallback', '参数');
        const metricLabel = sweep.primary_outcome_label || outcome || outcomeLabel;
        const trend = trendForSweep(sweep, sections, t);
        return (
          <div key={sweep.knob || sweep.knob_label} className="ntq-design-attr-report__sweep-block">
            <TipLabel
              tip={t(
                'ui.strategy.attr.sweep_tip',
                '只改这个参数时，「{metric}」怎么变',
                { metric: metricLabel },
              )}
              shine
              component="h3"
              className="ntq-design-attr-report__sweep-head"
              textClassName="ntq-design-attr-report__sweep-title"
            >
              {t('ui.strategy.attr.param_n', '参数 {n}: {knob}', {
                n: index + 1,
                knob: knobLabel,
              })}
            </TipLabel>
            <SweepCurve sweep={sweep} t={t} />
            {trend ? (
              <p className="ntq-design-attr-report__sweep-trend">{trend}</p>
            ) : null}
            <div className="ntq-design-attr-report__table-wrap">
              <table className="ntq-design-attr-report__table">
                <thead>
                  <tr>
                    <th>{t('ui.strategy.attr.col_value', '取值')}</th>
                    <th>{metricLabel}</th>
                  </tr>
                </thead>
                <tbody>
                  {levels.map((level) => {
                    const metrics = level?.metrics && typeof level.metrics === 'object'
                      ? level.metrics
                      : {};
                    const metric = metrics[outcome];
                    const mark = levelMark(level, sweep.best);
                    let tag = '';
                    if (mark === 'best' && level.is_baseline) tag = tagBestCurrent;
                    else if (mark === 'best') tag = tagBest;
                    else if (mark === 'baseline') tag = tagCurrent;
                    return (
                      <tr
                        key={`${String(level.value_label)}-${String(metric)}`}
                        className={mark ? `ntq-design-attr-report__row--${mark}` : undefined}
                      >
                        <td>
                          {displayKnobValue(level.value_label, t)}
                          {tag}
                        </td>
                        <td>{metric == null ? '—' : String(metric)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        );
      })}
    </div>
  );
}

SweepPanel.propTypes = {
  rank: PropTypes.array,
  sweeps: PropTypes.array,
  scopeNote: PropTypes.string,
  sections: PropTypes.object,
  t: PropTypes.func.isRequired,
};

function QuestionSections({ sections, sweeps, t }) {
  const known = SECTION_ORDER
    .map((key) => ({ key, block: omitSweepEffects(sections[key], sweeps) }))
    .filter(({ key, block }) => {
      if (!block || typeof block !== 'object') return false;
      if (key === 'after_take_profit' && block.available !== true) return false;
      return sectionHasContent(block);
    });
  const extras = Object.keys(sections || {})
    .filter((key) => !SECTION_ORDER.includes(key))
    .map((key) => ({ key, block: omitSweepEffects(sections[key], sweeps) }))
    .filter(({ block }) => sectionHasContent(block));
  const ordered = [...known, ...extras];

  if (!ordered.length) return null;

  return (
    <div className="ntq-design-attr-report__sections">
      <h3 className="ntq-design-attr-report__section-title">
        {t('ui.strategy.attr.diagnosis', '层内诊断')}
      </h3>
      {ordered.map(({ key, block }) => (
        <ThemeSection key={key} sectionKey={key} block={block} t={t} />
      ))}
    </div>
  );
}

QuestionSections.propTypes = {
  sections: PropTypes.object.isRequired,
  sweeps: PropTypes.array,
  t: PropTypes.func.isRequired,
};

/**
 * 战役归因报告（只读；不做版本对比）。
 */
function StrategyDesignAttributeReport({
  payload = null,
  loading = false,
  error = '',
  busy = false,
}) {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const summary = useMemo(() => nestedReport(payload), [payload]);
  const portfolioLayer = isPortfolioReport(payload);
  const scopeNote = useMemo(() => {
    if (!portfolioLayer) return resolveScopeNote(payload, summary, t);
    const rawRank = resolveSensitivityRank(payload, summary);
    const dropped = rawRank.some((item) => item && !isAllocationKnob(item.knob));
    const portfolioScope = t(
      'ui.strategy.attr.portfolio_scope',
      '本层只归因资金分配（槽位、单票上限、分配方式）。'
      + '策略参数是否普遍能赚钱，看上一层价格报告；'
      + '这里看这些分配设置有没有让账户抓住价格层里能赚钱的机会。',
    );
    const portfolioSkipped = t(
      'ui.strategy.attr.portfolio_skipped',
      '信号、过滤、止盈止损的对照不在本层排名。',
    );
    return dropped ? `${portfolioScope}${portfolioSkipped}` : portfolioScope;
  }, [payload, portfolioLayer, summary, t]);
  const sections = useMemo(
    () => resolveSections(payload, summary),
    [payload, summary],
  );
  const sweeps = useMemo(() => {
    const rows = resolveSweeps(payload, summary);
    if (!portfolioLayer) return rows;
    return rows.filter((item) => isAllocationKnob(item?.knob));
  }, [payload, portfolioLayer, summary]);
  const rank = useMemo(() => {
    const rows = resolveSensitivityRank(payload, summary);
    if (!portfolioLayer) return rows;
    return rows.filter((item) => isAllocationKnob(item?.knob));
  }, [payload, portfolioLayer, summary]);
  const hasSections = Object.keys(sections).length > 0;
  const hasSweeps = sweeps.length > 0 || rank.length > 0;
  const upstreamBridge = String(
    payload?.upstream_bridge || summary?.upstream_bridge || '',
  ).trim();

  if (loading) {
    return (
      <div className="ntq-design-attr-report ntq-design-attr-report--center">
        <Loading
          variant="inline"
          message={t('ui.strategy.attr.loading', '正在读取归因报告…')}
        />
      </div>
    );
  }

  if (error) {
    return (
      <Message status="error" className="ntq-design-attr-report__alert">
        {error}
      </Message>
    );
  }

  if (!payload) {
    return (
      <div className="ntq-design-attr-report ntq-design-attr-report--empty">
        <p className="ntq-muted">
          {busy
            ? t('ui.strategy.attr.empty_busy', '归因进行中，完成后会显示在这里。')
            : t(
              'ui.strategy.attr.empty_idle',
              '尚未运行归因。配置 attribution.py 后，点击上方「开始归因」。',
            )}
        </p>
      </div>
    );
  }

  return (
    <div className="ntq-design-attr-report">
      {upstreamBridge ? (
        <Message status="info" className="ntq-design-attr-report__scope-alert">
          {upstreamBridge}
        </Message>
      ) : null}
      {hasSweeps || (portfolioLayer && scopeNote) ? (
        <SweepPanel
          rank={rank}
          sweeps={sweeps}
          scopeNote={scopeNote}
          sections={sections}
          t={t}
        />
      ) : null}
      {hasSections ? (
        <QuestionSections sections={sections} sweeps={sweeps} t={t} />
      ) : null}
      {!hasSweeps && !hasSections ? (
        <p className="ntq-muted">
          {t(
            'ui.strategy.attr.no_summary',
            '已有归因产物，但没有可展示的摘要字段。重新跑一遍归因后会按扫描与主题展示。',
          )}
        </p>
      ) : null}
    </div>
  );
}

StrategyDesignAttributeReport.propTypes = {
  payload: PropTypes.object,
  loading: PropTypes.bool,
  error: PropTypes.string,
  busy: PropTypes.bool,
};

export default StrategyDesignAttributeReport;
