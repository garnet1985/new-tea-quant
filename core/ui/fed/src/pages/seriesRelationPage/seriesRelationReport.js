import React, { useMemo } from 'react';
import PropTypes from 'prop-types';
import { ChartPanel, Heading, HelpTooltip, Tag } from 'ui';
import {
  getFillLabel,
  getNormalizeLabel,
  previewWho,
} from './seriesRelationConstants';

function fmtNum(v, digits = 2) {
  if (v == null || v === '') return '—';
  const n = Number(v);
  if (!Number.isFinite(n)) return String(v);
  return n.toFixed(digits);
}

function corrCellStyle(r) {
  if (r == null || !Number.isFinite(Number(r))) {
    return { background: 'rgba(255,255,255,0.04)', color: 'rgba(255,255,255,0.4)' };
  }
  const v = Number(r);
  const a = Math.min(1, Math.abs(v));
  if (v >= 0) {
    return {
      background: `rgba(34, 197, 94, ${0.12 + a * 0.55})`,
      color: a > 0.45 ? 'rgba(255,255,255,0.92)' : 'rgba(187, 247, 208, 0.95)',
    };
  }
  return {
    background: `rgba(239, 68, 68, ${0.12 + a * 0.55})`,
    color: a > 0.45 ? 'rgba(255,255,255,0.92)' : 'rgba(254, 202, 202, 0.95)',
  };
}

function stabilityMeta(rolling, t) {
  const tag = String(rolling?.stability || '');
  if (tag === 'stable') {
    return {
      label: t('ui.series_relation.report.stability_stable', '稳定'),
      tone: 'stable',
      status: 'success',
    };
  }
  if (tag === 'mostly_stable') {
    return {
      label: t('ui.series_relation.report.stability_mostly_stable', '基本稳'),
      tone: 'mostly',
      status: 'warning',
    };
  }
  if (tag === 'unstable') {
    return {
      label: t('ui.series_relation.report.stability_unstable', '不稳'),
      tone: 'unstable',
      status: 'error',
    };
  }
  return {
    label: t('ui.series_relation.report.stability_unknown', '待判'),
    tone: 'unknown',
    status: 'neutral',
  };
}

function pairHeadline(row, t) {
  const p = row?.pearson;
  const rel = String(row?.relation || '');
  if (p == null || !Number.isFinite(Number(p))) {
    return {
      text: t('ui.series_relation.report.pair_insufficient', '样本不足'),
      tone: 'muted',
    };
  }
  const num = fmtNum(p, 2);
  if (rel === 'positive' || (rel !== 'negative' && Number(p) > 0.15)) {
    return {
      text: t('ui.series_relation.report.pair_same_dir', '{num} 同向', { num }),
      tone: 'pos',
    };
  }
  if (rel === 'negative' || Number(p) < -0.15) {
    return {
      text: t('ui.series_relation.report.pair_opp_dir', '{num} 反向', { num }),
      tone: 'neg',
    };
  }
  return {
    text: t('ui.series_relation.report.pair_weak', '{num} 偏弱', { num }),
    tone: 'muted',
  };
}

function pairBlurb(row, t) {
  const core = row?.core && typeof row.core === 'object' ? row.core : {};
  const rolling = row?.supplement?.rolling;
  const stab = stabilityMeta(rolling, t);
  const rel = String(row?.relation || '');
  const weaker = rolling
    && Number.isFinite(Number(rolling.mean))
    && Number.isFinite(Number(rolling.recent))
    && Math.abs(Number(rolling.recent)) + 0.08 < Math.abs(Number(rolling.mean));

  if (rel === 'positive') {
    return weaker
      ? t('ui.series_relation.report.blurb_positive_weaker', '多数时候同涨同跌，最近同步性略弱。')
      : t('ui.series_relation.report.blurb_positive', '多数时候同涨同跌，走势较合拍。');
  }
  if (rel === 'negative') {
    if (stab.tone === 'unstable') {
      return t('ui.series_relation.report.blurb_negative_unstable', '整体反向强，但滚动窗口里时有时无。');
    }
    return t('ui.series_relation.report.blurb_negative', '一个涨时另一个常跌，偶尔方向对调。');
  }
  const text = String(core.relation_text || '').trim();
  if (text.length > 48) return `${text.slice(0, 48)}…`;
  return text || t('ui.series_relation.report.blurb_weak', '关系偏弱或不稳定，结论请谨慎。');
}

function buildCorrMatrix(series, pairwise) {
  const ids = series.map((s) => String(s.id || ''));
  const labels = series.map((s) => String(s.label || s.id || '?'));
  const map = new Map();
  pairwise.forEach((row) => {
    const a = String(row.a || '');
    const b = String(row.b || '');
    if (!a || !b) return;
    map.set(`${a}|${b}`, row.pearson);
    map.set(`${b}|${a}`, row.pearson);
  });
  const cells = ids.map((idI, i) => ids.map((idJ, j) => {
    if (i === j) return 1;
    const v = map.get(`${idI}|${idJ}`);
    return v == null ? null : Number(v);
  }));
  return { labels, cells };
}

function RelationMatrix({ series, pairwise, t }) {
  const { labels, cells } = useMemo(
    () => buildCorrMatrix(series, pairwise),
    [series, pairwise],
  );
  if (!labels.length) return null;
  return (
    <div className="ntq-srel-matrix">
      <div
        className="ntq-srel-matrix__grid"
        style={{
          gridTemplateColumns: `minmax(88px, max-content) repeat(${labels.length}, minmax(88px, 1fr))`,
        }}
      >
        <div className="ntq-srel-matrix__corner" />
        {labels.map((lab) => (
          <div key={`h-${lab}`} className="ntq-srel-matrix__head" title={lab}>
            {lab}
          </div>
        ))}
        {labels.map((rowLab, i) => (
          <React.Fragment key={`r-${rowLab}-${i}`}>
            <div className="ntq-srel-matrix__row-label" title={rowLab}>{rowLab}</div>
            {cells[i].map((v, j) => (
              <div
                key={`c-${i}-${j}`}
                className="ntq-srel-matrix__cell"
                style={corrCellStyle(v)}
                title={`${labels[i]} vs ${labels[j]}: ${fmtNum(v, 3)}`}
              >
                {v == null ? '—' : fmtNum(v, 2)}
              </div>
            ))}
          </React.Fragment>
        ))}
      </div>
      <p className="ntq-muted ntq-srel-matrix__legend">
        {t('ui.series_relation.report.matrix_legend', '红 = 反向 · 绿 = 同向 · 色深 = 关系强（Pearson）')}
      </p>
    </div>
  );
}

RelationMatrix.propTypes = {
  series: PropTypes.arrayOf(PropTypes.object).isRequired,
  pairwise: PropTypes.arrayOf(PropTypes.object).isRequired,
  t: PropTypes.func.isRequired,
};

function PairCard({ row, t }) {
  const rolling = row?.supplement?.rolling;
  const stab = stabilityMeta(rolling, t);
  const headline = pairHeadline(row, t);
  const left = row.label_a || row.a || '?';
  const right = row.label_b || row.b || '?';
  const lag = row.best_lag_days;
  return (
    <article className="ntq-srel-pair-card">
      <header className="ntq-srel-pair-card__head">
        <h4 className="ntq-srel-pair-card__title">
          {left} vs {right}
        </h4>
        <Tag
          status={stab.status}
          variant={stab.tone === 'unknown' ? 'outline' : 'solid'}
        >
          {stab.label}
        </Tag>
      </header>
      <p className={`ntq-srel-pair-card__headline ntq-srel-pair-card__headline--${headline.tone}`}>
        {headline.text}
      </p>
      <div className="ntq-srel-pair-card__metrics">
        <span>
          {t('ui.series_relation.report.pair_lag', '滞后 {lag}', {
            lag: lag == null ? '—' : t('ui.series_relation.report.pair_lag_days', '{lag} 日', { lag }),
          })}
        </span>
        <span>
          {t('ui.series_relation.report.pair_beta', 'β {num}', { num: fmtNum(row.beta_b_on_a, 1) })}
        </span>
        <span>
          {t('ui.series_relation.report.pair_r2', 'R² {num}', { num: fmtNum(row.scale_r2, 2) })}
        </span>
      </div>
      <p className="ntq-muted ntq-srel-pair-card__blurb">{pairBlurb(row, t)}</p>
    </article>
  );
}

PairCard.propTypes = {
  row: PropTypes.object.isRequired,
  t: PropTypes.func.isRequired,
};

function SeriesRelationReport({
  results = null,
  chartOption = null,
  strategyOptions = [],
  dataKeyOptions = [],
  t,
}) {
  const chartSectionTip = (
    <div className="ntq-srel-help-tip">
      <p>{t('ui.series_relation.report.chart_help_1', '把各条曲线按同一套归一方式放在同一尺度上，方便直接对比涨跌节奏是否合拍。')}</p>
      <p>{t('ui.series_relation.report.chart_help_2', '点图例可隐藏或重新显示某条曲线，便于只看你关心的那几条。')}</p>
    </div>
  );

  const matrixSectionTip = (
    <div className="ntq-srel-help-tip">
      <p>{t('ui.series_relation.report.matrix_help_1', '矩阵里是两两皮尔逊相关系数：越接近 1 越同涨同跌；越接近 -1 越反向；接近 0 则几乎没有线性关系。')}</p>
      <p>
        {t(
          'ui.series_relation.report.matrix_help_2',
          '若形状很像却一前一后，相关仍可能偏高，但会有领先 / 滞后；具体看下方「两两结论」里的滞后天数——正值大致表示后者晚于前者，负值则相反。',
        )}
      </p>
    </div>
  );

  if (!results?.has_results) {
    return (
      <p className="ntq-muted">
        {t('ui.series_relation.report.empty', '运行后将在此展示结构化报告。')}
      </p>
    );
  }

  const meta = results.meta && typeof results.meta === 'object' ? results.meta : {};
  const summary = results.summary && typeof results.summary === 'object' ? results.summary : {};
  const series = Array.isArray(meta.series) ? meta.series : [];
  const pairwise = Array.isArray(summary.pairwise) ? summary.pairwise : [];
  const dateMin = series.reduce((acc, s) => {
    const d = String(s.date_min || '');
    if (!d) return acc;
    return !acc || d < acc ? d : acc;
  }, '');
  const dateMax = series.reduce((acc, s) => {
    const d = String(s.date_max || '');
    if (!d) return acc;
    return !acc || d > acc ? d : acc;
  }, '');

  return (
    <div className="ntq-srel-showcase">
      <div className="ntq-srel-showcase__head">
        <div>
          <p className="ntq-srel-showcase__eyebrow">
            {t('ui.series_relation.report.eyebrow', '走势关联')}
          </p>
          <Heading level="h3" gap="none" className="ntq-srel-showcase__title">
            {meta.key || results.key || '—'}
          </Heading>
        </div>
        <div className="ntq-srel-showcase__tags">
          <Tag status="neutral" variant="outline">
            {t('ui.series_relation.report.series_count', '{n} 条', {
              n: summary.series_count ?? series.length ?? '—',
            })}
          </Tag>
          <Tag status="neutral" variant="outline">
            {t('ui.series_relation.report.trading_days', '{n} 交易日', {
              n: summary.calendar_len ?? '—',
            })}
          </Tag>
          <Tag status="info" variant="outline">
            {getNormalizeLabel(meta.normalize, t)} · {getFillLabel(meta.fill, t)}
          </Tag>
        </div>
      </div>

      {series.length ? (
        <section className="ntq-srel-showcase__section">
          <Heading level="h4" gap="none">
            {t('ui.series_relation.report.participants', '参与者')}
          </Heading>
          <div className="ntq-srel-participant-grid">
            {series.map((item) => (
              <div key={String(item.id)} className="ntq-srel-participant">
                <div className="ntq-srel-participant__label">
                  {item.label || item.id}
                </div>
                <div className="ntq-muted ntq-srel-participant__who">
                  {previewWho(item, strategyOptions, dataKeyOptions, t)}
                </div>
              </div>
            ))}
          </div>
        </section>
      ) : null}

      <section className="ntq-srel-showcase__section">
        <div className="ntq-srel-showcase__section-head">
          <div className="ntq-srel-showcase__title-row">
            <Heading level="h4" gap="none">
              {t('ui.series_relation.report.chart_title', '归一化走势')}
            </Heading>
            <HelpTooltip
              title={chartSectionTip}
              ariaLabel={t('ui.series_relation.report.chart_help_aria', '归一化走势说明')}
            />
          </div>
          <p className="ntq-muted">
            {dateMin && dateMax
              ? t('ui.series_relation.report.chart_subtitle_range', '{min} – {max}', {
                min: dateMin,
                max: dateMax,
              })
              : t('ui.series_relation.report.chart_subtitle_fallback', '按上方归一方式处理后的曲线')}
          </p>
        </div>
        {chartOption ? (
          <ChartPanel
            title={t('ui.series_relation.report.chart_panel_title', '标准化 / 归一化值')}
            tip={t('ui.series_relation.report.chart_panel_tip', '纵轴含义随全局归一方式（如标准化 zscore）变化')}
            option={chartOption}
            height={340}
            framed={false}
          />
        ) : (
          <p className="ntq-muted">
            {t('ui.series_relation.report.chart_no_data', '暂无曲线数据')}
          </p>
        )}
      </section>

      <section className="ntq-srel-showcase__section">
        <div className="ntq-srel-showcase__section-head">
          <div className="ntq-srel-showcase__title-row">
            <Heading level="h4" gap="none">
              {t('ui.series_relation.report.matrix_title', '关系矩阵')}
            </Heading>
            <HelpTooltip
              title={matrixSectionTip}
              ariaLabel={t('ui.series_relation.report.matrix_help_aria', '关系矩阵说明')}
            />
          </div>
          <p className="ntq-muted">
            {t('ui.series_relation.report.matrix_subtitle', '皮尔逊相关 (Pearson)')}
          </p>
        </div>
        {pairwise.length ? (
          <RelationMatrix series={series} pairwise={pairwise} t={t} />
        ) : (
          <p className="ntq-muted">
            {t('ui.series_relation.report.matrix_empty', '未做两两分析（未开启分析报告，或系列不足）。')}
          </p>
        )}
      </section>

      <section className="ntq-srel-showcase__section">
        <Heading level="h4" gap="none">
          {t('ui.series_relation.report.pairs_title', '两两结论')}
        </Heading>
        {pairwise.length ? (
          <div className="ntq-srel-pair-grid">
            {pairwise.map((row, index) => (
              <PairCard key={`${row.a}-${row.b}-${index}`} row={row} t={t} />
            ))}
          </div>
        ) : (
          <p className="ntq-muted">
            {t('ui.series_relation.report.pairs_empty', '无配对结论')}
          </p>
        )}
      </section>
    </div>
  );
}

SeriesRelationReport.propTypes = {
  results: PropTypes.object,
  chartOption: PropTypes.object,
  strategyOptions: PropTypes.arrayOf(PropTypes.object),
  dataKeyOptions: PropTypes.arrayOf(PropTypes.object),
  t: PropTypes.func.isRequired,
};

export default SeriesRelationReport;
