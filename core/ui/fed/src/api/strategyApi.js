import request, { API_VERSION_PREFIX, HTTP_TIMEOUT_MS } from 'service/request';
import { coerceMetaDescription } from '../service/format/formatStrategyDescription';
import { normalizeWorkbenchVersionId } from '../service/workbenchVersionId';
import { mapDataEnd } from 'service/dataEnd';

/** 分页策略目录（V2-02）：`/api/v1/strategy/catalog/:page/:limit` */
const API_STRATEGY_CATALOG = (page, limit) =>
  `${API_VERSION_PREFIX}/strategy/catalog/${encodeURIComponent(page)}/${encodeURIComponent(limit)}`;
const API_STRATEGY_SCAN_CONTEXT = `${API_VERSION_PREFIX}/strategy/scan/context`;
/** 策略列表/扫描页展示名：优先 ``display_name``，否则回退路径 ID。 */
export function getStrategyDisplayLabel(item) {
  return String(item?.display_name || item?.name || '').trim();
}

/** 将策略路径 ID（可含 ``/``）编码为 URL 路径段。 */
function encodeStrategyPathSegments(strategyName) {
  return String(strategyName || '')
    .split('/')
    .filter(Boolean)
    .map((seg) => encodeURIComponent(seg))
    .join('/');
}

/** 单策略工作台资源前缀（V2-01…09）：`/api/v1/strategy/{name}/…`（注意单数 `strategy`） */
function apiStrategyPath(strategyName) {
  const encoded = encodeStrategyPathSegments(strategyName);
  return `${API_VERSION_PREFIX}/strategy/${encoded}`;
}
/** V2-04 全局选项（无 strategy_name 路径段） */
const API_SETTINGS_PORTFOLIO = `${API_VERSION_PREFIX}/strategy/settings/portfolio`;
const API_SETTINGS_SAMPLING = `${API_VERSION_PREFIX}/strategy/settings/sampling`;
const API_SETTINGS_SIMULATION = `${API_VERSION_PREFIX}/strategy/settings/simulation`;
const API_SETTINGS_RISK_CONTROL = `${API_VERSION_PREFIX}/strategy/settings/risk-control`;
const API_SETTINGS_MARKET_RULES = `${API_VERSION_PREFIX}/strategy/settings/market-rules`;

/** @typedef {{ value: string, label: string }} StrategySettingOption */
/** @typedef {{ configurable_fields: string[], required_fields: string[] }} StrategySettingProfile */

/**
 * 获取已发现策略列表（策略工作台 list 页使用）
 * V2 BFF：`GET /api/v1/strategy/catalog/:page/:limit` → `{ status, message: { items, total, page, limit } }`
 * @returns {Promise<{ data: object[] }>}
 */
export async function fetchStrategyList() {
  const json = await request.getJson(API_STRATEGY_CATALOG(1, 100));
  const list = json?.message?.items || [];
  return {
    data: list.map((item) => {
      const pathName = String(item.name || '').trim();
      const key = String(item.key || '').trim();
      // 列表身份用 meta.key；这一行没有 key 时用 path，与发现服务一致。
      const identity = key || pathName;
      return {
        id: identity,
        name: identity,
        path: pathName,
        key,
        // 保留服务端原值；展示时用 getStrategyDisplayLabel，勿把路径写进 display_name
        display_name: String(item.display_name || '').trim(),
        category: String(item.category || '').trim(),
        description: coerceMetaDescription(item.description),
        keywords: Array.isArray(item.keywords) ? item.keywords : [],
        details: item.details && typeof item.details === 'object' ? item.details : null,
        is_enabled: Boolean(item.is_enabled),
      };
    }),
  };
}

/**
 * 扫描页上下文：data.json 截至日 + 演示模式截止日（与后端 ScanDateResolver 一致）。
 * ``enable_post_process`` 为 PostProcess prefs 只读镜像；写入见 ``setPostProcessRunEnabled``。
 */
export async function fetchStrategyScanContext() {
  const json = await request.getJson(API_STRATEGY_SCAN_CONTEXT);
  const m = json?.message || {};
  const dataEnd = m.data_end && typeof m.data_end === 'object' ? m.data_end : {};
  const cutoff = String(m.demo_scan_cutoff_date || '').trim();
  return {
    dataEnd: mapDataEnd(dataEnd),
    demoScanCutoffDate: cutoff,
    enablePostProcess: m.enable_post_process !== false,
  };
}

/**
 * 扫描按钮语义（与当前 demo 模式、磁盘结果对齐）；BFF 仅透传 `primary_action`。
 * GET /api/v1/strategy/{strategy_name}/scan?demo=0|1
 */
export async function fetchStrategyScanReadiness(strategyName, { demo = false } = {}) {
  const params = new URLSearchParams({ demo: demo ? '1' : '0' });
  const json = await request.getJson(`${apiStrategyPath(strategyName)}/scan?${params.toString()}`);
  const m = json?.message || {};
  const report = m.report && typeof m.report === 'object' ? m.report : null;
  const blockReason = String(m.block_reason || m.blockReason || '').trim();
  // 缺省 can_scan 视为不可扫，避免「未定义 = 允许」的障眼法
  const canScanRaw = m.can_scan ?? m.canScan;
  const canScan = typeof canScanRaw === 'boolean' ? canScanRaw : false;
  const currentWb = Number(m.current_workbench_version ?? m.currentWorkbenchVersion ?? 0);
  return {
    primary_action: m.primary_action === 'rerun' ? 'rerun' : 'run',
    report,
    can_scan: canScan,
    block_reason: blockReason || (canScanRaw === undefined ? '扫描就绪状态未知' : ''),
    settings_stale: Boolean(m.settings_stale ?? m.settingsStale),
    version_stale: Boolean(m.version_stale ?? m.versionStale),
    current_workbench_version: Number.isFinite(currentWb) && currentWb > 0
      ? Math.trunc(currentWb)
      : 0,
  };
}

/**
 * 启动单策略扫描（机会扫描页使用）
 * BFF：`POST /api/v1/strategy/{strategy_name}/scan?demo=0|1&force=0|1&post_process=0|1`
 */
export async function startStrategyScan(
  strategyName,
  { demo = false, force = false, runPostProcess = true } = {},
) {
  const params = new URLSearchParams({ demo: demo ? '1' : '0' });
  if (force) params.set('force', '1');
  params.set('post_process', runPostProcess ? '1' : '0');
  const json = await request.postJson(`${apiStrategyPath(strategyName)}/scan?${params.toString()}`);
  const m = json?.message || {};
  return {
    strategy_name: m.strategy_name || strategyName,
    job_id: m.job_id || '',
    demo: Boolean(m.demo),
    force: Boolean(m.force),
    post_process: m.post_process !== false,
  };
}

/**
 * 轮询单策略扫描进度
 * BFF：`GET /api/v1/strategy/{strategy_name}/scan/progress?job_id=...`
 */
export async function fetchStrategyScanProgress(strategyName, jobId) {
  const params = new URLSearchParams({ job_id: String(jobId || '') });
  const json = await request.getJson(`${apiStrategyPath(strategyName)}/scan/progress?${params.toString()}`, {
    timeoutMs: HTTP_TIMEOUT_MS.POLL,
  });
  return json?.message || {};
}

/** 构建制定策略页路径（可选 step：enum | price | portfolio | decision） */
export function getStrategyDesignPath(strategyName, step = '') {
  const encoded = encodeStrategyPathSegments(strategyName);
  const base = `/strategy-design/${encoded}`;
  const seg = String(step || '').trim();
  if (seg === 'enum' || seg === 'price' || seg === 'portfolio' || seg === 'decision') {
    return `${base}/${seg}`;
  }
  return base;
}

/**
 * V2-01：读取 latest 工作台快照（settings + version_id + step_status + result_report）。
 * @param {string} strategyKeyOrName ``meta.key``（推荐）或 path name
 * @returns {Promise<{ strategy_name: string, settings: object, workbench_version_id?: string, has_persisted_snapshot?: boolean, has_other_versions?: boolean }>}
 */
export async function fetchStrategySettings(strategyKeyOrName) {
  const json = await request.getJson(
    `${apiStrategyPath(strategyKeyOrName)}/version/latest`,
  );
  const m = json?.message || {};
  const diskSettings = (m.disk_settings && typeof m.disk_settings === 'object')
    ? m.disk_settings
    : null;
  const snapshotSettings = m.settings || {};
  return {
    strategy_name: strategyKeyOrName,
    settings: diskSettings || snapshotSettings,
    disk_settings: diskSettings || snapshotSettings,
    snapshot_settings: snapshotSettings,
    effective_settings: m.effective_settings && typeof m.effective_settings === 'object'
      ? m.effective_settings
      : {},
    execute_settings: m.execute_settings && typeof m.execute_settings === 'object'
      ? m.execute_settings
      : {},
    settings_rev: String(m.settings_rev || ''),
    settings_source: undefined,
    workbench_version_id: normalizeWorkbenchVersionId(m.version_id),
    step_status: m.step_status,
    result_report: m.result_report,
    execution_panel: m.execution_panel ?? null,
    has_persisted_snapshot: Boolean(m.has_persisted_snapshot),
    has_other_versions: Boolean(m.has_other_versions),
    env_invalid: Boolean(m.env_invalid),
  };
}

/**
 * V2-09：将指定 version 冻结的 settings 写回 userspace `settings.py`（恢复配置，不是发布）。
 * 若未传 `versionId`，则用当前 **latest**（先隐式依赖 V2-01）的 `version_id`。
 * @param {string} strategyKeyOrName ``meta.key``（推荐）或 path name
 * @param {object} _settings 保留参数；V2 以服务端快照为准，此参数不参与请求体
 * @param {{ version_id?: string }} [opts]
 */
export async function applyStrategySettingsToUserspace(strategyKeyOrName, _settings, opts = {}) {
  let versionId = typeof opts.version_id === 'string' ? opts.version_id.trim() : '';
  if (!versionId) {
    const latest = await fetchStrategySettings(strategyKeyOrName);
    versionId = (latest.workbench_version_id || '').trim();
  }
  if (!versionId) {
    throw new Error('缺少工作台 version_id，无法恢复配置（请先选择有效版本）');
  }
  const body = {};
  if (opts.settings_rev != null) body.settings_rev = String(opts.settings_rev);
  if (opts.force) body.force = true;
  const headers = {};
  if (opts.settings_rev) headers['If-Match'] = String(opts.settings_rev);
  const json = await request.postJson(
    `${apiStrategyPath(strategyKeyOrName)}/settings/apply/${encodeURIComponent(versionId)}`,
    { body, headers },
  );
  const m = json?.message || {};
  return {
    strategy_name: m.strategy_name || strategyKeyOrName,
    applied: Boolean(m.applied),
    settings_rev: String(m.settings_rev || ''),
    disk_settings: m.disk_settings && typeof m.disk_settings === 'object' ? m.disk_settings : {},
    execute_settings: m.execute_settings && typeof m.execute_settings === 'object'
      ? m.execute_settings
      : {},
  };
}

/**
 * 当前 ``settings.py`` 占用（rev + 正文 + execute 投影），不带 version 报告。
 */
export async function fetchStrategySettingsCurrent(strategyKeyOrName) {
  const json = await request.getJson(
    `${apiStrategyPath(strategyKeyOrName)}/settings/current`,
  );
  const m = json?.message || {};
  return {
    strategy_name: m.strategy_name || strategyKeyOrName,
    settings_rev: String(m.settings_rev || ''),
    disk_settings: m.disk_settings && typeof m.disk_settings === 'object' ? m.disk_settings : {},
    execute_settings: m.execute_settings && typeof m.execute_settings === 'object'
      ? m.execute_settings
      : {},
  };
}

/**
 * 将编辑器草稿写回 ``settings.py``。
 * @param {{ settings_rev?: string, force?: boolean }} [opts]
 */
export async function persistStrategySettings(strategyKeyOrName, settings, opts = {}) {
  const body = {
    settings: settings && typeof settings === 'object' ? settings : {},
  };
  if (opts.settings_rev != null) body.settings_rev = String(opts.settings_rev);
  if (opts.force) body.force = true;
  const headers = {};
  if (opts.settings_rev) headers['If-Match'] = String(opts.settings_rev);
  const json = await request.postJson(
    `${apiStrategyPath(strategyKeyOrName)}/settings/persist`,
    { body, headers },
  );
  const m = json?.message || {};
  return {
    settings_rev: String(m.settings_rev || ''),
    disk_settings: m.disk_settings && typeof m.disk_settings === 'object' ? m.disk_settings : {},
    execute_settings: m.execute_settings && typeof m.execute_settings === 'object'
      ? m.execute_settings
      : {},
  };
}

/**
 * 读写 ``settings.py`` 的 ``is_enabled``（列表 / 内页开关）。
 * @returns {Promise<{ is_enabled: boolean, settings_rev: string }>}
 */
export async function setStrategyEnabled(strategyKeyOrName, enabled) {
  const current = await fetchStrategySettingsCurrent(strategyKeyOrName);
  const disk = current.disk_settings && typeof current.disk_settings === 'object'
    ? current.disk_settings
    : {};
  const next = { ...disk, is_enabled: Boolean(enabled) };
  const occupancy = await persistStrategySettings(strategyKeyOrName, next, {
    settings_rev: current.settings_rev,
  });
  return {
    is_enabled: Boolean(occupancy.disk_settings?.is_enabled ?? enabled),
    settings_rev: occupancy.settings_rev,
  };
}

/**
 * V2-03：读取策略工作台版本列表（至多 10 条）。
 * @param {string} strategyKeyOrName ``meta.key``（推荐）或 path name
 * @returns {Promise<{ versions: Array<{ version_id: string, version: number, created_at: string, updated_at: string, env_invalid: boolean, expires_soon: boolean }> }>}
 */
export async function fetchStrategyVersions(strategyKeyOrName) {
  const json = await request.getJson(
    `${apiStrategyPath(strategyKeyOrName)}/versions`,
  );
  const items = json?.message?.items ?? [];
  return {
    versions: items.map((row) => ({
      version_id: row.version_id || (row.version != null ? `v${row.version}` : ''),
      version: Number(row.version ?? 0),
      created_at: row.created_at || '',
      updated_at: row.updated_at || '',
      env_invalid: Boolean(row.env_invalid),
      expires_soon: Boolean(row.expires_soon),
      retention_max: Number(row.retention_max || 0),
    })),
  };
}

/**
 * V2-08：读取单个版本详情（与 V2-01 同形，无冷启动）。
 * @param {string} strategyKeyOrName ``meta.key``（推荐）或 path name
 * @param {string} versionId
 * @returns {Promise<{ version_id: string, settings: object }>}
 */
export async function fetchStrategyVersionDetail(strategyKeyOrName, versionId) {
  const json = await request.getJson(
    `${apiStrategyPath(strategyKeyOrName)}/version/${encodeURIComponent(versionId)}`,
  );
  const m = json?.message || {};
  return {
    version_id: m.version_id || versionId,
    settings: m.settings || {},
    disk_settings: m.disk_settings && typeof m.disk_settings === 'object'
      ? m.disk_settings
      : {},
    effective_settings: m.effective_settings && typeof m.effective_settings === 'object'
      ? m.effective_settings
      : {},
    execute_settings: m.execute_settings && typeof m.execute_settings === 'object'
      ? m.execute_settings
      : {},
    settings_rev: String(m.settings_rev || ''),
    step_status: m.step_status,
    result_report: m.result_report,
    execution_panel: m.execution_panel ?? null,
    env_invalid: Boolean(m.env_invalid),
  };
}

/**
 * 恢复历史版本到工作台：无单独写库 restore；以 **V2-08** 快照正文为准。
 * 与 ``GET …/{strategy}/version/latest`` 正文同形（冷启动仅 latest 有合成行）。
 * @param {string} strategyKeyOrName
 * @param {string} versionId
 * @returns {Promise<{ restored: boolean, version_id: string, detail: object }>}
 */
export async function restoreStrategyVersion(strategyKeyOrName, versionId) {
  const detail = await fetchStrategyVersionDetail(strategyKeyOrName, versionId);
  return {
    restored: true,
    version_id: versionId,
    detail,
  };
}

/**
 * V2-12：删除一份 simulation version 产物（目录 + registry），不改 settings.py。
 * @param {string} strategyKeyOrName
 * @param {string} versionId
 */
export async function deleteStrategyVersion(strategyKeyOrName, versionId) {
  const json = await request.deleteJson(
    `${apiStrategyPath(strategyKeyOrName)}/version/${encodeURIComponent(versionId)}/cache`,
  );
  const m = json?.message || {};
  return {
    deleted: Boolean(m.deleted),
    version_id: m.version_id || versionId,
    strategy_name: m.strategy_name || '',
  };
}

/**
 * V2-05：启动 run（路径上的 ``step`` 为用户点击步；实际子步骤链见响应 ``steps`` / ``resolved_chain``，由后端 ``plan_schema`` 规划）。
 * @param {string} strategyName
 * @param {'enum'|'price'|'portfolio'} targetStep
 * @param {object=} settings
 */
export async function startStrategyRun(strategyName, targetStep, settings, options = {}) {
  const forceRefresh = Boolean(options?.force_refresh);
  const body = {
    settings: settings && typeof settings === 'object' ? settings : {},
    force_refresh: forceRefresh,
  };
  if (options?.settings_rev != null) body.settings_rev = String(options.settings_rev);
  if (options?.force_settings_write) body.force_settings_write = true;
  const headers = {};
  if (options?.settings_rev) headers['If-Match'] = String(options.settings_rev);
  const json = await request.postJson(
    `${apiStrategyPath(strategyName)}/${encodeURIComponent(targetStep)}/run`,
    { body, headers },
  );
  const m = json?.message || {};
  if (m.queued) {
    return {
      queued: true,
      job_id: String(m.job_id || ''),
      reason: String(m.reason || '已加入管道队列').trim(),
      settings_rev: String(m.settings_rev || ''),
    };
  }
  if (!m.is_triggered) {
    const reason = m.reason;
    throw new Error(typeof reason === 'string' ? reason : '启动失败');
  }
  const jid = m.job_id || '';
  const steps = Array.isArray(m.steps) ? m.steps : [];
  const resolved_chain = steps.map((row) => String(row.step_name || '').trim()).filter(Boolean);
  return {
    run_id: m.run_id || jid,
    job_id: jid,
    steps,
    resolved_chain: resolved_chain.length ? resolved_chain : [targetStep],
    settings_rev: String(m.settings_rev || ''),
  };
}

/**
 * V2-07：步骤报告。
 * GET /api/v1/strategy/:strategy_key_or_name/report/:step/:version_id
 * @param {string} strategyKeyOrName
 * @param {'enum'|'price'|'portfolio'} step
 * @param {string} versionId
 * @returns {Promise<{ report: object, version_id: string, step: string }>}
 */
export async function fetchStrategyStepReport(strategyKeyOrName, step, versionId) {
  const base = apiStrategyPath(strategyKeyOrName);
  const vid = encodeURIComponent(String(versionId || '').trim());
  if (!base || !vid) {
    throw new Error('缺少 strategy_key_or_name 或 version_id');
  }
  const url = `${base}/report/${encodeURIComponent(step)}/${vid}`;
  const json = await request.getJson(url);
  const m = json?.message || {};
  return {
    report: m.report && typeof m.report === 'object' ? m.report : {},
    version_id: String(m.version_id || versionId || '').trim(),
    step: String(m.step || step || '').trim(),
  };
}

/**
 * V2-07b：机会盘点逐股 ref（``entity_list.json``）。成功时 ``message.stock_ref`` 可为 ``null``（磁盘已清理），
 * 此时 ``stock_ref_available === false``；仅快照不存在时 HTTP 非 2xx。
 * GET /api/v1/strategy/:strategy_key_or_name/report/:step/:version_id/ref
 * @param {string} strategyKeyOrName
 * @param {'enum'|'price'|'portfolio'} step
 * @param {string} versionId
 * @returns {Promise<object|null>}
 */
/**
 * V2-07c：单股 K 线 + 步骤 markers。
 * GET /api/v1/strategy/:strategy_key_or_name/report/:step/:version_id/stock/:stock_id
 */
export async function fetchStrategyStockDetail(strategyKeyOrName, step, versionId, stockId) {
  const base = apiStrategyPath(strategyKeyOrName);
  const vid = encodeURIComponent(String(versionId || '').trim());
  const code = encodeURIComponent(String(stockId || '').trim());
  if (!base || !vid || !code) {
    throw new Error('缺少 strategy_key_or_name、version_id 或 stock_id');
  }
  const url = `${base}/report/${encodeURIComponent(step)}/${vid}/stock/${code}`;
  const json = await request.getJson(url);
  return json?.message || {};
}

export async function fetchStrategyStepReportRef(strategyKeyOrName, step, versionId) {
  const base = apiStrategyPath(strategyKeyOrName);
  const vid = encodeURIComponent(String(versionId || '').trim());
  if (!base || !vid) {
    throw new Error('缺少 strategy_key_or_name 或 version_id');
  }
  const url = `${base}/report/${encodeURIComponent(step)}/${vid}/ref`;
  const json = await request.getJson(url);
  return json?.message || {};
}

/**
 * V2-06b：整次 run 进度（``strategy_pipeline_v1``）。
 * @param {string} strategyName
 * @param {string} jobId
 */
export async function fetchStrategyRunProgress(strategyName, jobId) {
  const json = await request.getJson(
    `${apiStrategyPath(strategyName)}/run/progress?job_id=${encodeURIComponent(jobId)}`,
    { timeoutMs: HTTP_TIMEOUT_MS.POLL_HEAVY },
  );
  return json?.message || null;
}

/**
 * 将 ``GET …/run/progress``（``strategy_pipeline_v1``）映射为执行面板字段。
 * @param {object|null} envelope
 */
export function mapWorkbenchRunProgressToPanel(envelope) {
  if (!envelope || typeof envelope !== 'object') {
    return {
      run_id: '',
      step_status_merge: {},
      step_progress: {},
      running_step: '',
      progress_pct: 0,
      progress_label: '',
      progress_stage_label: '',
      progress_counter_text: '',
      state: 'failed',
      version_id: '',
      fail_reason: '无编排进度数据',
    };
  }

  const pipeline = String(envelope.pipeline_name || '').trim();
  const status = String(envelope.status || envelope.phase || '').trim().toLowerCase();
  const pctRaw = Number(envelope.progress);
  const pct = Number.isFinite(pctRaw) ? Math.min(100, Math.max(0, pctRaw)) : 0;

  let panelStatus = 'idle';
  if (status === 'queued' || status === 'pending') panelStatus = 'pending';
  else if (status === 'running') panelStatus = 'running';
  else if (status === 'completed') panelStatus = 'done';
  else if (status === 'failed' || status === 'cancelled') panelStatus = 'failed';

  const step_status_merge = {};
  const step_progress = {};
  if (pipeline === 'enum' || pipeline === 'price' || pipeline === 'portfolio') {
    step_status_merge[pipeline] = panelStatus;
    step_progress[pipeline] = pct;
  }

  let state = 'running';
  if (panelStatus === 'failed') state = 'failed';
  else if (panelStatus === 'done') state = 'done';

  const curStep = envelope.step && typeof envelope.step === 'object' ? envelope.step : null;
  const progress_label = String(envelope.pipeline_description || '').trim()
    || ({
      enum: '机会盘点',
      price: '价格回测',
      portfolio: '投资模拟',
    }[pipeline] || '');
  const progress_stage_label = curStep
    ? String(curStep.description || curStep.name || '').trim()
    : '';

  let progress_counter_text = '';
  const counters = curStep?.counters;
  if (counters && typeof counters === 'object') {
    const done = counters.done;
    const total = counters.total;
    if (done != null && total != null && String(total) !== '') {
      progress_counter_text = `${done}/${total}`;
    }
  }

  const result = envelope.result && typeof envelope.result === 'object' ? envelope.result : {};
  const version_id = normalizeWorkbenchVersionId(result.version_id);
  let fail_reason = '';
  if (state === 'failed') {
    fail_reason = String(envelope.error || result.message || '').trim();
  }

  return {
    run_id: String(envelope.run_id || envelope.pipeline_id || envelope.job_id || '').trim(),
    step_status_merge,
    step_progress,
    running_step: (panelStatus === 'running' || panelStatus === 'pending') ? pipeline : '',
    progress_pct: state === 'done' ? 100 : pct,
    progress_label,
    progress_stage_label,
    progress_counter_text,
    state,
    version_id,
    fail_reason,
  };
}

/**
 * 轮询 run 进度（``strategy_pipeline_v1``）。
 * @param {string} strategyName
 * @param {string} jobId
 */
export async function fetchStrategyRunStatus(strategyName, jobId) {
  const envelope = await fetchStrategyRunProgress(strategyName, jobId);
  if (!envelope) {
    return {
      run_id: jobId,
      progress_pct: 0,
      state: 'failed',
      running_step: '',
      step_status_merge: {},
      fail_reason: '无编排进度数据',
    };
  }
  return mapWorkbenchRunProgressToPanel(envelope);
}

/**
 * A1-00：归因按钮显隐 / enable。
 * GET /api/v1/strategy/:key/:step/attribute/status
 * @param {string} strategyName
 * @param {'enum'|'price'|'portfolio'} step
 */
export async function fetchAttributeStatus(strategyName, step) {
  const base = apiStrategyPath(strategyName);
  if (!base) throw new Error('缺少 strategy_key_or_name');
  const json = await request.getJson(
    `${base}/${encodeURIComponent(step)}/attribute/status`,
  );
  const m = json?.message || {};
  return {
    step: String(m.step || step || '').trim(),
    visible: Boolean(m.visible),
    enabled: Boolean(m.enabled),
    reason: String(m.reason || '').trim(),
    tooltip: String(m.tooltip || '').trim(),
    example_path: String(m.example_path || '').trim(),
    has_primary: Boolean(m.has_primary),
    config_ok: Boolean(m.config_ok),
    last_group_id: m.last_group_id != null ? String(m.last_group_id).trim() : '',
  };
}

/**
 * A1-01：启动本层归因。
 * POST /api/v1/strategy/:key/:step/attribute/run
 * @param {string} strategyName
 * @param {'enum'|'price'|'portfolio'} step
 * @param {{ force_refresh?: boolean }} [options]
 */
export async function startAttributeRun(strategyName, step, options = {}) {
  const base = apiStrategyPath(strategyName);
  if (!base) throw new Error('缺少 strategy_key_or_name');
  const json = await request.postJson(
    `${base}/${encodeURIComponent(step)}/attribute/run`,
    { body: { force_refresh: Boolean(options?.force_refresh) } },
  );
  const m = json?.message || {};
  if (m.queued) {
    return {
      queued: true,
      job_id: String(m.job_id || '').trim(),
      reason: String(m.reason || '已加入管道队列').trim(),
    };
  }
  if (!m.is_triggered) {
    const reason = m.reason;
    throw new Error(typeof reason === 'string' ? reason : '启动归因失败');
  }
  const jid = String(m.job_id || '').trim();
  return {
    queued: false,
    run_id: String(m.run_id || jid).trim(),
    job_id: jid,
    pipeline_name: String(m.pipeline_name || step).trim(),
    pipeline_kind: String(m.pipeline_kind || 'attribute').trim(),
    pipeline_description: String(m.pipeline_description || '').trim(),
  };
}

/**
 * A1-02：归因进度（对标 V2-06b）。
 * @param {string} strategyName
 * @param {string} jobId
 */
export async function fetchAttributeRunProgress(strategyName, jobId) {
  const json = await request.getJson(
    `${apiStrategyPath(strategyName)}/attribute/run/progress?job_id=${encodeURIComponent(jobId)}`,
    { timeoutMs: HTTP_TIMEOUT_MS.POLL_HEAVY },
  );
  return json?.message || null;
}

/**
 * 轮询归因进度 → 面板字段；完成时附带 ``group_id``。
 * @param {string} strategyName
 * @param {string} jobId
 */
export async function fetchAttributeRunStatus(strategyName, jobId) {
  const envelope = await fetchAttributeRunProgress(strategyName, jobId);
  if (!envelope) {
    return {
      run_id: jobId,
      progress_pct: 0,
      state: 'failed',
      running_step: '',
      fail_reason: '无归因进度数据',
      group_id: '',
      headline: '',
    };
  }
  const mapped = mapWorkbenchRunProgressToPanel(envelope);
  const result = envelope.result && typeof envelope.result === 'object' ? envelope.result : {};
  return {
    ...mapped,
    group_id: String(result.group_id || '').trim(),
    headline: String(result.headline || '').trim(),
    task_dir: String(result.task_dir || '').trim(),
  };
}

/**
 * A1-04：读取战役归因报告。
 * GET /api/v1/strategy/:key/attribute/report/:step/:group_id
 * @param {string} strategyName
 * @param {'enum'|'price'|'portfolio'} step
 * @param {string} groupId
 */
export async function fetchAttributeReport(strategyName, step, groupId) {
  const base = apiStrategyPath(strategyName);
  const gid = encodeURIComponent(String(groupId || '').trim());
  if (!base || !gid) {
    throw new Error('缺少 strategy_key_or_name 或 group_id');
  }
  const json = await request.getJson(
    `${base}/attribute/report/${encodeURIComponent(step)}/${gid}`,
  );
  return json?.message || {};
}

/**
 * 滚动对照按钮是否可点。
 * GET /api/v1/strategy/:key/rolling/status
 * @param {string} strategyName
 */
export async function fetchRollingStatus(strategyName) {
  const base = apiStrategyPath(strategyName);
  if (!base) throw new Error('缺少 strategy_key_or_name');
  const json = await request.getJson(`${base}/rolling/status`);
  const m = json?.message || {};
  return {
    enabled: Boolean(m.enabled),
    reason: String(m.reason || '').trim(),
    tooltip: String(m.tooltip || '').trim(),
    has_report: Boolean(m.has_report),
    parent_version_id: String(m.parent_version_id || '').trim(),
    window_count: Number(m.window_count || 0),
  };
}

/**
 * 启动滚动对照。
 * POST /api/v1/strategy/:key/rolling/run
 * @param {string} strategyName
 * @param {{ force_refresh?: boolean }} [options]
 */
export async function startRollingRun(strategyName, options = {}) {
  const base = apiStrategyPath(strategyName);
  if (!base) throw new Error('缺少 strategy_key_or_name');
  const json = await request.postJson(
    `${base}/rolling/run`,
    { body: { force_refresh: Boolean(options?.force_refresh) } },
  );
  const m = json?.message || {};
  if (m.queued) {
    return {
      queued: true,
      job_id: String(m.job_id || '').trim(),
      reason: String(m.reason || '已加入管道队列').trim(),
    };
  }
  if (!m.is_triggered) {
    const reason = m.reason;
    throw new Error(typeof reason === 'string' ? reason : '启动滚动对照失败');
  }
  const jid = String(m.job_id || '').trim();
  return {
    queued: false,
    run_id: String(m.run_id || jid).trim(),
    job_id: jid,
    pipeline_name: String(m.pipeline_name || 'rolling').trim(),
    pipeline_kind: String(m.pipeline_kind || 'rolling').trim(),
    pipeline_description: String(m.pipeline_description || '').trim(),
  };
}

/**
 * 轮询滚动对照进度。
 * @param {string} strategyName
 * @param {string} jobId
 */
export async function fetchRollingRunStatus(strategyName, jobId) {
  const json = await request.getJson(
    `${apiStrategyPath(strategyName)}/rolling/run/progress?job_id=${encodeURIComponent(jobId)}`,
    { timeoutMs: HTTP_TIMEOUT_MS.POLL_HEAVY },
  );
  const envelope = json?.message || null;
  if (!envelope) {
    return {
      run_id: jobId,
      progress_pct: 0,
      state: 'failed',
      fail_reason: '无滚动进度数据',
      progress_label: '',
      progress_stage_label: '',
      progress_counter_text: '',
    };
  }
  return mapWorkbenchRunProgressToPanel(envelope);
}

/**
 * 读取当前主 version 的滚动报告。
 * GET /api/v1/strategy/:key/rolling/report
 * @param {string} strategyName
 */
export async function fetchRollingReport(strategyName) {
  const base = apiStrategyPath(strategyName);
  if (!base) throw new Error('缺少 strategy_key_or_name');
  const json = await request.getJson(`${base}/rolling/report`);
  return json?.message || {};
}

/**
 * 资金分配模式选项 + 联动字段 profile（`portfolio.allocation.mode`）。
 * @returns {Promise<{ options: StrategySettingOption[], profiles: Record<string, StrategySettingProfile> }>}
 */
export async function fetchCapitalAllocationModeConfig() {
  const json = await request.getJson(API_SETTINGS_PORTFOLIO);
  const items = json?.message?.items ?? [];
  return {
    options: items.map((row) => ({
      value: row.value,
      label: row.label,
      tooltip: row.tooltip || '',
    })),
    profiles: {},
  };
}

/**
 * 采样策略选项 + 联动字段 profile（`sampling.strategy`）。
 * @returns {Promise<{ options: StrategySettingOption[], profiles: Record<string, StrategySettingProfile> }>}
 */
export async function fetchSamplingStrategyConfig() {
  const json = await request.getJson(API_SETTINGS_SAMPLING);
  const items = json?.message?.items ?? [];
  return {
    options: items.map((row) => ({
      value: row.value,
      label: row.label,
      tooltip: row.tooltip || '',
    })),
    profiles: {},
  };
}

/**
 * 回测模板选项 + defaults（嵌套 ``{ tradability: {...} }``，供 assumption 合并）。
 * @returns {Promise<{ options: StrategySettingOption[], profiles: Record<string, object> }>}
 */
export async function fetchSimulationTemplateConfig() {
  const json = await request.getJson(API_SETTINGS_SIMULATION);
  const items = json?.message?.items ?? [];
  const profiles = {};
  items.forEach((row) => {
    if (row?.value && row?.defaults && typeof row.defaults === 'object') {
      profiles[row.value] = row.defaults;
    }
  });
  return {
    options: items.map((row) => ({
      value: row.value,
      label: row.label,
      tooltip: row.tooltip || '',
    })),
    profiles,
  };
}

/**
 * ``simulation.risk_control.skip_enter_when`` 可勾选标签（``st`` / ``star_st``）。
 * GET /api/v1/strategy/settings/risk-control
 * @returns {Promise<StrategySettingOption[]>}
 */
export async function fetchSkipInvestmentWhenOptions() {
  const json = await request.getJson(API_SETTINGS_RISK_CONTROL);
  const items = json?.message?.items ?? [];
  return items.map((row) => ({
    value: row.value,
    label: row.label,
    tooltip: row.tooltip || '',
  }));
}

/**
 * 市场规则可选 id（系统默认 / 策略 settings.market_id）
 * @returns {Promise<StrategySettingOption[]>}
 */
export async function fetchMarketRulesOptions() {
  const json = await request.getJson(API_SETTINGS_MARKET_RULES);
  const items = json?.message?.items ?? [];
  return items.map((row) => ({
    value: row.value,
    label: row.label,
    pnl_color_rule: row.pnl_color_rule || '',
    fee_components: Array.isArray(row.fee_components) ? row.fee_components : [],
  }));
}

const API_STRATEGY_PACKAGE_IMPORT = `${API_VERSION_PREFIX}/strategy/package/import`;
const API_STRATEGY_PACKAGE_IMPORT_PREVIEW = `${API_VERSION_PREFIX}/strategy/package/import/preview`;
const API_STRATEGY_PACKAGE_EXPORT = (strategyKeyOrName) =>
  `${apiStrategyPath(strategyKeyOrName)}/package/export`;
const API_STRATEGY_FOLDER_REVEAL = (strategyKeyOrName) =>
  `${apiStrategyPath(strategyKeyOrName)}/folder/reveal`;

/**
 * 在运行 BFF 的机器上打开策略目录（Finder / Explorer）。
 * POST /api/v1/strategy/:strategy_key_or_name/folder/reveal
 */
export async function revealStrategyFolder(strategyKeyOrName) {
  const json = await request.postJson(API_STRATEGY_FOLDER_REVEAL(strategyKeyOrName));
  return json?.message || {};
}

/**
 * 下载策略交流包（V2-13）：`GET /api/v1/strategy/:strategy_key_or_name/package/export`
 * @param {string} strategyKeyOrName ``settings.meta.key`` 或 path name
 * @param {{ scope?: 'bundle'|'strategy' }} [options]
 */
export async function downloadStrategyPackage(strategyKeyOrName, { scope = 'bundle' } = {}) {
  const params = new URLSearchParams({ scope });
  const url = `${API_STRATEGY_PACKAGE_EXPORT(strategyKeyOrName)}?${params.toString()}`;
  const { blob, response } = await request.getBlob(url, {
    timeoutMs: HTTP_TIMEOUT_MS.LONG,
  });
  let filename = `${strategyKeyOrName}-strategy.zip`;
  const cd = response.headers.get('Content-Disposition') || '';
  const match = /filename\*?=(?:UTF-8''|utf-8'')?["']?([^"';]+)/i.exec(cd);
  if (match?.[1]) {
    try {
      filename = decodeURIComponent(match[1].trim());
    } catch {
      filename = match[1].trim();
    }
  }
  const href = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = href;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(href);
}

/**
 * 策略包导入预览（V2-14）
 * @param {File} file
 * @param {{ policy?: 'reject'|'skip_existing'|'overwrite' }} [options]
 */
export async function previewStrategyPackageImport(file, { policy = 'reject' } = {}) {
  const fd = new FormData();
  fd.append('file', file);
  const params = new URLSearchParams({ policy });
  const url = `${API_STRATEGY_PACKAGE_IMPORT_PREVIEW}?${params.toString()}`;
  const json = await request.postForm(url, {
    body: fd,
    timeoutMs: HTTP_TIMEOUT_MS.LONG,
  });
  return json.message;
}

/**
 * 策略包导入（V2-15）
 * @param {File} file
 * @param {{ policy?: 'reject'|'skip_existing'|'overwrite' }} [options]
 */
export async function importStrategyPackage(file, { policy = 'reject' } = {}) {
  const fd = new FormData();
  fd.append('file', file);
  const params = new URLSearchParams({ policy });
  const url = `${API_STRATEGY_PACKAGE_IMPORT}?${params.toString()}`;
  const json = await request.postForm(url, {
    body: fd,
    timeoutMs: HTTP_TIMEOUT_MS.LONG,
  });
  return json.message;
}
