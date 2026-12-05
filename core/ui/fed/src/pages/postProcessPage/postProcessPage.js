import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Autocomplete,
  Button,
  DataGrid,
  Dialog,
  Heading,
  Message,
  SearchSelect,
  Section,
  Switch,
  Tag,
} from 'ui';
import { showToast } from 'ui/message/toast';
import { PageLayout } from 'ntq-ui';
import {
  fetchPostProcessAdapters,
  fetchPostProcessProcessors,
  getAdapterDisplayLabel,
  getAdapterRemark,
  getAdapterStatus,
  setPostProcessEnabled,
  updatePostProcessAdapters,
} from '../../api/postProcessApi';
import { fetchMemberMailQuota } from '../../api/settingsApi';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import './postProcessPage.scss';

const LOCALE_PREFIX = 'ui.post_process.';

/** 状态列：一律实心，色区分可用性 */
function statusColumnTag(status) {
  const key = String(status || '');
  if (key === 'live') return { status: 'success', variant: 'solid' };
  if (key === 'dry_run') return { status: 'warning', variant: 'solid' };
  return { status: 'error', variant: 'solid' };
}

/** 步骤名 Tag：一律实心，色区分可用性 */
function stepTagProps(status) {
  const key = String(status || '');
  if (key === 'live') return { status: 'success', variant: 'solid' };
  if (key === 'dry_run') return { status: 'warning', variant: 'solid' };
  return { status: 'error', variant: 'solid' };
}

function adapterStatusLabel(status, t) {
  const key = String(status || '');
  if (key === 'live') return t('ui.post_process.page.status_live', '可用');
  if (key === 'dry_run') return t('ui.post_process.page.status_dry_run', '测试模式');
  return t('ui.post_process.page.status_unavailable', '不可用');
}

/** 有自定义 remark 用原样；否则按状态取文案；再交给 getAdapterRemark 追加邮件额度后缀。 */
function localizeAdapterRemark(row, mailQuota, t) {
  const custom = String(row?.remark || '').trim();
  let base = custom;
  if (!base) {
    const status = getAdapterStatus(row);
    if (status === 'live') {
      base = t('ui.post_process.page.remark_live', '可以正常使用');
    } else if (status === 'dry_run') {
      base = t('ui.post_process.page.remark_dry', '当前是测试模式');
    } else {
      base = t('ui.post_process.page.remark_unavailable', '缺少必要配置');
    }
  }
  return getAdapterRemark({ ...row, remark: base }, mailQuota, t);
}

function StepStatusLegend({ t }) {
  return (
    <div className="post-process-legend">
      <span className="ntq-muted">{t('ui.post_process.page.legend', '图例：')}</span>
      <span className="post-process-legend__item">
        <span className="post-process-legend-swatch post-process-legend-swatch--live" />
        {t('ui.post_process.page.legend_live', '可用（可正常使用）')}
      </span>
      <span className="post-process-legend__item">
        <span className="post-process-legend-swatch post-process-legend-swatch--dry" />
        {t('ui.post_process.page.legend_dry', '测试模式（配置已齐）')}
      </span>
      <span className="post-process-legend__item">
        <span className="post-process-legend-swatch post-process-legend-swatch--bad" />
        {t('ui.post_process.page.legend_bad', '不可用（缺配置）')}
      </span>
    </div>
  );
}

function StepStatusChip({ step, adaptersByName, t }) {
  const status = getAdapterStatus(step, adaptersByName);
  const label = step?.display_name
    || getAdapterDisplayLabel(step?.name || step, adaptersByName);
  const tipParts = [adapterStatusLabel(status, t)];
  if (step?.name) tipParts.push(step.name);
  const readinessMsg = String(step?.readiness?.message || '').trim();
  if (readinessMsg) tipParts.push(readinessMsg);
  else if (step?.validate_message) tipParts.push(step.validate_message);
  const tag = stepTagProps(status);
  return (
    <span title={tipParts.filter(Boolean).join(' · ')} className="post-process-step-chip-wrap">
      <Tag
        status={tag.status}
        variant={tag.variant}
        className={`post-process-step-chip post-process-step-chip--${status}`}
      >
        {label}
      </Tag>
    </span>
  );
}

function ProcessorEditDialog({
  open,
  processor,
  adapterOptions,
  onClose,
  onSaved,
  t,
}) {
  const [rows, setRows] = useState([]);
  const [addName, setAddName] = useState('');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!open || !processor) return;
    setRows(
      (processor.adapters || []).map((row) => ({
        name: row.name,
        display_name: row.display_name || row.name,
        depends_on: [...(row.depends_on || [])],
      })),
    );
    setAddName('');
    setError('');
  }, [open, processor]);

  const availableToAdd = useMemo(() => {
    const used = new Set(rows.map((r) => r.name));
    return (adapterOptions || []).filter((opt) => !used.has(opt.name));
  }, [adapterOptions, rows]);

  const addOptions = useMemo(
    () => availableToAdd.map((opt) => ({
      value: opt.name,
      label: `${opt.display_name || opt.name} (${opt.name})`,
    })),
    [availableToAdd],
  );

  const labelByName = useMemo(() => {
    const map = {};
    (adapterOptions || []).forEach((opt) => {
      map[opt.name] = opt.display_name || opt.name;
    });
    rows.forEach((row) => {
      if (!map[row.name]) map[row.name] = row.display_name || row.name;
    });
    return map;
  }, [adapterOptions, rows]);

  const handleAdd = () => {
    const name = String(addName || '').trim();
    if (!name) return;
    const hit = availableToAdd.find((opt) => opt.name === name);
    setRows((prev) => [
      ...prev,
      {
        name,
        display_name: hit?.display_name || name,
        depends_on: [],
      },
    ]);
    setAddName('');
  };

  const handleRemove = (name) => {
    setRows((prev) => prev
      .filter((row) => row.name !== name)
      .map((row) => ({
        ...row,
        depends_on: (row.depends_on || []).filter((dep) => dep !== name),
      })));
  };

  const handleSave = async () => {
    if (!processor?.key) return;
    setSaving(true);
    setError('');
    const payload = {};
    rows.forEach((row) => {
      payload[row.name] = { depends_on: [...(row.depends_on || [])] };
    });
    try {
      const item = await updatePostProcessAdapters(processor.key, payload);
      showToast({
        status: 'success',
        content: t('ui.post_process.edit.save_ok', '已保存方案步骤'),
      });
      onSaved?.(item);
      onClose?.();
    } catch (err) {
      setError(String(
        err?.message || err || t('ui.post_process.edit.save_failed', '保存失败'),
      ));
    } finally {
      setSaving(false);
    }
  };

  const titleName = processor?.name || processor?.key || '—';

  return (
    <Dialog
      open={open}
      onClose={saving ? undefined : onClose}
      title={t('ui.post_process.edit.title', '编辑方案步骤 · {name}', { name: titleName })}
      size="lg"
      actions={(
        <>
          <Button variant="ghost" onClick={onClose} disabled={saving}>
            {t('ui.post_process.edit.cancel', '取消')}
          </Button>
          <Button variant="primary" onClick={handleSave} disabled={saving}>
            {saving
              ? t('ui.post_process.edit.saving', '保存中…')
              : t('ui.post_process.edit.save', '保存')}
          </Button>
        </>
      )}
    >
      <Section gap="md" className="post-process-edit">
        <p className="ntq-muted">
          {t(
            'ui.post_process.edit.hint',
            '添加或移除执行单元，并为每个步骤设置依赖。执行顺序由依赖关系自动计算，不可拖拽排序。',
          )}
        </p>
        {error ? <Message status="error">{error}</Message> : null}

        {rows.map((row) => {
          const depOptions = rows
            .filter((item) => item.name !== row.name)
            .map((item) => ({
              value: item.name,
              label: labelByName[item.name] || item.name,
            }));
          return (
            <div key={row.name} className="post-process-edit-row">
              <div className="post-process-edit-row__head">
                <div className="post-process-edit-row__meta">
                  <strong>{row.display_name || labelByName[row.name] || row.name}</strong>
                  <span className="ntq-muted">{row.name}</span>
                </div>
                <Button
                  variant="ghost"
                  icon="trash"
                  iconSize="sm"
                  aria-label={t('ui.post_process.edit.remove_aria', '移除 {name}', {
                    name: row.name,
                  })}
                  onClick={() => handleRemove(row.name)}
                  disabled={saving}
                  className="post-process-edit-row__remove"
                />
              </div>
              <Autocomplete
                multiple
                label={t('ui.post_process.edit.depends_label', '依赖')}
                tip={t('ui.post_process.edit.depends_tip', '依赖的执行单元')}
                options={depOptions}
                value={row.depends_on || []}
                onChange={(e) => {
                  const next = Array.isArray(e.target.value) ? e.target.value : [];
                  setRows((prev) => prev.map((item) => (
                    item.name === row.name
                      ? { ...item, depends_on: next }
                      : item
                  )));
                }}
                placeholder={t('ui.post_process.edit.depends_ph', '依赖的执行单元')}
                disabled={saving}
                maxWidth={false}
                surface="glass"
              />
            </div>
          );
        })}

        <div className="post-process-edit-add">
          <SearchSelect
            label={t('ui.post_process.edit.add_label', '添加执行单元')}
            value={addName}
            onChange={(e) => setAddName(String(e.target.value || ''))}
            options={addOptions}
            placeholder={t('ui.post_process.edit.add_ph', '选择执行单元')}
            emptyLabel={t('ui.post_process.edit.add_ph', '选择执行单元')}
            disabled={saving || availableToAdd.length === 0}
            maxWidth={false}
            surface="glass"
          />
          <Button
            variant="glass"
            onClick={handleAdd}
            disabled={saving || !addName}
          >
            {t('ui.post_process.edit.add', '添加')}
          </Button>
        </div>
      </Section>
    </Dialog>
  );
}

function PostProcessPage() {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const [adapters, setAdapters] = useState([]);
  const [processors, setProcessors] = useState([]);
  const [mailQuota, setMailQuota] = useState(null);
  const [loading, setLoading] = useState(true);
  const [pageReady, setPageReady] = useState(false);
  const [loadError, setLoadError] = useState('');
  const [togglingKey, setTogglingKey] = useState('');
  const [editTarget, setEditTarget] = useState(null);

  const reload = useCallback(async () => {
    setLoading(true);
    setLoadError('');
    try {
      const [adapterRes, processorRes, quota] = await Promise.all([
        fetchPostProcessAdapters(),
        fetchPostProcessProcessors(),
        fetchMemberMailQuota().catch(() => null),
      ]);
      setAdapters(adapterRes.data || []);
      setProcessors(processorRes.data || []);
      setMailQuota(quota);
    } catch (err) {
      setAdapters([]);
      setProcessors([]);
      setMailQuota(null);
      setLoadError(String(
        err?.message || err || t('ui.post_process.page.load_failed', '加载失败'),
      ));
    } finally {
      setLoading(false);
      setPageReady(true);
    }
  }, [t]);

  useEffect(() => {
    reload();
  }, [reload]);

  const adapterOptions = useMemo(
    () => adapters.map((row) => ({
      name: row.name,
      display_name: row.display_name || row.name,
    })),
    [adapters],
  );

  const adaptersByName = useMemo(() => {
    const map = {};
    adapters.forEach((row) => {
      map[row.name] = row;
    });
    return map;
  }, [adapters]);

  const handleToggle = useCallback(async (row, enabled) => {
    const key = row.key;
    setTogglingKey(key);
    try {
      const item = await setPostProcessEnabled(key, enabled);
      setProcessors((prev) => prev.map((p) => (p.key === key ? item : p)));
      showToast({
        status: 'success',
        content: enabled
          ? t('ui.post_process.page.enabled_on', '已启用 {name}', { name: item.name })
          : t('ui.post_process.page.enabled_off', '已禁用 {name}', { name: item.name }),
      });
    } catch (err) {
      showToast({
        status: 'error',
        content: String(
          err?.message
          || err
          || t('ui.post_process.page.enabled_failed', '更新启用状态失败'),
        ),
      });
    } finally {
      setTogglingKey('');
    }
  }, [t]);

  const adapterColumns = useMemo(() => ([
    {
      field: 'display_name',
      headerName: t('ui.post_process.page.col_unit', '执行单元'),
      flex: 1.1,
      minWidth: 160,
      renderCell: (params) => (
        <div className="post-process-cell-stack">
          <span className="post-process-cell-name">{getAdapterDisplayLabel(params.row)}</span>
          <span className="ntq-muted post-process-cell-key">{params.row.name}</span>
        </div>
      ),
    },
    {
      field: 'status',
      headerName: t('ui.post_process.page.col_status', '状态'),
      width: 120,
      renderCell: (params) => {
        const status = getAdapterStatus(params.row, adaptersByName);
        const tag = statusColumnTag(status);
        return (
          <Tag
            status={tag.status}
            variant={tag.variant}
            className={`post-process-step-chip post-process-step-chip--${status}`}
          >
            {adapterStatusLabel(status, t)}
          </Tag>
        );
      },
    },
    {
      field: 'remark',
      headerName: t('ui.post_process.page.col_remark', '说明'),
      flex: 1.4,
      minWidth: 200,
      sortable: false,
      renderCell: (params) => (
        <span className="ntq-muted">
          {localizeAdapterRemark(params.row, mailQuota, t)}
        </span>
      ),
    },
  ]), [adaptersByName, mailQuota, t]);

  const processorColumns = useMemo(() => ([
    {
      field: 'name',
      headerName: t('ui.post_process.page.col_processor', '处理方案'),
      flex: 1,
      minWidth: 140,
      renderCell: (params) => (
        <div className="post-process-cell-stack">
          <span className="post-process-cell-name">{params.row.name}</span>
          <span className="ntq-muted post-process-cell-key">{params.row.key}</span>
        </div>
      ),
    },
    {
      field: 'is_enabled',
      headerName: t('ui.post_process.page.col_enabled', '启用'),
      width: 100,
      renderCell: (params) => (
        <span data-ntq-help="post-process-enabled">
          <Switch
            checked={Boolean(params.row.is_enabled)}
            disabled={togglingKey === params.row.key}
            onChange={(e) => handleToggle(params.row, e.target.checked)}
            aria-label={t('ui.post_process.page.enable_aria', '启用 {key}', {
              key: params.row.key,
            })}
          />
        </span>
      ),
    },
    {
      field: 'adapters',
      headerName: t('ui.post_process.page.col_adapters', '包含的执行步骤'),
      flex: 1.6,
      minWidth: 260,
      sortable: false,
      renderCell: (params) => {
        const steps = params.row.adapters || [];
        if (!steps.length) {
          return <span data-ntq-help="post-process-steps">—</span>;
        }
        return (
          <div className="post-process-step-list" data-ntq-help="post-process-steps">
            {steps.map((step) => (
              <StepStatusChip
                key={step.name}
                step={step}
                adaptersByName={adaptersByName}
                t={t}
              />
            ))}
          </div>
        );
      },
    },
    {
      field: 'execution_order',
      headerName: t('ui.post_process.page.col_order', '执行顺序'),
      flex: 1.2,
      minWidth: 180,
      sortable: false,
      renderCell: (params) => {
        if (params.row.order_error) {
          return (
            <span className="post-process-order-error">{params.row.order_error}</span>
          );
        }
        const order = params.row.execution_order || [];
        if (!order.length) return '—';
        return (
          <span className="ntq-muted post-process-order">
            {order
              .map((name) => getAdapterDisplayLabel(name, adaptersByName))
              .join(' → ')}
          </span>
        );
      },
    },
    {
      field: 'actions',
      headerName: t('ui.post_process.page.col_actions', '操作'),
      width: 88,
      sortable: false,
      align: 'left',
      headerAlign: 'left',
      cellClassName: 'post-process-cell--actions',
      renderCell: (params) => (
        <button
          type="button"
          className="post-process-edit-link"
          onClick={() => setEditTarget(params.row)}
        >
          {t('ui.post_process.page.edit_steps', '编辑步骤')}
        </button>
      ),
    },
  ]), [adaptersByName, handleToggle, t, togglingKey]);

  return (
    <PageLayout
      className="post-process-page"
      localePrefix={LOCALE_PREFIX}
      breadcrumbsItems={[{
        label: t('ui.post_process.page.breadcrumb_advanced', '高级功能'),
        to: '/advanced/tags',
      }]}
      breadcrumbsCurrent={t('ui.post_process.page.breadcrumb_current', '扫描后机会处理')}
      bannerTitle={t('ui.post_process.page.banner_title', '扫描后机会处理')}
      bannerDescription={t(
        'ui.post_process.page.banner_description',
        '定义策略选股扫出机会之后的全局后续动作，例如通知、过滤或接入机器学习。',
      )}
      loading={!pageReady}
      loadingMessage={t('ui.post_process.page.loading', '正在加载扫描后机会处理…')}
    >
      <Section className="post-process-page__stack" gap="md">
        {loadError ? <Message status="error">{loadError}</Message> : null}

        <Section className="post-process-panel" gap="lg">
          <Section
            className="post-process-block"
            gap="sm"
            data-ntq-help="post-process-schemes"
          >
            <Heading level="h3" gap="none">
              {t('ui.post_process.page.schemes_title', '处理方案')}
            </Heading>
            <p className="ntq-muted post-process-block__desc">
              {t(
                'ui.post_process.page.schemes_desc',
                '方案存放在用户扩展目录中。启用后，每次策略扫描结束都会执行。步骤按依赖自动排序。',
              )}
            </p>
            <StepStatusLegend t={t} />
            <DataGrid
              autoHeight
              rows={processors}
              columns={processorColumns}
              loading={loading}
              getRowHeight={() => 'auto'}
              pageSizeOptions={[10, 25]}
              initialState={{ pagination: { paginationModel: { pageSize: 10, page: 0 } } }}
              cellLayout="wrap"
            />
          </Section>

          <Section
            className="post-process-block"
            gap="sm"
            data-ntq-help="post-process-adapters"
          >
            <Heading level="h3" gap="none">
              {t('ui.post_process.page.adapters_title', '执行单元')}
            </Heading>
            <p className="ntq-muted post-process-block__desc">
              {t(
                'ui.post_process.page.adapters_desc',
                '执行单元来自用户扩展；列表展示名为各单元配置中的显示名。颜色含义见上方图例。',
              )}
            </p>
            <StepStatusLegend t={t} />
            <DataGrid
              autoHeight
              rows={adapters}
              columns={adapterColumns}
              loading={loading}
              getRowHeight={() => 'auto'}
              pageSizeOptions={[10, 25]}
              initialState={{ pagination: { paginationModel: { pageSize: 10, page: 0 } } }}
              cellLayout="wrap"
            />
          </Section>
        </Section>
      </Section>

      <ProcessorEditDialog
        open={Boolean(editTarget)}
        processor={editTarget}
        adapterOptions={adapterOptions}
        onClose={() => setEditTarget(null)}
        onSaved={(item) => {
          setProcessors((prev) => prev.map((p) => (p.key === item.key ? item : p)));
        }}
        t={t}
      />
    </PageLayout>
  );
}

export default PostProcessPage;
