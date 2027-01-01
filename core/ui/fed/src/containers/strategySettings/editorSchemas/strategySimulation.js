import { applySchemaT } from './schemaLocale';
import { toYyyymmdd } from 'service/format/formatDateTime';

function parseNumber(raw) {
  if (raw === '' || raw === null || raw === undefined) return '';
  const n = Number(raw);
  return Number.isNaN(n) ? '' : n;
}

const TEMPLATE_DEFAULT = 'standard';

function buildSimulationTemplateMeta(t) {
  return {
    standard: {
      label: applySchemaT(t, 'ui.strategy.schema.sim.tpl.standard', '标准'),
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.sim.tpl.standard_tip',
        '日常回测默认；触及限价进场、常见涨跌停限制。不知道选什么就用这个。',
      ),
    },
    strict: {
      label: applySchemaT(t, 'ui.strategy.schema.sim.tpl.strict', '严格'),
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.sim.tpl.strict_tip',
        '更贴近现实；在标准基础上，超参与率时整笔跳过。',
      ),
    },
    ideal: {
      label: applySchemaT(t, 'ui.strategy.schema.sim.tpl.ideal', '理想'),
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.sim.tpl.ideal_tip',
        '少市场摩擦的对照组；允许涨跌停成交。',
      ),
    },
    extreme: {
      label: applySchemaT(t, 'ui.strategy.schema.sim.tpl.extreme', '极值压力'),
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.sim.tpl.extreme_tip',
        '压力测试；进场用次日开盘等更乐观口径，结果通常更差。',
      ),
    },
    custom: {
      label: applySchemaT(t, 'ui.strategy.schema.sim.tpl.custom', '自定义'),
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.sim.tpl.custom_tip',
        '自行配置盯价 / 进出价 / 滑点 / 贴板等；熟悉成交假设时使用。',
      ),
    },
  };
}

function buildDefaultSkipEnterWhenOptions(t) {
  return [
    {
      value: 'st',
      label: applySchemaT(t, 'ui.strategy.schema.sim.skip.st', 'ST'),
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.sim.skip.st_tip',
        '触发日处于 ST（含 SST）时，机会盘点、价格回测与投资模拟均跳过该机会。',
      ),
    },
    {
      value: 'star_st',
      label: applySchemaT(t, 'ui.strategy.schema.sim.skip.star_st', '*ST'),
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.sim.skip.star_st_tip',
        '触发日处于 *ST（含 S*ST）时，机会盘点、价格回测与投资模拟均跳过该机会。',
      ),
    },
  ];
}

const KNOWN_STATUS_TAGS = new Set(['st', 'star_st']);

function buildExecutionModeOptions(t) {
  return [
    {
      label: applySchemaT(t, 'ui.strategy.schema.sim.exec.entity', '各股独立推进'),
      value: 'entity_based',
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.sim.exec.entity_tip',
        '股票之间没有依赖关系，例如只回溯或对比自身历史；各股可独立推进。',
      ),
    },
    {
      label: applySchemaT(t, 'ui.strategy.schema.sim.exec.slice', '所有股票统一日历推进'),
      value: 'slice_based',
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.sim.exec.slice_tip',
        '股票之间有依赖，例如全市场排序、横截面对比等，需按统一日历推进。',
      ),
    },
  ];
}

function buildMonitorPriceOptions(t) {
  return [
    {
      label: applySchemaT(t, 'ui.strategy.schema.sim.price.close', '收盘价'),
      value: 'close',
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.sim.price.monitor_close_tip',
        '持仓期间用当日收盘价判断止盈、止损与到期等目标。',
      ),
    },
  ];
}

function buildEnterPriceOptions(t) {
  return [
    {
      label: applySchemaT(t, 'ui.strategy.schema.sim.price.touch', '触及限价'),
      value: 'touch',
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.sim.price.touch_tip',
        '按限价触及语义进场（更贴近实盘）。',
      ),
    },
    {
      label: applySchemaT(t, 'ui.strategy.schema.sim.price.next_open', '次日开盘'),
      value: 'next_open',
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.sim.price.next_open_enter_tip',
        '信号确认后，在下一根 K 线开盘价成交。',
      ),
    },
    {
      label: applySchemaT(t, 'ui.strategy.schema.sim.price.open', '开盘价'),
      value: 'open',
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.sim.price.open_enter_tip',
        '按信号对应 K 线的开盘价作为理论进场价。',
      ),
    },
    {
      label: applySchemaT(t, 'ui.strategy.schema.sim.price.close', '收盘价'),
      value: 'close',
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.sim.price.close_enter_tip',
        '按信号对应 K 线的收盘价作为理论进场价。',
      ),
    },
  ];
}

function buildExitPriceOptions(t) {
  return [
    {
      label: applySchemaT(t, 'ui.strategy.schema.sim.price.close', '收盘价'),
      value: 'close',
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.sim.price.close_exit_tip',
        '按信号对应 K 线的收盘价作为理论出场价。',
      ),
    },
    {
      label: applySchemaT(t, 'ui.strategy.schema.sim.price.open', '开盘价'),
      value: 'open',
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.sim.price.open_exit_tip',
        '按信号对应 K 线的开盘价作为理论出场价。',
      ),
    },
    {
      label: applySchemaT(t, 'ui.strategy.schema.sim.price.next_open', '次日开盘'),
      value: 'next_open',
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.sim.price.next_open_exit_tip',
        '在下一根 K 线开盘价出场。',
      ),
    },
    {
      label: applySchemaT(t, 'ui.strategy.schema.sim.price.high', '最高价'),
      value: 'high',
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.sim.price.high_tip',
        '按当日最高价近似出场。',
      ),
    },
    {
      label: applySchemaT(t, 'ui.strategy.schema.sim.price.low', '最低价'),
      value: 'low',
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.sim.price.low_tip',
        '按当日最低价近似出场。',
      ),
    },
  ];
}

function buildNoNextTickOptions(t) {
  return [
    {
      label: applySchemaT(t, 'ui.strategy.schema.sim.edge.use_last_close', '用信号日收盘价代替'),
      value: 'use_last_close',
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.sim.edge.use_last_close_tip',
        '样本最后一根 K 线无法取得次日价时，用当日收盘价完成记账。',
      ),
    },
    {
      label: applySchemaT(t, 'ui.strategy.schema.sim.edge.skip_trade', '放弃该笔'),
      value: 'skip_trade',
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.sim.edge.skip_trade_tip',
        '无法取得下一根 K 线时，跳过该笔进场或出场，不记入成交。',
      ),
    },
  ];
}

function buildDelistedExitPriceOptions(t) {
  return [
    {
      label: applySchemaT(t, 'ui.strategy.schema.sim.delist.last_close', '最后可交易收盘'),
      value: 'last_tradable_close',
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.sim.delist.last_close_tip',
        '退市强平时使用最后可交易日收盘价。',
      ),
    },
    {
      label: applySchemaT(t, 'ui.strategy.schema.sim.delist.same_close', '触发当日收盘'),
      value: 'same_tick_close',
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.sim.delist.same_close_tip',
        '退市强平时使用触发当日收盘价。',
      ),
    },
  ];
}

function buildParticipationOnExceedOptions(t) {
  return [
    {
      label: applySchemaT(t, 'ui.strategy.schema.sim.part.clip', '缩量成交'),
      value: 'clip',
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.sim.part.clip_tip',
        '计划股数超过当日成交量×参与率时，按上限向下取整到最小交易单位后成交。',
      ),
    },
    {
      label: applySchemaT(t, 'ui.strategy.schema.sim.part.skip', '跳过'),
      value: 'skip',
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.sim.part.skip_tip',
        '计划股数超过参与率上限时，整笔买卖跳过。',
      ),
    },
  ];
}

function resolveTemplateOptions(simulationTemplateOptions, t) {
  const meta = buildSimulationTemplateMeta(t);
  const defaults = Object.entries(meta).map(([value, row]) => ({ value, ...row }));
  const raw = Array.isArray(simulationTemplateOptions) && simulationTemplateOptions.length > 0
    ? simulationTemplateOptions
    : defaults;
  return raw
    .filter((row) => row?.value && row.value !== 'none')
    .map((row) => {
      const known = meta[row.value];
      if (known) {
        return {
          value: row.value,
          label: known.label,
          tooltip: row.tooltip || known.tooltip,
        };
      }
      return {
        value: row.value,
        label: row.label,
        tooltip: row.tooltip || '',
      };
    });
}

function resolveSkipEnterWhenOptions(skipEnterWhenOptions, t) {
  const defaults = buildDefaultSkipEnterWhenOptions(t);
  const raw = Array.isArray(skipEnterWhenOptions) && skipEnterWhenOptions.length > 0
    ? skipEnterWhenOptions
    : defaults;
  return raw.map((row) => {
    const known = defaults.find((d) => d.value === row.value);
    return {
      value: row.value,
      label: known ? known.label : (row.label || row.value),
      tooltip: row.tooltip || (known ? known.tooltip : ''),
    };
  });
}

export function normalizeSkipEnterWhen(raw) {
  if (!Array.isArray(raw)) return [];
  const out = [];
  raw.forEach((item) => {
    const tag = typeof item === 'object' && item
      ? String(item.status || item.name || '').trim().toLowerCase()
      : String(item || '').trim().toLowerCase();
    if (!KNOWN_STATUS_TAGS.has(tag) || out.includes(tag)) return;
    out.push(tag);
  });
  return out;
}


function ensureDict(value) {
  return value && typeof value === 'object' && !Array.isArray(value) ? { ...value } : {};
}

function mergeTradabilityDefaults(target, defaults) {
  const next = ensureDict(target);
  const src = ensureDict(defaults);
  if (src.slippage && typeof src.slippage === 'object') {
    next.slippage = { ...src.slippage, ...ensureDict(next.slippage) };
  }
  if (src.edges && typeof src.edges === 'object') {
    next.edges = { ...src.edges, ...ensureDict(next.edges) };
  }
  if (src.liquidity && typeof src.liquidity === 'object') {
    next.liquidity = { ...src.liquidity, ...ensureDict(next.liquidity) };
  }
  Object.keys(src).forEach((key) => {
    if (key === 'slippage' || key === 'edges' || key === 'liquidity') return;
    if (next[key] === undefined || next[key] === null || next[key] === '') {
      next[key] = src[key];
    }
  });
  return next;
}

function resolveTemplateDefaults(template, simulationTemplateProfiles) {
  const tpl = template || TEMPLATE_DEFAULT;
  const profiles = simulationTemplateProfiles && typeof simulationTemplateProfiles === 'object'
    ? simulationTemplateProfiles
    : {};
  return profiles[tpl] || profiles.standard || {};
}

/** named 模板只读展示；custom（及历史 none）可编辑显式 tradability */
export const isExplicitTradabilityTemplate = (values) => {
  const template = values?.assumption?.template || TEMPLATE_DEFAULT;
  return template === 'custom' || template === 'none';
};

/** UI 不再暴露 none；旧配置读入时归一成 custom。 */
function coerceUiTemplate(template) {
  const tpl = String(template || '').trim() || TEMPLATE_DEFAULT;
  return tpl === 'none' ? 'custom' : tpl;
}

function ensureExplicitTradability(tradability) {
  const next = ensureDict(tradability);
  if (!next.monitor_price) next.monitor_price = 'close';
  if (!next.enter_price) next.enter_price = 'touch';
  if (!next.exit_price) next.exit_price = 'close';
  if (!next.slippage || typeof next.slippage !== 'object') {
    next.slippage = { enter_bps: 0, exit_bps: 0 };
  } else {
    if (next.slippage.enter_bps === undefined) next.slippage.enter_bps = 0;
    if (next.slippage.exit_bps === undefined) next.slippage.exit_bps = 0;
  }
  if (!next.edges || typeof next.edges !== 'object') {
    next.edges = {
      no_next_tick: 'skip_trade',
      allow_enter_at_limit_up: false,
      allow_exit_at_limit_down: false,
    };
  } else {
    if (!next.edges.no_next_tick) next.edges.no_next_tick = 'skip_trade';
    if (next.edges.allow_enter_at_limit_up === undefined) {
      next.edges.allow_enter_at_limit_up = false;
    }
    if (next.edges.allow_exit_at_limit_down === undefined) {
      next.edges.allow_exit_at_limit_down = false;
    }
  }
  if (!next.liquidity || typeof next.liquidity !== 'object') {
    next.liquidity = { max_participation_rate: 0.1, participation_on_exceed: 'clip' };
  } else {
    if (next.liquidity.max_participation_rate === undefined
      || next.liquidity.max_participation_rate === null
      || next.liquidity.max_participation_rate === '') {
      next.liquidity.max_participation_rate = 0.1;
    }
    if (!next.liquidity.participation_on_exceed) {
      next.liquidity.participation_on_exceed = 'clip';
    }
  }
  if (!next.delisted_exit_price) next.delisted_exit_price = 'last_tradable_close';
  return next;
}

function normalizeForceExitWhen(raw) {
  if (!Array.isArray(raw)) return [];
  return raw.map((item) => {
    if (typeof item === 'string') {
      const status = String(item).trim().toLowerCase();
      return status ? { status, close_invest: true, exit_ratio: '' } : null;
    }
    if (!item || typeof item !== 'object') return null;
    const status = String(item.status || '').trim().toLowerCase();
    if (!status) return null;
    const closeInvest = item.close_invest !== false;
    return {
      status,
      close_invest: closeInvest,
      exit_ratio: closeInvest
        ? ''
        : (item.exit_ratio !== undefined ? item.exit_ratio : ''),
    };
  }).filter(Boolean);
}

function forceExitDraftFromList(list) {
  const byStatus = {};
  normalizeForceExitWhen(list).forEach((row) => {
    byStatus[row.status] = row;
  });
  return {
    st: byStatus.st || { status: 'st', enabled: false, close_invest: true, exit_ratio: '' },
    star_st: byStatus.star_st || {
      status: 'star_st',
      enabled: false,
      close_invest: true,
      exit_ratio: '',
    },
  };
}

function forceExitListFromDraft(draft) {
  return ['st', 'star_st'].map((status) => {
    const row = draft?.[status];
    if (!row?.enabled) return null;
    if (row.close_invest !== false) return { status, close_invest: true };
    const payload = { status, close_invest: false };
    if (row.exit_ratio !== '' && row.exit_ratio !== undefined && row.exit_ratio !== null) {
      payload.exit_ratio = Number(row.exit_ratio);
    }
    return payload;
  }).filter(Boolean);
}

export function normalizeSimulationSettings(simulation, simulationTemplateProfiles = {}) {
  const src = ensureDict(simulation);
  const execution = ensureDict(src.execution);
  const assumption = ensureDict(src.assumption);
  const riskControl = ensureDict(src.risk_control);

  if (!assumption.template) assumption.template = TEMPLATE_DEFAULT;
  assumption.template = coerceUiTemplate(assumption.template);
  if (!execution.mode) execution.mode = 'entity_based';

  const explicit = assumption.template === 'custom';
  if (explicit) {
    assumption.tradability = ensureExplicitTradability(assumption.tradability);
  } else {
    const defaults = resolveTemplateDefaults(assumption.template, simulationTemplateProfiles);
    const defaultTradability = defaults.tradability || defaults;
    assumption.tradability = mergeTradabilityDefaults(
      assumption.tradability,
      defaultTradability,
    );
  }

  riskControl.skip_enter_when = normalizeSkipEnterWhen(riskControl.skip_enter_when);

  const forceDraft = forceExitDraftFromList(riskControl.force_exit_when);
  Object.keys(forceDraft).forEach((status) => {
    const existing = normalizeForceExitWhen(riskControl.force_exit_when)
      .find((row) => row.status === status);
    forceDraft[status] = {
      ...forceDraft[status],
      enabled: Boolean(existing),
      ...(existing || {}),
    };
  });

  return {
    execution,
    assumption,
    risk_control: {
      ...riskControl,
      force_exit_when_draft: forceDraft,
    },
    retention: src.retention && typeof src.retention === 'object' ? { ...src.retention } : undefined,
  };
}

export function resolveSimulationDisplayValue(
  simulation,
  simulationTemplateProfiles = {},
) {
  return normalizeSimulationSettings(simulation, simulationTemplateProfiles);
}

/** named 模板仅持久化 execution + assumption.template(+order) + risk_control；显式模板保留 tradability。 */
export function cleanupSimulationByTemplate(simulation) {
  const next = ensureDict(simulation);
  const execution = ensureDict(next.execution);
  const assumption = ensureDict(next.assumption);
  const riskControl = ensureDict(next.risk_control);

  if (!assumption.template) assumption.template = TEMPLATE_DEFAULT;
  assumption.template = coerceUiTemplate(assumption.template);

  const out = {
    execution: {
      ...(execution.start_date !== undefined && execution.start_date !== null && execution.start_date !== ''
        ? { start_date: toYyyymmdd(execution.start_date) }
        : {}),
      ...(execution.end_date !== undefined && execution.end_date !== null && execution.end_date !== ''
        ? { end_date: toYyyymmdd(execution.end_date) }
        : {}),
      mode: execution.mode || 'entity_based',
      ...(Array.isArray(execution.steps) && execution.steps.length > 0
        ? { steps: [...execution.steps] }
        : {}),
    },
    assumption: {
      template: assumption.template,
      ...(Array.isArray(assumption.target_check_order) && assumption.target_check_order.length > 0
        ? { target_check_order: [...assumption.target_check_order] }
        : {}),
    },
    risk_control: {
      skip_enter_when: normalizeSkipEnterWhen(riskControl.skip_enter_when),
    },
  };

  const forceList = riskControl.force_exit_when_draft
    ? forceExitListFromDraft(riskControl.force_exit_when_draft)
    : normalizeForceExitWhen(riskControl.force_exit_when).map((row) => {
      if (row.close_invest) return { status: row.status, close_invest: true };
      const payload = { status: row.status, close_invest: false };
      if (row.exit_ratio !== '' && row.exit_ratio !== undefined) {
        payload.exit_ratio = Number(row.exit_ratio);
      }
      return payload;
    });
  if (forceList.length > 0) out.risk_control.force_exit_when = forceList;

  if (riskControl.pending_enter && typeof riskControl.pending_enter === 'object') {
    out.risk_control.pending_enter = { ...riskControl.pending_enter };
  }

  if (isExplicitTradabilityTemplate({ assumption })) {
    out.assumption.tradability = ensureExplicitTradability(assumption.tradability);
  }

  if (next.retention && typeof next.retention === 'object') {
    out.retention = { ...next.retention };
  }
  return out;
}

export function buildStrategySimulationSchema(
  simulationTemplateOptions,
  skipEnterWhenOptions,
  t,
) {
  const templateOptions = resolveTemplateOptions(simulationTemplateOptions, t);
  const skipOptions = resolveSkipEnterWhenOptions(skipEnterWhenOptions, t);
  const readonlyUnlessExplicit = ({ values }) => !isExplicitTradabilityTemplate(values);

  return {
    name: 'strategySimulation',
    type: 'fieldGroup',
    label: '',
    children: [
      {
        name: 'simulation.execution',
        type: 'fieldGroup',
        label: applySchemaT(t, 'ui.strategy.schema.sim.section.time', '回测时间设置'),
        plain: true,
        tooltip: applySchemaT(
          t,
          'ui.strategy.schema.sim.section.time_tip',
          '机会盘点 / 价格回测 / 投资模拟共用的行情区间与执行模式。',
        ),
        children: [
          {
            name: 'simulation.dateRange',
            label: applySchemaT(t, 'ui.strategy.schema.sim.date_range', '时间窗口'),
            tooltip: applySchemaT(
              t,
              'ui.strategy.schema.sim.date_range_tip',
              '开始或结束留空表示由系统按可用行情边界推断（YYYYMMDD）。',
            ),
            type: 'dateRange',
            layout: 'vertical',
            startName: 'execution.start_date',
            endName: 'execution.end_date',
            startLabel: applySchemaT(t, 'ui.strategy.schema.sim.start_date', '开始日期'),
            endLabel: applySchemaT(t, 'ui.strategy.schema.sim.end_date', '结束日期'),
          },
          {
            name: 'execution.mode',
            type: 'select',
            label: applySchemaT(t, 'ui.strategy.schema.sim.exec_mode', '执行模式'),
            tooltip: applySchemaT(
              t,
              'ui.strategy.schema.sim.exec_mode_tip',
              '各股独立推进，或按统一日历推进（见选项说明）。',
            ),
            options: buildExecutionModeOptions(t),
          },
        ],
      },
      { name: 'simulation.divider.execution_risk', type: 'divider' },
      {
        name: 'simulation.riskControl',
        type: 'fieldGroup',
        label: applySchemaT(t, 'ui.strategy.schema.sim.section.risk', '风险管控'),
        plain: true,
        tooltip: applySchemaT(
          t,
          'ui.strategy.schema.sim.section.risk_tip',
          '主观风控：是否进场、持仓遇状态是否强平；不决定成交价。',
        ),
        children: [
          {
            name: 'risk_control.skip_enter_when',
            type: 'checkboxGroup',
            label: applySchemaT(
              t,
              'ui.strategy.schema.sim.skip_enter',
              '若股票处于以下状态则跳过进场：',
            ),
            tooltip: applySchemaT(
              t,
              'ui.strategy.schema.sim.skip_enter_tip',
              '勾选后，触发日处于对应股票状态的机会不会进入机会盘点结果，价格回测与投资模拟也不会进场。',
            ),
            options: skipOptions,
          },
          {
            name: 'risk_control.force_exit_when_draft.st.enabled',
            type: 'switch',
            label: applySchemaT(t, 'ui.strategy.schema.sim.force_st', '持仓遇 ST 强制出场'),
            tooltip: applySchemaT(
              t,
              'ui.strategy.schema.sim.force_st_tip',
              '持仓期间进入 ST（含 SST）时触发强平规则。',
            ),
          },
          {
            name: 'risk_control.force_exit_when_draft.st.close_invest',
            type: 'switch',
            label: applySchemaT(t, 'ui.strategy.schema.sim.force_st_close', 'ST 触发清仓'),
            tooltip: applySchemaT(
              t,
              'ui.strategy.schema.sim.force_st_close_tip',
              '开启后触发时全部卖出；关闭后可填写部分平仓比例。',
            ),
            visibleWhen: ({ values }) => Boolean(
              values?.risk_control?.force_exit_when_draft?.st?.enabled,
            ),
          },
          {
            name: 'risk_control.force_exit_when_draft.st.exit_ratio',
            type: 'number',
            label: applySchemaT(t, 'ui.strategy.schema.sim.force_st_ratio', 'ST 平仓比例'),
            tooltip: applySchemaT(
              t,
              'ui.strategy.schema.sim.force_st_ratio_tip',
              '部分卖出比例（0～1）；开启「触发清仓」时不可编辑。',
            ),
            parse: parseNumber,
            visibleWhen: ({ values }) => Boolean(
              values?.risk_control?.force_exit_when_draft?.st?.enabled,
            ),
            readonlyWhen: ({ values }) => Boolean(
              values?.risk_control?.force_exit_when_draft?.st?.close_invest,
            ),
          },
          {
            name: 'risk_control.force_exit_when_draft.star_st.enabled',
            type: 'switch',
            label: applySchemaT(t, 'ui.strategy.schema.sim.force_star', '持仓遇 *ST 强制出场'),
            tooltip: applySchemaT(
              t,
              'ui.strategy.schema.sim.force_star_tip',
              '持仓期间进入 *ST（含 S*ST）时触发强平规则。',
            ),
          },
          {
            name: 'risk_control.force_exit_when_draft.star_st.close_invest',
            type: 'switch',
            label: applySchemaT(t, 'ui.strategy.schema.sim.force_star_close', '*ST 触发清仓'),
            visibleWhen: ({ values }) => Boolean(
              values?.risk_control?.force_exit_when_draft?.star_st?.enabled,
            ),
          },
          {
            name: 'risk_control.force_exit_when_draft.star_st.exit_ratio',
            type: 'number',
            label: applySchemaT(t, 'ui.strategy.schema.sim.force_star_ratio', '*ST 平仓比例'),
            parse: parseNumber,
            visibleWhen: ({ values }) => Boolean(
              values?.risk_control?.force_exit_when_draft?.star_st?.enabled,
            ),
            readonlyWhen: ({ values }) => Boolean(
              values?.risk_control?.force_exit_when_draft?.star_st?.close_invest,
            ),
          },
        ],
      },
      { name: 'simulation.divider.risk_assumption', type: 'divider' },
      {
        name: 'simulation.assumption',
        type: 'fieldGroup',
        label: applySchemaT(t, 'ui.strategy.schema.sim.section.assumption', '回测执行假设'),
        plain: true,
        tooltip: applySchemaT(
          t,
          'ui.strategy.schema.sim.section.assumption_tip',
          '成交假设：盯盘价、进出场价、滑点、涨跌停与流动性等。',
        ),
        children: [
          {
            name: 'assumption.template',
            type: 'select',
            label: applySchemaT(t, 'ui.strategy.schema.sim.tpl', '成交假设模板'),
            tooltip: applySchemaT(
              t,
              'ui.strategy.schema.sim.tpl_tip',
              '快捷选择成交假设；选「自定义」后下方参数可编辑，命名模板下只读预览。',
            ),
            options: templateOptions,
          },
          {
            name: 'assumption.tradability.monitor_price',
            type: 'select',
            label: applySchemaT(t, 'ui.strategy.schema.sim.monitor_price', '盯盘价'),
            tooltip: applySchemaT(
              t,
              'ui.strategy.schema.sim.monitor_price_tip',
              '持仓期间用于止盈、止损、到期等目标比较的每日价格口径。',
            ),
            options: buildMonitorPriceOptions(t),
            readonlyWhen: readonlyUnlessExplicit,
          },
          {
            name: 'assumption.tradability.enter_price',
            type: 'select',
            label: applySchemaT(t, 'ui.strategy.schema.sim.enter_price', '进场价'),
            tooltip: applySchemaT(
              t,
              'ui.strategy.schema.sim.enter_price_tip',
              '执行进场时，从 K 线按何种价格语义取理论成交价。',
            ),
            options: buildEnterPriceOptions(t),
            readonlyWhen: readonlyUnlessExplicit,
          },
          {
            name: 'assumption.tradability.exit_price',
            type: 'select',
            label: applySchemaT(t, 'ui.strategy.schema.sim.exit_price', '出场价'),
            tooltip: applySchemaT(
              t,
              'ui.strategy.schema.sim.exit_price_tip',
              '执行出场时，从 K 线按何种价格语义取理论成交价。',
            ),
            options: buildExitPriceOptions(t),
            readonlyWhen: readonlyUnlessExplicit,
          },
          {
            name: 'assumption.tradability.slippage.enter_bps',
            type: 'number',
            label: applySchemaT(t, 'ui.strategy.schema.sim.slip_enter', '进场滑点'),
            tooltip: applySchemaT(
              t,
              'ui.strategy.schema.sim.slip_enter_tip',
              '在理论进场价上叠加滑点，单位为基点（万分之一，如 10 表示 0.1%）。',
            ),
            parse: parseNumber,
            readonlyWhen: readonlyUnlessExplicit,
          },
          {
            name: 'assumption.tradability.slippage.exit_bps',
            type: 'number',
            label: applySchemaT(t, 'ui.strategy.schema.sim.slip_exit', '出场滑点'),
            tooltip: applySchemaT(
              t,
              'ui.strategy.schema.sim.slip_exit_tip',
              '在理论出场价上叠加滑点，单位为基点（万分之一，如 10 表示 0.1%）。',
            ),
            parse: parseNumber,
            readonlyWhen: readonlyUnlessExplicit,
          },
          {
            name: 'assumption.tradability.edges.no_next_tick',
            type: 'select',
            label: applySchemaT(t, 'ui.strategy.schema.sim.no_next_tick', '样本末日无下一根 K 线'),
            tooltip: applySchemaT(
              t,
              'ui.strategy.schema.sim.no_next_tick_tip',
              '采样区间最后一根 K 线无法取得「次日」价格时的处理方式。',
            ),
            options: buildNoNextTickOptions(t),
            readonlyWhen: readonlyUnlessExplicit,
          },
          {
            name: 'assumption.tradability.edges.allow_enter_at_limit_up',
            type: 'switch',
            label: applySchemaT(t, 'ui.strategy.schema.sim.allow_limit_up', '涨停日允许进场'),
            tooltip: applySchemaT(
              t,
              'ui.strategy.schema.sim.allow_limit_up_tip',
              '关闭后，遇到涨停且无法按规则进场时将跳过该笔。',
            ),
            readonlyWhen: readonlyUnlessExplicit,
          },
          {
            name: 'assumption.tradability.edges.allow_exit_at_limit_down',
            type: 'switch',
            label: applySchemaT(t, 'ui.strategy.schema.sim.allow_limit_down', '跌停日允许出场'),
            tooltip: applySchemaT(
              t,
              'ui.strategy.schema.sim.allow_limit_down_tip',
              '关闭后，遇到跌停且无法按规则出场时将跳过该笔。',
            ),
            readonlyWhen: readonlyUnlessExplicit,
          },
          {
            name: 'assumption.tradability.liquidity.max_participation_rate',
            type: 'number',
            label: applySchemaT(t, 'ui.strategy.schema.sim.max_part', '最大参与率'),
            tooltip: applySchemaT(
              t,
              'ui.strategy.schema.sim.max_part_tip',
              '单笔成交不超过当日成交量（股）的该比例；默认 0.1 即 10%。',
            ),
            parse: parseNumber,
            readonlyWhen: readonlyUnlessExplicit,
          },
          {
            name: 'assumption.tradability.liquidity.participation_on_exceed',
            type: 'select',
            label: applySchemaT(t, 'ui.strategy.schema.sim.part_exceed', '超参与率时'),
            tooltip: applySchemaT(
              t,
              'ui.strategy.schema.sim.part_exceed_tip',
              '计划股数超过当日成交量×参与率时的处理方式。',
            ),
            options: buildParticipationOnExceedOptions(t),
            readonlyWhen: readonlyUnlessExplicit,
          },
          {
            name: 'assumption.tradability.delisted_exit_price',
            type: 'select',
            label: applySchemaT(t, 'ui.strategy.schema.sim.delisted_price', '退市强平定价'),
            tooltip: applySchemaT(
              t,
              'ui.strategy.schema.sim.delisted_price_tip',
              '退市强平时使用哪根 K 线定价（是否强平由风控规则决定）。',
            ),
            options: buildDelistedExitPriceOptions(t),
            readonlyWhen: readonlyUnlessExplicit,
          },
        ],
      },
    ],
  };
}

const strategySimulationSchema = buildStrategySimulationSchema();

export default strategySimulationSchema;
