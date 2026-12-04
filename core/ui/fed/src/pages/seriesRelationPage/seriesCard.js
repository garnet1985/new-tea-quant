import React, { useEffect, useMemo, useState } from 'react';
import PropTypes from 'prop-types';
import {
  Button,
  SearchSelect,
  Section,
  Select,
  TextField,
} from 'ui';
import { fetchStrategyVersions } from 'api/strategyApi';
import {
  emptyDataKeySeries,
  emptyStrategySimSeries,
  findStrategyOption,
  formatDataContractLabel,
  getLayerMetrics,
  getLayerOptions,
  getTransformOptions,
  previewWho,
} from './seriesRelationConstants';

function getSourceOptions(t) {
  return [
    {
      value: 'data_key',
      label: t('ui.series_relation.card.source_data_key', '行情 / 宏观契约'),
    },
    {
      value: 'strategy_sim',
      label: t('ui.series_relation.card.source_strategy_sim', '策略回测'),
    },
  ];
}

/** 弹窗内系列编辑表单（无手风琴外壳）。 */
export function SeriesEditForm({
  value,
  onChange,
  dataKeyOptions = [],
  strategyOptions = [],
  t,
}) {
  const [versionOptions, setVersionOptions] = useState(['latest']);
  const [versionsLoading, setVersionsLoading] = useState(false);

  const source = value?.source === 'strategy_sim' ? 'strategy_sim' : 'data_key';
  const selectedContract = useMemo(
    () => dataKeyOptions.find((o) => o.key === value?.data_key) || null,
    [dataKeyOptions, value?.data_key],
  );
  const needsEntity = source === 'data_key'
    ? Boolean(selectedContract?.is_per_entity)
    : value?.layer === 'price';

  const layerMetrics = useMemo(() => getLayerMetrics(t), [t]);
  const metricOptions = layerMetrics[value?.layer] || layerMetrics.portfolio;
  const sourceOptions = useMemo(() => getSourceOptions(t), [t]);
  const layerOptions = useMemo(() => getLayerOptions(t), [t]);
  const transformOptions = useMemo(() => getTransformOptions(t), [t]);

  const dataKeySelectOptions = useMemo(
    () => dataKeyOptions.map((o) => ({
      value: o.key,
      label: formatDataContractLabel(o),
    })),
    [dataKeyOptions],
  );

  const strategySelectOptions = useMemo(() => {
    const opts = strategyOptions.map((o) => ({
      value: o.key || o.path,
      label: o.display_name || o.key || o.path,
    }));
    const key = String(value?.strategy_key || '').trim();
    if (key && !opts.some((o) => o.value === key)) {
      opts.unshift({ value: key, label: key });
    }
    return opts;
  }, [strategyOptions, value?.strategy_key]);

  const versionSelectOptions = useMemo(() => {
    const opts = versionOptions.map((ver) => ({ value: ver, label: ver }));
    const current = String(value?.version || '').trim();
    if (current && !opts.some((o) => o.value === current)) {
      opts.push({ value: current, label: current });
    }
    return opts;
  }, [value?.version, versionOptions]);

  useEffect(() => {
    if (source !== 'strategy_sim') return undefined;
    const sk = String(value?.strategy_key || '').trim();
    if (!sk) {
      setVersionOptions(['latest']);
      return undefined;
    }
    let alive = true;
    setVersionsLoading(true);
    fetchStrategyVersions(sk)
      .then((res) => {
        if (!alive) return;
        const ids = (res.versions || [])
          .map((v) => String(v.version_id || '').trim())
          .filter(Boolean);
        setVersionOptions(['latest', ...ids.filter((id) => id !== 'latest')]);
      })
      .catch(() => {
        if (alive) setVersionOptions(['latest']);
      })
      .finally(() => {
        if (alive) setVersionsLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [source, value?.strategy_key]);

  const patch = (partial) => onChange({ ...value, ...partial });

  const handleSourceChange = (nextSource) => {
    if (nextSource === 'strategy_sim') {
      onChange(emptyStrategySimSeries());
    } else {
      onChange(emptyDataKeySeries());
    }
  };

  const handleLayerChange = (layer) => {
    const metrics = layerMetrics[layer] || layerMetrics.portfolio;
    patch({
      layer,
      metric: metrics[0].value,
      entity_id: layer === 'portfolio' ? '' : value.entity_id,
    });
  };

  return (
    <Section gap="md" className="ntq-srel-card__body">
      <Select
        label={t('ui.series_relation.card.source', '来源')}
        tip={t('ui.series_relation.card.source_tip', '行情/宏观契约，或策略回测产物')}
        value={source}
        onChange={(e) => handleSourceChange(e.target.value)}
        options={sourceOptions}
        maxWidth={false}
        surface="glass"
      />

      {source === 'data_key' ? (
        <>
          <SearchSelect
            label={t('ui.series_relation.card.data_contract', '数据契约')}
            tip={t('ui.series_relation.card.data_contract_tip', '仅时序契约；显示为「中文名 (data_key)」')}
            value={value.data_key || ''}
            onChange={(e) => {
              const key = String(e.target.value || '').trim();
              const next = dataKeyOptions.find((o) => o.key === key);
              patch({
                data_key: key,
                entity_id: next?.is_per_entity ? value.entity_id : '',
              });
            }}
            options={dataKeySelectOptions}
            placeholder={t('ui.series_relation.card.data_contract_ph', '搜索数据契约…')}
            emptyLabel={t('ui.series_relation.card.data_contract_empty', '选择时序数据契约')}
            maxWidth={false}
            surface="glass"
          />
          <TextField
            label={t('ui.series_relation.card.field', '字段')}
            tip={t('ui.series_relation.card.field_tip', '如 close；可手输')}
            value={value.field || ''}
            onChange={(e) => patch({ field: e.target.value.trim() })}
            placeholder={t('ui.series_relation.card.field_ph', '如 close')}
            maxWidth={false}
            surface="glass"
          />
          {needsEntity ? (
            <TextField
              label={t('ui.series_relation.card.entity_id', '实体 ID')}
              tip={t('ui.series_relation.card.entity_id_tip', '股票或指数代码')}
              value={value.entity_id || ''}
              onChange={(e) => patch({ entity_id: e.target.value.trim() })}
              placeholder={t('ui.series_relation.card.entity_id_ph', '如 600016.SH')}
              maxWidth={false}
              surface="glass"
            />
          ) : null}
        </>
      ) : (
        <>
          <SearchSelect
            label={t('ui.series_relation.card.strategy', '策略')}
            tip={t('ui.series_relation.card.strategy_tip', '策略 meta.key')}
            value={
              findStrategyOption(value.strategy_key, strategyOptions)?.key
              || value.strategy_key
              || ''
            }
            onChange={(e) => {
              const key = String(e.target.value || '').trim();
              patch({ strategy_key: key, version: 'latest' });
            }}
            options={strategySelectOptions}
            placeholder={t('ui.series_relation.card.strategy_ph', '搜索策略…')}
            emptyLabel={t('ui.series_relation.card.strategy_empty', '选择策略')}
            maxWidth={false}
            surface="glass"
          />
          <Select
            label={t('ui.series_relation.card.layer', '层级')}
            value={value.layer || 'portfolio'}
            onChange={(e) => handleLayerChange(e.target.value)}
            options={layerOptions}
            maxWidth={false}
            surface="glass"
          />
          <Select
            label={t('ui.series_relation.card.metric', '指标')}
            value={value.metric || metricOptions[0].value}
            onChange={(e) => patch({ metric: e.target.value })}
            options={metricOptions}
            maxWidth={false}
            surface="glass"
          />
          <Select
            label={t('ui.series_relation.card.version', '版本')}
            tip={t('ui.series_relation.card.version_tip', '默认 latest')}
            value={value.version || 'latest'}
            disabled={versionsLoading}
            onChange={(e) => patch({ version: e.target.value })}
            options={versionSelectOptions}
            maxWidth={false}
            surface="glass"
          />
          {needsEntity ? (
            <TextField
              label={t('ui.series_relation.card.entity_id', '实体 ID')}
              tip={t('ui.series_relation.card.entity_id_strategy_tip', '单票累计出场收益需要填写股票代码')}
              value={value.entity_id || ''}
              onChange={(e) => patch({ entity_id: e.target.value.trim() })}
              placeholder={t('ui.series_relation.card.entity_id_strategy_ph', '单票代码')}
              maxWidth={false}
              surface="glass"
            />
          ) : null}
        </>
      )}

      <TextField
        label={t('ui.series_relation.card.display_name', '显示名')}
        tip={t('ui.series_relation.card.display_name_tip', '图表与报告显示名，可空')}
        value={value.label || ''}
        onChange={(e) => patch({ label: e.target.value })}
        placeholder={t('ui.series_relation.card.display_name_ph', '可选')}
        maxWidth={false}
        surface="glass"
      />
      <Select
        label={t('ui.series_relation.card.transform', '变换')}
        value={value.transform || (source === 'strategy_sim' ? 'returns' : 'none')}
        onChange={(e) => patch({ transform: e.target.value })}
        options={transformOptions}
        maxWidth={false}
        surface="glass"
      />
    </Section>
  );
}

SeriesEditForm.propTypes = {
  value: PropTypes.object.isRequired,
  onChange: PropTypes.func.isRequired,
  dataKeyOptions: PropTypes.arrayOf(PropTypes.object),
  strategyOptions: PropTypes.arrayOf(PropTypes.object),
  t: PropTypes.func.isRequired,
};

/** 顶栏下方的摘要卡片：title + more info。 */
export function SeriesSummaryCard({
  index,
  value,
  onEdit,
  onRemove,
  canRemove = true,
  strategyOptions = [],
  dataKeyOptions = [],
  t,
}) {
  const titleLabel = String(value?.label || '').trim();
  const who = previewWho(value, strategyOptions, dataKeyOptions, t);
  return (
    <div className="ntq-srel-summary-card">
      <div className="ntq-srel-summary-card__head">
        <div className="ntq-srel-summary-card__title">
          {t('ui.series_relation.card.series_n', '系列 {n}', { n: index + 1 })}
          {titleLabel ? ` · ${titleLabel}` : ''}
        </div>
        <div className="ntq-srel-summary-card__actions">
          <Button
            size="small"
            variant="glass"
            icon="edit"
            iconSize="sm"
            tooltip={t('ui.series_relation.card.edit', '编辑')}
            aria-label={t('ui.series_relation.card.edit_aria', '编辑系列')}
            onClick={onEdit}
          />
          <Button
            size="small"
            variant="glass"
            icon="trash"
            iconSize="sm"
            tooltip={t('ui.series_relation.card.delete', '删除')}
            aria-label={t('ui.series_relation.card.delete_aria', '删除系列')}
            disabled={!canRemove}
            onClick={onRemove}
            className="ntq-srel-card__delete"
          />
        </div>
      </div>
      <div className="ntq-srel-summary-card__who ntq-muted">{who}</div>
    </div>
  );
}

SeriesSummaryCard.propTypes = {
  index: PropTypes.number.isRequired,
  value: PropTypes.object.isRequired,
  onEdit: PropTypes.func.isRequired,
  onRemove: PropTypes.func.isRequired,
  canRemove: PropTypes.bool,
  strategyOptions: PropTypes.arrayOf(PropTypes.object),
  dataKeyOptions: PropTypes.arrayOf(PropTypes.object),
  t: PropTypes.func.isRequired,
};

export default SeriesEditForm;
