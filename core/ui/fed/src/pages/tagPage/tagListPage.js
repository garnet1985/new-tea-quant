import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Button,
  CategoryChipStrip,
  DataGrid,
  HelpTooltip,
  Icon,
  ListToolbar,
  Message,
  SearchField,
  Section,
  Tag,
} from 'ui';
import { GridRow } from 'ui/table/dataGrid';
import { TAG_COLORS } from 'ui/tokens';
import { PageLayout, RainbowButton } from 'ntq-ui';
import { showToast } from 'ui/message/toast';
import {
  fetchTagList,
  fetchTagRunProgress,
  formatTagAsOfDate,
  getTagComputeStatusLabel,
  getTagDisplayLabel,
  getTagUpdateModeIcon,
  getTagUpdateModeLabel,
  startTagRun,
} from '../../api/tagApi';
import {
  formatStrategyCategoryLabel,
  groupStrategiesByCategory,
  readStrategyListCategoryQuery,
  STRATEGY_LIST_CATEGORY_PARAM,
} from 'containers/strategyCategory';
import DescriptionText from 'ntq-ui/descriptionText';
import UpdateStatusChip from 'ntq-ui/updateStatusChip';
import { notifyTaskSuccess } from '../../service/feedbackPromptBus';
import { subscribePipelineSnapshot } from '../../service/jobPipelineBus';
import TagVisualization from '../../containers/tagVisualization';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import './tagListPage.scss';

const LOCALE_PREFIX = 'ui.tag.';

/** 按名称稳定散列到装饰色（同名同色，刷新不跳） */
function tagColorFromName(name) {
  const palette = TAG_COLORS.filter((c) => c !== 'muted');
  const s = String(name || '');
  let h = 0;
  for (let i = 0; i < s.length; i += 1) h = (h * 31 + s.charCodeAt(i)) >>> 0;
  return palette[h % palette.length] || 'cyan';
}

function clearRowProgress(rows) {
  return rows.map((row) => {
    if (!row.__progress) return row;
    const next = { ...row };
    delete next.__progress;
    return next;
  });
}

function ComputeStatusChip({ row, label }) {
  return (
    <UpdateStatusChip
      status={row.compute_status}
      label={label || getTagComputeStatusLabel(row)}
      hint={row.compute_status_hint}
    />
  );
}

function resolveComputeStatusLabel(row, t) {
  const status = String(row?.compute_status || '').trim();
  if (status === 'needs_recompute') {
    return t('ui.tag.list.status_needs_update', '需要更新');
  }
  if (status === 'up_to_date') {
    return t('ui.tag.list.status_up_to_date', '已经更新');
  }
  return getTagComputeStatusLabel(row);
}

function resolveUpdateModeLabel(mode, t) {
  const key = String(mode || '').trim().toLowerCase();
  if (key === 'incremental') return t('ui.tag.list.mode_incremental', '增量');
  if (key === 'refresh') return t('ui.tag.list.mode_refresh', '刷新');
  return getTagUpdateModeLabel(mode);
}

function TagListPage() {
  const { t, loading: localeLoading } = useLocaleMessages(LOCALE_PREFIX);
  const [searchParams, setSearchParams] = useSearchParams();
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [pageReady, setPageReady] = useState(false);
  const [loadError, setLoadError] = useState('');
  const [nameQuery, setNameQuery] = useState('');
  const [paginationModel, setPaginationModel] = useState({ page: 0, pageSize: 10 });

  const [pipelineBusy, setPipelineBusy] = useState(false);
  const [pipelineLabel, setPipelineLabel] = useState('');

  const [runningTagId, setRunningTagId] = useState('');
  const [runningTagKey, setRunningTagKey] = useState('');
  const [runningJobId, setRunningJobId] = useState('');
  const [vizTarget, setVizTarget] = useState(null);

  const pollRef = useRef({ timeoutId: null });
  const selectedChipRef = useRef(null);
  const runningTagIdRef = useRef('');
  runningTagIdRef.current = runningTagId;
  const running = Boolean(runningTagId) && Boolean(runningJobId);

  const categoryQuery = readStrategyListCategoryQuery(searchParams);

  const catalogGroups = useMemo(
    () => groupStrategiesByCategory(rows),
    [rows],
  );

  const categoryFilteredRows = useMemo(() => {
    if (!categoryQuery) return rows;
    const match = catalogGroups.find((g) => g.queryValue === categoryQuery);
    return match ? match.rows : [];
  }, [rows, categoryQuery, catalogGroups]);

  const setCategoryQuery = useCallback((nextQuery) => {
    const q = String(nextQuery || '').trim();
    if (q === categoryQuery) return;
    setSearchParams((prev) => {
      const next = new URLSearchParams(prev);
      if (q) next.set(STRATEGY_LIST_CATEGORY_PARAM, q);
      else next.delete(STRATEGY_LIST_CATEGORY_PARAM);
      return next;
    });
  }, [categoryQuery, setSearchParams]);

  const toggleCategoryQuery = useCallback((queryValue) => {
    const q = String(queryValue || '').trim();
    setCategoryQuery(q && q === categoryQuery ? '' : q);
  }, [categoryQuery, setCategoryQuery]);

  const TagListGridRow = useCallback((rowProps) => {
    const progress = rowProps.row.__progress;
    const isRunning = Boolean(progress) || rowProps.rowId === runningTagIdRef.current;
    const pct = Number(progress?.pct ?? 0);
    const safePct = Number.isFinite(pct) ? Math.max(0, Math.min(100, pct)) : 0;
    const extraClasses = [
      isRunning ? 'tag-list-row--running' : '',
      isRunning && safePct <= 0 ? 'tag-list-row--running-indeterminate' : '',
    ].filter(Boolean).join(' ');

    return (
      <GridRow
        {...rowProps}
        className={[rowProps.className, extraClasses].filter(Boolean).join(' ')}
        style={{
          ...rowProps.style,
          ...(isRunning ? { '--tag-run-pct': `${safePct}%` } : undefined),
        }}
      />
    );
  }, []);

  const displayRows = useMemo(() => {
    const q = nameQuery.trim().toLowerCase();
    if (!q) return categoryFilteredRows;
    return categoryFilteredRows.filter((r) => {
      const id = String(r.name || '').toLowerCase();
      const label = String(r.display_name || '').toLowerCase();
      const desc = String(r.description || '').toLowerCase();
      const category = String(r.category || '').toLowerCase();
      const dataKey = String(r.data_key || '').toLowerCase();
      const tags = (r.tag_definitions || [])
        .map((t) => `${t.display_name || ''} ${t.name || ''}`.toLowerCase())
        .join(' ');
      return (
        id.includes(q)
        || label.includes(q)
        || desc.includes(q)
        || category.includes(q)
        || dataKey.includes(q)
        || tags.includes(q)
      );
    });
  }, [categoryFilteredRows, nameQuery]);

  const load = useCallback(() => {
    setLoading(true);
    setLoadError('');
    fetchTagList({ page: 1, limit: 200 })
      .then((res) => {
        setRows(clearRowProgress(Array.isArray(res?.data) ? res.data : []));
      })
      .catch((e) => {
        setRows([]);
        setLoadError(e?.message || t('ui.tag.list.load_failed', '加载 Tag 列表失败'));
      })
      .finally(() => {
        setLoading(false);
        setPageReady(true);
      });
  }, [t]);

  const patchRunningRowProgress = useCallback((tagId, patch) => {
    setRows((prev) => prev.map((row) => {
      if (row.id !== tagId) {
        return row.__progress ? { ...row, __progress: undefined } : row;
      }
      return { ...row, __progress: patch };
    }));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => subscribePipelineSnapshot((st) => {
    setPipelineBusy(Boolean(st.busy) && st.kind !== 'tag_run');
    setPipelineLabel(String(st.label || st.kind || '').trim());
  }), []);

  useEffect(() => {
    setPaginationModel((m) => ({ ...m, page: 0 }));
  }, [nameQuery, categoryQuery]);

  useEffect(() => () => {
    if (pollRef.current.timeoutId) window.clearTimeout(pollRef.current.timeoutId);
  }, []);

  const columns = useMemo(() => ([
    {
      field: 'display_name',
      headerName: t('ui.tag.list.col_scene', '场景'),
      minWidth: 140,
      flex: 0.4,
      valueGetter: (params) => getTagDisplayLabel(params.row),
      renderCell: (params) => {
        const label = params.value || params.row.name;
        const description = String(params.row.description || '').trim();
        return (
          <div className="tag-list-cell-name">
            <strong className="tag-list-cell-name__label">{label}</strong>
            {description ? (
              <HelpTooltip
                title={(
                  <DescriptionText
                    text={description}
                    empty=""
                  />
                )}
                ariaLabel={t('ui.tag.list.desc_aria', '{name} 简介', { name: label })}
              />
            ) : null}
          </div>
        );
      },
    },
    {
      field: 'data_key',
      headerName: t('ui.tag.list.col_data_key', '贴标对象'),
      minWidth: 160,
      flex: 0.35,
      renderCell: (params) => {
        const dataKey = String(params.row.data_key || '').trim();
        return (
          <span data-ntq-help="tag-list-data-key" className={dataKey ? undefined : 'ntq-muted'}>
            {dataKey || '—'}
          </span>
        );
      },
    },
    {
      field: 'is_enabled',
      headerName: t('ui.tag.list.col_enabled', '启用状态'),
      width: 110,
      renderCell: (params) => (params.value ? (
        <Tag status="success" variant="solid">{t('ui.tag.list.enabled', '已启用')}</Tag>
      ) : (
        <Tag status="neutral" variant="outline">{t('ui.tag.list.disabled', '已禁用')}</Tag>
      )),
    },
    {
      field: 'actions',
      headerName: t('ui.tag.list.col_actions', '操作'),
      width: 72,
      sortable: false,
      filterable: false,
      cellClassName: 'tag-list-cell--actions',
      renderCell: (params) => {
        const enabled = Boolean(params.row.is_enabled);
        const id = params.row.id;
        const isThisRunning = id === runningTagId;
        const disableRun = !enabled || Boolean(runningTagId);
        let title = '';
        if (!enabled) title = t('ui.tag.list.run_disabled', '场景未启用');
        else if (running && !isThisRunning) {
          title = t('ui.tag.list.run_other_running', '已有标签任务在运行');
        } else if (pipelineBusy) {
          title = pipelineLabel
            ? t('ui.tag.list.run_queue_busy_label', '系统忙时可加入队列：{label}', {
              label: pipelineLabel,
            })
            : t('ui.tag.list.run_queue_busy', '系统忙时可加入队列');
        } else title = t('ui.tag.list.run', '运行标签计算');

        return (
          <span
            className="tag-list-run-btn-wrap"
            title={title}
            data-ntq-help="tag-list-run"
          >
            <RainbowButton
              icon="play"
              disabled={disableRun}
              aria-label={
                pipelineBusy && !running
                  ? t('ui.tag.list.run_queue', '加入队列')
                  : t('ui.tag.list.run', '运行标签计算')
              }
              onClick={(e) => {
                e.stopPropagation();
                setRunningTagId(id);
                setRunningTagKey(params.row.name);
                setRunningJobId('');
                patchRunningRowProgress(id, {
                  pct: 0,
                  label: pipelineBusy
                    ? t('ui.tag.list.progress_queued', '加入队列…')
                    : t('ui.tag.list.progress_preparing', '准备中…'),
                });
                startTagRun(params.row.name)
                  .then((res) => {
                    if (res?.queued) {
                      showToast({
                        status: 'info',
                        duration: 5000,
                        content: res.reason || t(
                          'ui.tag.list.queue_toast',
                          '已加入管道队列，当前任务结束后将自动执行',
                        ),
                      });
                      setRunningTagId('');
                      setRunningTagKey('');
                      setRunningJobId('');
                      setRows((prev) => clearRowProgress(prev));
                      return;
                    }
                    const jobId = String(res?.job_id || '').trim();
                    if (!jobId) {
                      throw new Error(
                        t('ui.tag.list.run_failed_no_job', '启动失败：未返回 job_id'),
                      );
                    }
                    setRunningTagId(id);
                    setRunningJobId(jobId);
                  })
                  .catch((err) => {
                    showToast({
                      status: 'error',
                      content: err?.message || t('ui.tag.list.run_failed', '启动 Tag 计算失败'),
                    });
                    setRunningTagId('');
                    setRunningTagKey('');
                    setRunningJobId('');
                    setRows((prev) => clearRowProgress(prev));
                  });
              }}
            />
          </span>
        );
      },
    },
    {
      field: 'visualize',
      headerName: t('ui.tag.list.col_visualize', '可视化'),
      width: 88,
      sortable: false,
      filterable: false,
      align: 'center',
      headerAlign: 'center',
      cellClassName: 'tag-list-cell--actions',
      renderCell: (params) => {
        const computed = Boolean(String(params.row.last_computed_as_of || '').trim());
        const title = computed
          ? t('ui.tag.list.viz_open', '打开标签可视化')
          : t('ui.tag.list.viz_disabled', '尚未计算，无法可视化');
        return (
          <span className="tag-list-run-btn-wrap" data-ntq-help="tag-list-visualize">
            <Button
              variant="glass"
              icon="monitoring"
              iconSize="sm"
              disabled={!computed}
              className="tag-list-viz-btn"
              tooltip={title}
              aria-label={title}
              onClick={(event) => {
                event.stopPropagation();
                if (!computed) return;
                setVizTarget({
                  name: params.row.name,
                  display_name: params.row.display_name,
                });
              }}
            />
          </span>
        );
      },
    },
    {
      field: 'update_mode',
      headerName: t('ui.tag.list.col_update_mode', '更新方式'),
      width: 110,
      renderCell: (params) => {
        const label = resolveUpdateModeLabel(params.row.update_mode, t);
        const iconName = getTagUpdateModeIcon(params.row.update_mode);
        return (
          <div className="tag-list-cell-mode" data-ntq-help="tag-list-update-mode">
            <Icon name={iconName} size="lg" tone="cyan" />
            <span>{label}</span>
          </div>
        );
      },
    },
    {
      field: 'compute_status',
      headerName: t('ui.tag.list.col_status', '数据状态'),
      // EN「Needs update」+ hint 图标需要比中文更宽，避免溢到「最后计算至」
      minWidth: 168,
      width: 168,
      valueGetter: (params) => resolveComputeStatusLabel(params.row, t),
      renderCell: (params) => (
        <span data-ntq-help="tag-list-status" className="tag-list-cell-status">
          <ComputeStatusChip
            row={params.row}
            label={resolveComputeStatusLabel(params.row, t)}
          />
        </span>
      ),
    },
    {
      field: 'last_computed_as_of',
      headerName: t('ui.tag.list.col_last_computed', '最后计算至'),
      width: 140,
      valueGetter: (params) => formatTagAsOfDate(params.row.last_computed_as_of),
    },
    {
      field: 'tag_definitions',
      headerName: t('ui.tag.list.col_tags', '可产生的标签'),
      minWidth: 160,
      flex: 0.55,
      sortable: false,
      valueGetter: (params) => (params.row.tag_definitions || [])
        .map((def) => def.display_name || def.name)
        .filter(Boolean)
        .join('、'),
      renderCell: (params) => {
        const defs = params.row.tag_definitions || [];
        if (!defs.length) {
          return <span className="ntq-muted">—</span>;
        }
        return (
          <div className="tag-list-cell-tags" data-ntq-help="tag-list-definitions">
            {defs.map((def) => (
              <Tag key={def.name} variant="solid" color={tagColorFromName(def.name)}>
                {def.display_name || def.name}
              </Tag>
            ))}
          </div>
        );
      },
    },
  ]), [
    patchRunningRowProgress,
    pipelineBusy,
    pipelineLabel,
    running,
    runningTagId,
    t,
  ]);

  useEffect(() => {
    if (!running || !runningTagKey) return undefined;

    let cancelled = false;
    const pollSlot = pollRef.current;

    const pollOnce = () => {
      fetchTagRunProgress(runningTagKey, runningJobId)
        .then((p) => {
          if (cancelled) return;
          const pct = Number(p?.progress ?? 0);
          const status = String(p?.status || '');
          const label = String(p?.label || '').trim()
            || (status === 'completed'
              ? t('ui.tag.list.progress_complete', '完成')
              : t('ui.tag.list.progress_computing', '计算中…'));
          patchRunningRowProgress(runningTagId, {
            pct: Number.isFinite(pct) ? pct : 0,
            label,
          });

          if (status === 'completed') {
            setRunningTagId('');
            setRunningTagKey('');
            setRunningJobId('');
            load();
            notifyTaskSuccess('tag');
            return;
          }
          if (status === 'failed') {
            showToast({
              status: 'error',
              content: String(
                p?.reason || p?.label || t('ui.tag.list.task_failed', 'Tag 计算失败'),
              ),
            });
            setRunningTagId('');
            setRunningTagKey('');
            setRunningJobId('');
            setRows((prev) => clearRowProgress(prev));
            return;
          }

          pollSlot.timeoutId = window.setTimeout(pollOnce, 500);
        })
        .catch((err) => {
          if (cancelled) return;
          showToast({
            status: 'error',
            content: err?.message || t('ui.tag.list.poll_failed', '轮询进度失败'),
          });
          setRunningTagId('');
          setRunningTagKey('');
          setRunningJobId('');
          setRows((prev) => clearRowProgress(prev));
        });
    };

    pollOnce();
    return () => {
      cancelled = true;
      if (pollSlot.timeoutId) window.clearTimeout(pollSlot.timeoutId);
    };
  }, [load, patchRunningRowProgress, running, runningJobId, runningTagId, runningTagKey, t]);

  const statusTag = running
    ? {
      label: t('ui.tag.list.status_computing', '计算中…'),
      status: 'warning',
      variant: 'solid',
    }
    : pipelineBusy
      ? {
        label: t('ui.tag.list.status_queued', '可排队'),
        status: 'neutral',
        variant: 'outline',
      }
      : {
        label: t('ui.tag.list.status_ready', '就绪'),
        status: 'neutral',
        variant: 'outline',
      };

  return (
    <PageLayout
      className="tag-list-page"
      breadcrumbsItems={[{
        label: t('ui.tag.list.breadcrumb_advanced', '高级功能'),
        to: '/advanced/tags',
      }]}
      breadcrumbsCurrent={t('ui.tag.list.breadcrumb_current', '特征标签')}
      bannerTitle={t('ui.tag.list.banner_title', '特征标签')}
      bannerDescription={t(
        'ui.tag.list.banner_description',
        '为股票等对象计算特征标签，供回测分类与过滤使用。',
      )}
      bannerRightSlot={(
        <Tag status={statusTag.status} variant={statusTag.variant}>
          {statusTag.label}
        </Tag>
      )}
      loading={!pageReady || localeLoading}
      loadingMessage={t('ui.tag.list.loading', '正在加载标签列表…')}
    >
      <Section className="tag-list-page__stack" gap="md">
        {loadError ? <Message status="error">{loadError}</Message> : null}
        {pipelineBusy && pipelineLabel ? (
          <Message status="info">
            {t(
              'ui.tag.list.pipeline_busy',
              '当前有其它任务占用数据管道（{label}）。仍可点运行，任务将加入队列。',
              { label: pipelineLabel },
            )}
          </Message>
        ) : null}

        <Section className="tag-list-grid" gap="md">
          <ListToolbar
            search={(
              <SearchField
                fluid
                surface="glass"
                placeholder={t('ui.tag.list.search_ph', '搜索场景名、标签或贴标对象')}
                label={t('ui.tag.list.search_label', '搜索标签场景')}
                value={nameQuery}
                onChange={(e) => setNameQuery(e.target.value)}
              />
            )}
            actions={(
              <Button
                variant="glass"
                icon="refresh"
                onClick={load}
                disabled={loading || Boolean(runningTagId)}
              >
                {t('ui.tag.list.refresh', '刷新列表')}
              </Button>
            )}
          />

          {catalogGroups.length > 0 ? (
            <div data-ntq-help="tag-list-filter">
              <CategoryChipStrip
                all={{
                  label: t('ui.tag.list.all', '全部'),
                  count: rows.length,
                  selected: !categoryQuery,
                  onClick: () => setCategoryQuery(''),
                }}
                items={catalogGroups.map(({ category, queryValue, rows: categoryRows }) => {
                  const label = formatStrategyCategoryLabel(category, t);
                  return {
                    key: queryValue,
                    label,
                    count: categoryRows.length,
                    title: label,
                    selected: categoryQuery === queryValue,
                    onClick: () => toggleCategoryQuery(queryValue),
                  };
                })}
                selectedItemRef={selectedChipRef}
              />
            </div>
          ) : null}

          <div className="tag-list-grid-body">
            <DataGrid
              autoHeight
              rows={displayRows}
              columns={columns}
              loading={loading}
              getRowHeight={() => 'auto'}
              slots={{ row: TagListGridRow }}
              pageSizeOptions={[10, 25, 50]}
              paginationModel={paginationModel}
              onPaginationModelChange={setPaginationModel}
              getRowId={(row) => row.id}
              cellLayout="wrap"
            />
          </div>
        </Section>
      </Section>

      <TagVisualization
        open={Boolean(vizTarget)}
        tagKey={vizTarget?.name || ''}
        displayName={vizTarget?.display_name || ''}
        onClose={() => setVizTarget(null)}
      />
    </PageLayout>
  );
}

export default TagListPage;
