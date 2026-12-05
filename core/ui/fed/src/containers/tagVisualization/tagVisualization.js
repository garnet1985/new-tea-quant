import React, { useEffect, useMemo, useState } from 'react';
import {
  Button,
  ChartPanel,
  DataGrid,
  Dialog,
  Heading,
  Loading,
  Message,
  SearchField,
  Section,
  Tag,
} from 'ui';
import { fetchTagVisualization } from 'api/tagApi';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import {
  buildTagGanttOption,
  countEntitiesByValue,
  formatVizDate,
  snapshotBoardCards,
  tagValueColor,
} from './tagVisualization.service';
import './style.scss';

const LOCALE_PREFIX = 'ui.tag.';

function buildEntityColumns(t) {
  return [
    {
      field: 'entity',
      headerName: t('ui.tag.viz.col_entity', '实体'),
      flex: 1,
      minWidth: 180,
      valueGetter: (params) => {
        const name = params.row.entity_name || '';
        const code = params.row.entity_id || '';
        return name && code && name !== code ? `${name} ${code}` : (name || code);
      },
      renderCell: (params) => {
        const name = params.row.entity_name || '';
        const code = params.row.entity_id || '';
        if (!code || name === code) {
          return <span className="tag-viz-dialog__cell-primary">{name || code}</span>;
        }
        return (
          <span className="tag-viz-dialog__heading">
            <span className="tag-viz-dialog__cell-primary">{name}</span>
            <span className="ntq-muted">{code}</span>
          </span>
        );
      },
    },
    {
      field: 'tag_label',
      headerName: t('ui.tag.viz.col_current_tag', '当前标签'),
      flex: 0.8,
      minWidth: 140,
      valueGetter: (params) => params.row.tag_label || params.row.value_label || '',
      renderCell: (params) => {
        const tag = params.row.tag_label || params.row.value_label || '';
        const detail = params.row.value_detail || '';
        if (!detail || detail === tag) {
          return <span className="tag-viz-dialog__cell-primary">{tag}</span>;
        }
        return (
          <span className="tag-viz-dialog__heading">
            <span className="tag-viz-dialog__cell-primary">{tag}</span>
            <span className="ntq-muted">{detail}</span>
          </span>
        );
      },
    },
    {
      field: 'as_of',
      headerName: t('ui.tag.viz.col_last_change', '最近变化日'),
      width: 130,
      valueFormatter: (params) => formatVizDate(params.value) || '—',
    },
  ];
}

function buildCategoryColumns(t) {
  return [
    { field: 'name', headerName: t('ui.tag.viz.col_category', '类别'), flex: 0.6, minWidth: 120 },
    {
      field: 'count',
      headerName: t('ui.tag.viz.col_count', '数量'),
      width: 90,
      valueFormatter: (params) => (params.value == null ? '—' : params.value),
    },
    { field: 'detail', headerName: t('ui.tag.viz.col_detail', '说明'), flex: 1, minWidth: 160 },
    { field: 'samples', headerName: t('ui.tag.viz.col_samples', '样例'), flex: 0.8, minWidth: 140 },
  ];
}

function buildFieldColumns(t) {
  return [
    { field: 'name', headerName: t('ui.tag.viz.col_field', '字段'), flex: 0.6, minWidth: 140 },
    { field: 'value', headerName: t('ui.tag.viz.col_value', '值'), flex: 1, minWidth: 180 },
  ];
}

function routeNote(route, drilled, t) {
  if (route === 'non_time_series') {
    return t('ui.tag.viz.note_non_ts', '当前快照，没有时间轴。');
  }
  if (route === 'per_entity' && !drilled) {
    return t('ui.tag.viz.note_per_entity', '点一行查看该实体各标签随时间的变化。');
  }
  return t(
    'ui.tag.viz.note_gantt',
    '纵轴是标签，横轴是时间。悬停可以看到取值。一段接到下一次变化，最后一段会延伸到当前计算截止日期。',
  );
}

function routeSubtitle(route, drilledLabel, t) {
  if (route === 'global') return t('ui.tag.viz.subtitle_global', '时序 · 全局');
  if (route === 'non_time_series') return t('ui.tag.viz.subtitle_non_ts', '非时序');
  if (route === 'per_entity') {
    return drilledLabel
      ? t('ui.tag.viz.subtitle_per_entity_drilled', '时序 · {label}', { label: drilledLabel })
      : t('ui.tag.viz.subtitle_per_entity', '时序 · 按实体');
  }
  return '';
}

function shareLabel(count, total) {
  if (!total) return '0%';
  const pct = (count / total) * 100;
  return pct >= 10 ? `${Math.round(pct)}%` : `${pct.toFixed(1)}%`;
}

function SnapshotBoard({ board, t }) {
  const unit = t('ui.tag.viz.unit_count', '只');
  return (
    <Section className="tag-viz-dialog__board" gap="md">
      <div className="tag-viz-dialog__board-meta">
        <span className="tag-viz-dialog__board-total">{board.total}</span>
        <span>{unit}</span>
        {board.asOf ? (
          <span>
            {t('ui.tag.viz.as_of', '截至 {date}', { date: formatVizDate(board.asOf) })}
          </span>
        ) : null}
      </div>
      <div className="tag-viz-dialog__share">
        {board.cards.map((card) => (
          <div
            key={card.key || card.name}
            className="tag-viz-dialog__share-seg"
            style={{ flexGrow: Math.max(card.count, 0.35), '--tag-accent': tagValueColor(card.name) }}
            title={t('ui.tag.viz.share_title', '{name} {count}只', {
              name: card.name,
              count: card.count,
            })}
          >
            <span>{card.name}</span>
          </div>
        ))}
      </div>
      <div className="tag-viz-dialog__cards">
        {board.cards.map((card) => (
          <article
            key={card.key || card.name}
            className="tag-viz-dialog__card"
            style={{ '--tag-accent': tagValueColor(card.name) }}
          >
            <header className="tag-viz-dialog__card-head">
              <span className="tag-viz-dialog__card-name">{card.name}</span>
              <span className="tag-viz-dialog__card-share">{shareLabel(card.count, board.total)}</span>
            </header>
            <div className="tag-viz-dialog__card-count">
              {card.count}
              <span>{unit}</span>
            </div>
            {card.provinces.length ? (
              <div className="tag-viz-dialog__pills">
                {card.provinces.map((name) => (
                  <Tag key={name} status="neutral" variant="solid">
                    {name}
                  </Tag>
                ))}
              </div>
            ) : null}
            {card.samples.length ? (
              <p className="tag-viz-dialog__samples">
                <span>{t('ui.tag.viz.samples', '样例')}</span>
                {card.samples.join('  ')}
              </p>
            ) : null}
            {card.unmapped ? (
              <p className="tag-viz-dialog__unmapped">
                {t('ui.tag.viz.unmapped', '未映射 {count}', { count: card.unmapped })}
              </p>
            ) : null}
          </article>
        ))}
      </div>
    </Section>
  );
}

function SnapshotBlock({ snapshot, categoryColumns, fieldColumns }) {
  if (!snapshot) return null;
  if (snapshot.kind === 'scalar') {
    return (
      <div className="tag-viz-dialog__scalar">
        <Heading level="h3" gap="none">{snapshot.scalar || '—'}</Heading>
        {snapshot.as_of ? (
          <p className="ntq-muted">{formatVizDate(snapshot.as_of)}</p>
        ) : null}
      </div>
    );
  }
  if (snapshot.kind === 'categories') {
    const rows = (snapshot.categories || []).map((row, index) => ({
      id: `${row.name}-${index}`,
      ...row,
    }));
    return (
      <div className="tag-viz-dialog__grid">
        <DataGrid
          rows={rows}
          columns={categoryColumns}
          pageSizeOptions={[10, 25]}
          initialState={{ pagination: { paginationModel: { pageSize: 10, page: 0 } } }}
        />
      </div>
    );
  }
  if (snapshot.kind === 'fields') {
    const rows = (snapshot.fields || []).map((row, index) => ({
      id: `${row.name}-${index}`,
      ...row,
    }));
    return (
      <div className="tag-viz-dialog__grid">
        <DataGrid
          rows={rows}
          columns={fieldColumns}
          hideFooter
        />
      </div>
    );
  }
  return <pre className="tag-viz-dialog__pre">{snapshot.text || '—'}</pre>;
}

function TagVisualization({ open, tagKey, displayName, onClose }) {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const [payload, setPayload] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [selectedEntityId, setSelectedEntityId] = useState('');
  const [selectedLabel, setSelectedLabel] = useState('');
  const [query, setQuery] = useState('');

  const entityColumns = useMemo(() => buildEntityColumns(t), [t]);
  const categoryColumns = useMemo(() => buildCategoryColumns(t), [t]);
  const fieldColumns = useMemo(() => buildFieldColumns(t), [t]);

  useEffect(() => {
    if (open) return undefined;
    setSelectedEntityId('');
    setSelectedLabel('');
    setPayload(null);
    setError('');
    setQuery('');
    return undefined;
  }, [open]);

  useEffect(() => {
    if (!open || !tagKey) return undefined;
    let cancelled = false;
    setLoading(true);
    setError('');
    fetchTagVisualization(tagKey, selectedEntityId)
      .then((data) => {
        if (!cancelled) setPayload(data);
      })
      .catch((err) => {
        if (!cancelled) {
          setPayload(null);
          setError(err?.message || t('ui.tag.viz.load_failed', '读取可视化数据失败'));
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [open, tagKey, selectedEntityId, t]);

  const route = payload?.route || '';
  const drilled = Boolean(selectedEntityId);
  const showEntityTable = route === 'per_entity' && !drilled;
  const showSnapshots = route === 'non_time_series';
  const intervals = useMemo(() => payload?.intervals || [], [payload]);
  const lanes = useMemo(() => payload?.lanes || [], [payload]);
  const chartOption = useMemo(
    () => (showEntityTable || showSnapshots
      ? null
      : buildTagGanttOption(intervals, lanes, {
        timeAxisFormatter: {
          year: t('ui.tag.viz.axis_year', '{yyyy}年'),
          month: t('ui.tag.viz.axis_month', '{M}月'),
          day: t('ui.tag.viz.axis_day', '{d}日'),
        },
      })),
    [intervals, lanes, showEntityTable, showSnapshots, t],
  );
  const entities = useMemo(() => payload?.entities || [], [payload]);
  const distribution = useMemo(
    () => countEntitiesByValue(entities, t('ui.tag.viz.empty_value', '（空）')),
    [entities, t],
  );
  const filteredEntities = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return entities;
    return entities.filter((row) => {
      const name = String(row.entity_name || '').toLowerCase();
      const code = String(row.entity_id || '').toLowerCase();
      const value = String(row.tag_label || row.value_label || '').toLowerCase();
      const detail = String(row.value_detail || '').toLowerCase();
      return name.includes(q) || code.includes(q) || value.includes(q) || detail.includes(q);
    });
  }, [entities, query]);

  const snapshotBoard = useMemo(
    () => (showSnapshots ? snapshotBoardCards(payload?.snapshots) : null),
    [payload, showSnapshots],
  );
  const title = payload?.display_name || displayName || tagKey;
  const chartHeight = chartOption?.yAxis?.data
    ? Math.min(560, Math.max(320, chartOption.yAxis.data.length * 44 + 96))
    : 360;

  const handleClose = () => {
    if (onClose) onClose();
  };

  const closeLabel = t('ui.tag.viz.close', '关闭');

  return (
    <Dialog
      open={open}
      onClose={handleClose}
      size="lg"
      maxWidth="lg"
      className="tag-viz-dialog"
      title={(
        <span className="tag-viz-dialog__title">
          <span className="tag-viz-dialog__heading">
            <strong className="tag-viz-dialog__title-text">
              {title || t('ui.tag.viz.title', '标签可视化')}
            </strong>
            {route ? (
              <span className="ntq-muted">
                {routeSubtitle(route, drilled ? selectedLabel : '', t)}
              </span>
            ) : null}
          </span>
          <Button
            variant="ghost"
            icon="close"
            iconSize="md"
            className="tag-viz-dialog__close"
            aria-label={closeLabel}
            tooltip={closeLabel}
            onClick={handleClose}
          />
        </span>
      )}
    >
      <Section className="tag-viz-dialog__body" gap="md">
        {drilled ? (
          <div>
            <Button
              variant="ghost"
              className="tag-viz-dialog__back"
              icon="arrowBack"
              iconSize="sm"
              onClick={() => {
                setSelectedEntityId('');
                setSelectedLabel('');
              }}
            >
              {t('ui.tag.viz.back_entities', '返回实体列表')}
            </Button>
          </div>
        ) : null}
        {error ? <Message status="error">{error}</Message> : null}
        {loading ? (
          <Loading
            variant="inline"
            message={t('ui.tag.viz.loading', '正在加载标签数据…')}
          />
        ) : null}
        {!loading && !error && payload ? (
          <>
            <p className="ntq-muted tag-viz-dialog__note">{routeNote(route, drilled, t)}</p>
            {showEntityTable && !entities.length ? (
              <p className="ntq-muted">{t('ui.tag.viz.empty_entities', '暂无实体标签值。')}</p>
            ) : null}
            {showEntityTable && entities.length ? (
              <>
                {distribution.length ? (
                  <div className="tag-viz-dialog__distribution">
                    {distribution.map((item) => (
                      <Tag
                        key={item.label}
                        variant="solid"
                        style={{ '--ntq-tag-accent': tagValueColor(item.label) }}
                      >
                        {`${item.label} ${item.count}`}
                      </Tag>
                    ))}
                  </div>
                ) : null}
                <SearchField
                  fluid
                  surface="glass"
                  placeholder={t('ui.tag.viz.search_ph', '搜索代码、名称或取值')}
                  label={t('ui.tag.viz.search_label', '搜索实体')}
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                />
                <div className="tag-viz-dialog__grid tag-viz-dialog__grid--entities">
                  <DataGrid
                    rows={filteredEntities}
                    columns={entityColumns}
                    getRowId={(row) => row.entity_id}
                    onRowClick={(params) => {
                      const name = params.row.entity_name || '';
                      const code = params.row.entity_id || '';
                      setSelectedLabel(name && name !== code ? `${name} ${code}` : code);
                      setSelectedEntityId(code);
                    }}
                    pageSizeOptions={[10, 25, 50]}
                    initialState={{ pagination: { paginationModel: { pageSize: 10, page: 0 } } }}
                  />
                </div>
              </>
            ) : null}
            {showSnapshots && snapshotBoard ? <SnapshotBoard board={snapshotBoard} t={t} /> : null}
            {showSnapshots && !snapshotBoard ? (
              (payload.snapshots || []).length ? (
                payload.snapshots.map((snapshot) => (
                  <section key={snapshot.tag_name || snapshot.tag_display_name} className="tag-viz-dialog__section">
                    {(payload.snapshots.length > 1) ? (
                      <Heading level="h4" gap="sm">
                        {snapshot.tag_display_name || snapshot.tag_name}
                      </Heading>
                    ) : null}
                    <SnapshotBlock
                      snapshot={snapshot}
                      categoryColumns={categoryColumns}
                      fieldColumns={fieldColumns}
                    />
                  </section>
                ))
              ) : (
                <p className="ntq-muted">{t('ui.tag.viz.empty_values', '暂无标签值。')}</p>
              )
            ) : null}
            {!showEntityTable && !showSnapshots ? (
              chartOption ? (
                <ChartPanel
                  className="tag-viz-dialog__chart"
                  framed={false}
                  option={chartOption}
                  height={chartHeight}
                />
              ) : (
                <p className="ntq-muted">{t('ui.tag.viz.empty_intervals', '暂无区间数据。')}</p>
              )
            ) : null}
          </>
        ) : null}
      </Section>
    </Dialog>
  );
}

export default TagVisualization;
