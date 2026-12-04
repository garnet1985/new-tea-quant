import { applySchemaT } from './schemaLocale';

const ACTION_NONE = '';
const ACTION_SET_PROTECT_LOSS = 'set_protect_loss';
const ACTION_SET_DYNAMIC_LOSS = 'set_dynamic_loss';

function buildTakeProfitActionOptions(t) {
  return [
    { label: applySchemaT(t, 'ui.strategy.schema.goal.action.none', '不触发'), value: ACTION_NONE },
    { label: applySchemaT(t, 'ui.strategy.schema.goal.action.protect', '保本止损'), value: ACTION_SET_PROTECT_LOSS },
    { label: applySchemaT(t, 'ui.strategy.schema.goal.action.dynamic', '动态止损'), value: ACTION_SET_DYNAMIC_LOSS },
  ];
}

function buildExpirationModeOptions(t) {
  return [
    {
      label: applySchemaT(t, 'ui.strategy.schema.goal.exp.open_day', '开市日'),
      value: 'open_day',
      tooltip: applySchemaT(t, 'ui.strategy.schema.goal.exp.open_day_tip', '按开市日计数持有期（常用）。'),
    },
    {
      label: applySchemaT(t, 'ui.strategy.schema.goal.exp.trading_day', '交易日'),
      value: 'trading_day',
      tooltip: applySchemaT(t, 'ui.strategy.schema.goal.exp.trading_day_tip', '按交易日计数持有期。'),
    },
    {
      label: applySchemaT(t, 'ui.strategy.schema.goal.exp.natural_day', '自然日'),
      value: 'natural_day',
      tooltip: applySchemaT(t, 'ui.strategy.schema.goal.exp.natural_day_tip', '按自然日计数持有期。'),
    },
  ];
}

function takeProfitActionFromStage(stage) {
  const actions = Array.isArray(stage?.actions) ? stage.actions : [];
  if (actions.includes(ACTION_SET_DYNAMIC_LOSS)) return ACTION_SET_DYNAMIC_LOSS;
  if (actions.includes(ACTION_SET_PROTECT_LOSS)) return ACTION_SET_PROTECT_LOSS;
  return ACTION_NONE;
}

function takeProfitActionsFromAction(action) {
  return action ? [action] : [];
}

function toNumberOrEmpty(value, fallback = '') {
  if (value === '' || value === null || value === undefined) return fallback;
  const n = Number(value);
  return Number.isNaN(n) ? fallback : n;
}

function normalizeExpirationMode(expiration) {
  if (!expiration || typeof expiration !== 'object') return 'open_day';
  if (expiration.mode) return String(expiration.mode);
  return 'open_day';
}

/** settings 不写 name；运行期按 ratio 推断（-0.1→loss10%，0.1→win10%）。 */
function stripStageName(stage) {
  if (!stage || typeof stage !== 'object') return stage;
  const next = { ...stage };
  delete next.name;
  delete next._inferredName;
  return next;
}

/** 与 GoalSettings._to_stage_name 对齐（Python `{pct:g}`）。 */
function formatPctG(value) {
  if (!Number.isFinite(value)) return '';
  return String(Number(value.toPrecision(12)));
}

export function inferStageName(ratio, kind = 'stop_loss') {
  if (ratio === '' || ratio === null || ratio === undefined) return '';
  const n = Number(ratio);
  if (!Number.isFinite(n)) return '';
  const pct = formatPctG(Math.abs(n) * 100);
  if (kind === 'take_profit' || n > 0) return `win${pct}%`;
  if (n < 0) return `loss${pct}%`;
  return `level${pct}%`;
}

function expirationModeSummary(t) {
  return {
    trading_day: applySchemaT(t, 'ui.strategy.schema.goal.summary.trading_day', '交易日'),
    natural_day: applySchemaT(t, 'ui.strategy.schema.goal.summary.natural_day', '自然日'),
    open_day: applySchemaT(t, 'ui.strategy.schema.goal.summary.open_day', '开盘日'),
  };
}

function stageCustomKey(stage) {
  return String(stage?.custom || '').trim();
}

function isCustomStage({ item } = {}) {
  return Boolean(stageCustomKey(item));
}

function collectStageActions(stage) {
  const seen = new Set();
  const out = [];
  const raw = Array.isArray(stage?.actions) ? stage.actions : [];
  raw.forEach((item) => {
    const key = String(item || '').trim();
    if (!key || seen.has(key)) return;
    seen.add(key);
    out.push(key);
  });
  const one = String(stage?.action || '').trim();
  if (one && !seen.has(one)) out.push(one);
  return out;
}

function formatRatioPct(ratio) {
  const n = Number(ratio);
  if (!Number.isFinite(n)) return '';
  return `${formatPctG(Math.abs(n) * 100)}%`;
}

function formatExitPhrase(spec, t) {
  if (!spec || typeof spec !== 'object') return '';
  if (spec.close_invest) return applySchemaT(t, 'ui.strategy.schema.goal.summary.close', '清仓');
  const exitN = Number(spec.exit_ratio);
  if (Number.isFinite(exitN) && exitN >= 1) return applySchemaT(t, 'ui.strategy.schema.goal.summary.close', '清仓');
  if (Number.isFinite(exitN) && exitN > 0) {
    return applySchemaT(
      t,
      'ui.strategy.schema.goal.summary.sell_pct',
      '卖出 {pct}%',
      { pct: formatPctG(exitN * 100) },
    );
  }
  return '';
}

function formatActionSuffix(stage, t) {
  const actions = collectStageActions(stage);
  const bits = [];
  if (actions.includes(ACTION_SET_PROTECT_LOSS)) {
    bits.push(applySchemaT(t, 'ui.strategy.schema.goal.summary.trigger_protect', '触发保护止损'));
  }
  if (actions.includes(ACTION_SET_DYNAMIC_LOSS)) {
    bits.push(applySchemaT(t, 'ui.strategy.schema.goal.summary.trigger_dynamic', '触发动态止损'));
  }
  return bits;
}

function formatStagePhrase(stage, kind, t) {
  if (stageCustomKey(stage)) {
    const desc = String(stage?.description || '').trim()
      || applySchemaT(t, 'ui.strategy.schema.goal.summary.no_desc', '未填写说明');
    const custom = applySchemaT(t, 'ui.strategy.schema.goal.summary.custom', '（自定义）{desc}', { desc });
    return [custom, ...formatActionSuffix(stage, t)].join(' ');
  }
  const pct = formatRatioPct(stage?.ratio);
  if (!pct) return '';
  const verb = kind === 'take_profit'
    ? applySchemaT(t, 'ui.strategy.schema.goal.summary.when_profit', '当盈利')
    : applySchemaT(t, 'ui.strategy.schema.goal.summary.when_loss', '当亏损');
  const parts = [`${verb} ${pct}`];
  const exit = formatExitPhrase(stage, t);
  if (exit) parts.push(exit);
  parts.push(...formatActionSuffix(stage, t));
  return parts.join(' ');
}

function hasActiveExpiration(goal) {
  if (!goal || typeof goal !== 'object') return false;
  if (goal.expirationEnabled === false) return false;
  const exp = goal.expiration;
  if (!exp || typeof exp !== 'object') return false;
  const days = Number(exp.fixed_window_in_days);
  return Number.isFinite(days) && days > 0;
}

function formatExpirationLine(goal, t) {
  if (!hasActiveExpiration(goal)) return '';
  const days = Number(goal.expiration.fixed_window_in_days);
  const daysText = Number.isInteger(days) ? String(days) : formatPctG(days);
  const mode = String(goal.expiration.mode || 'open_day').trim().toLowerCase();
  const modes = expirationModeSummary(t);
  const label = modes[mode] || modes.open_day;
  return applySchemaT(
    t,
    'ui.strategy.schema.goal.summary.max_hold',
    '最长持有：{days} 个{mode}',
    { days: daysText, mode: label },
  );
}

function hasSideLoss(cfg) {
  if (!cfg || typeof cfg !== 'object') return false;
  if (cfg.ratio === '' || cfg.ratio == null) return false;
  return Number.isFinite(Number(cfg.ratio));
}

function formatProtectLossLine(cfg, t) {
  if (!hasSideLoss(cfg)) return '';
  const ratio = Number(cfg.ratio);
  const where = ratio === 0
    ? applySchemaT(t, 'ui.strategy.schema.goal.summary.cost', '买入成本')
    : applySchemaT(
      t,
      'ui.strategy.schema.goal.summary.cost_pct',
      '买入成本的 {pct}%',
      { pct: formatPctG((1 + ratio) * 100) },
    );
  const exit = formatExitPhrase(cfg, t) || applySchemaT(t, 'ui.strategy.schema.goal.summary.close', '清仓');
  return applySchemaT(
    t,
    'ui.strategy.schema.goal.summary.protect_line',
    '保护止损：当价格回落到{where} {exit}',
    { where, exit },
  );
}

function formatDynamicLossLine(cfg, t) {
  if (!hasSideLoss(cfg)) return '';
  const pct = formatRatioPct(cfg.ratio);
  if (!pct) return '';
  const exit = formatExitPhrase(cfg, t) || applySchemaT(t, 'ui.strategy.schema.goal.summary.close', '清仓');
  return applySchemaT(
    t,
    'ui.strategy.schema.goal.summary.dynamic_line',
    '动态止损：当价格从最高回撤 {pct} {exit}',
    { pct, exit },
  );
}

function formatSideStages(block, kind, t) {
  const stages = Array.isArray(block?.stages) ? block.stages : [];
  return stages
    .map((stage) => formatStagePhrase(stage, kind, t))
    .filter(Boolean)
    .join(applySchemaT(t, 'ui.strategy.schema.goal.summary.join', '；'));
}

/** 顶栏「目标」栏：止盈 / 止损 / 持有期排成完整句子。 */
export function formatGoalSummaryLines(goal, t) {
  if (!goal || typeof goal !== 'object') return [];
  const lines = [];
  const expirationLine = formatExpirationLine(goal, t);
  if (expirationLine) lines.push(expirationLine);
  const takeProfit = formatSideStages(goal.take_profit, 'take_profit', t);
  if (takeProfit) {
    lines.push(applySchemaT(t, 'ui.strategy.schema.goal.summary.tp_line', '止盈：{text}', { text: takeProfit }));
  }
  const stopLoss = formatSideStages(goal.stop_loss, 'stop_loss', t);
  if (stopLoss) {
    lines.push(applySchemaT(t, 'ui.strategy.schema.goal.summary.sl_line', '止损：{text}', { text: stopLoss }));
  }
  const protect = formatProtectLossLine(goal.protect_loss, t);
  if (protect) lines.push(protect);
  const dynamic = formatDynamicLossLine(goal.dynamic_loss, t);
  if (dynamic) lines.push(dynamic);
  return lines;
}

function inferredNameField(kind, t) {
  return {
    key: '_inferredName',
    type: 'display',
    label: applySchemaT(t, 'ui.strategy.schema.goal.stage_name', '阶段名称'),
    tooltip: applySchemaT(
      t,
      'ui.strategy.schema.goal.stage_name_tip',
      '由触发比例自动推断（settings 不写 name），不可编辑。',
    ),
    placeholder: ' ',
    visibleWhen: ({ item }) => !isCustomStage({ item }),
    resolve: ({ item }) => inferStageName(item?.ratio, kind),
  };
}

function customStageFields(t) {
  return [
    {
      key: 'custom',
      type: 'display',
      label: applySchemaT(t, 'ui.strategy.schema.goal.custom_rule', '自定义规则'),
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.goal.custom_rule_tip',
        'settings.py 里的 custom 钩子名，由 is_take_profit / is_stop_loss 判定。',
      ),
      placeholder: ' ',
      visibleWhen: isCustomStage,
      resolve: ({ item }) => stageCustomKey(item),
    },
    {
      key: 'description',
      type: 'text',
      label: applySchemaT(t, 'ui.strategy.schema.goal.custom_desc', '自定义说明'),
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.goal.custom_desc_tip',
        '自定义目标必须填写，会显示在策略顶栏。',
      ),
      visibleWhen: isCustomStage,
    },
  ];
}

function normalizeStage(stage) {
  const exitRatio = stage?.exit_ratio;
  const custom = stageCustomKey(stage);
  return {
    ratio: custom ? '' : toNumberOrEmpty(stage?.ratio, ''),
    custom,
    description: String(stage?.description || '').trim(),
    close_invest: Boolean(stage?.close_invest),
    exit_ratio: toNumberOrEmpty(exitRatio, ''),
    actions: Array.isArray(stage?.actions) ? stage.actions : [],
    action: takeProfitActionFromStage(stage),
  };
}

function finalizeStageForSave(stage) {
  const next = stripStageName({ ...stage });
  delete next.action;
  const custom = stageCustomKey(next);
  const description = String(next.description || '').trim();
  if (custom) {
    next.custom = custom;
    delete next.ratio;
    if (description) next.description = description;
    else delete next.description;
  } else {
    delete next.custom;
    delete next.description;
  }
  return next;
}

function hasGoalExpiration(goal) {
  return goal?.expiration != null && typeof goal.expiration === 'object';
}

export function normalizeGoalSettings(goal) {
  const expirationEnabled = hasGoalExpiration(goal);
  return {
    expirationEnabled,
    expiration: expirationEnabled
      ? {
          fixed_window_in_days: toNumberOrEmpty(goal.expiration.fixed_window_in_days, ''),
          mode: normalizeExpirationMode(goal.expiration),
        }
      : {
          fixed_window_in_days: '',
          mode: 'open_day',
        },
    stop_loss: {
      stages: Array.isArray(goal?.stop_loss?.stages)
        ? goal.stop_loss.stages.map(normalizeStage)
        : [],
    },
    take_profit: {
      stages: Array.isArray(goal?.take_profit?.stages)
        ? goal.take_profit.stages.map(normalizeStage)
        : [],
    },
    protect_loss: goal?.protect_loss
      ? {
          ratio: toNumberOrEmpty(goal.protect_loss.ratio, 0),
          close_invest: true,
        }
      : undefined,
    dynamic_loss: goal?.dynamic_loss
      ? {
          ratio: toNumberOrEmpty(goal.dynamic_loss.ratio, -0.1),
          close_invest: Boolean(goal.dynamic_loss.close_invest),
        }
      : undefined,
  };
}

function stageHasTakeProfitAction(stage, actionName) {
  if (stage?.action === actionName) return true;
  const actions = Array.isArray(stage?.actions) ? stage.actions : [];
  return actions.includes(actionName);
}

function hasTakeProfitAction(goal, actionName) {
  const stages = goal?.take_profit?.stages || [];
  return stages.some((stage) => stageHasTakeProfitAction(stage, actionName));
}

const hasProtectLossAction = ({ values }) => hasTakeProfitAction(values, ACTION_SET_PROTECT_LOSS);
const hasDynamicLossAction = ({ values }) => hasTakeProfitAction(values, ACTION_SET_DYNAMIC_LOSS);

export function applyGoalActions(goal) {
  const next = { ...(goal || {}) };
  const expirationEnabled = Boolean(next.expirationEnabled);
  const expDraft = next.expiration && typeof next.expiration === 'object'
    ? next.expiration
    : {};

  delete next.expirationEnabled;

  if (expirationEnabled) {
    const days = toNumberOrEmpty(expDraft.fixed_window_in_days, 30);
    next.expiration = {
      fixed_window_in_days: days === '' ? 30 : days,
      mode: expDraft.mode || 'open_day',
    };
  } else {
    delete next.expiration;
  }

  const hasProtect = hasTakeProfitAction(next, ACTION_SET_PROTECT_LOSS);
  const hasDynamic = hasTakeProfitAction(next, ACTION_SET_DYNAMIC_LOSS);

  if (!hasProtect) {
    delete next.protect_loss;
  } else if (!next.protect_loss) {
    next.protect_loss = { ratio: 0, close_invest: true };
  } else {
    next.protect_loss = {
      ...next.protect_loss,
      close_invest: true,
    };
  }

  if (!hasDynamic) {
    delete next.dynamic_loss;
  } else if (!next.dynamic_loss) {
    next.dynamic_loss = { ratio: -0.1, close_invest: true };
  }

  // 未配置的止盈 / 止损不要落成 ``{ stages: [] }``——后端会校验「有块则 stages 非空」；
  // 省略整块才表示「不设止盈 / 不设止损」（如演示 7a 仅止损 + 到期）。
  if (Array.isArray(next.take_profit?.stages) && next.take_profit.stages.length > 0) {
    next.take_profit = {
      ...next.take_profit,
      stages: next.take_profit.stages.map((stage) => {
        const { action, ...rest } = stage;
        return finalizeStageForSave({ ...rest, actions: takeProfitActionsFromAction(action) });
      }),
    };
  } else {
    delete next.take_profit;
  }

  if (Array.isArray(next.stop_loss?.stages) && next.stop_loss.stages.length > 0) {
    next.stop_loss = {
      ...next.stop_loss,
      stages: next.stop_loss.stages.map(({ action, ...rest }) => finalizeStageForSave(rest)),
    };
  } else {
    delete next.stop_loss;
  }

  // 股票状态风控已迁至 simulation.risk_control
  delete next.stock_status_risk_management;

  return next;
}

const goalExpirationEnabled = ({ values }) => Boolean(values?.expirationEnabled);

function buildGoalBaseFields(t) {
  return [
    {
      name: 'expirationEnabled',
      type: 'switch',
      label: applySchemaT(t, 'ui.strategy.schema.goal.exp_enabled', '开启交易时限'),
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.goal.exp_enabled_tip',
        '开启后，持有到期将强制平仓',
      ),
    },
    {
      name: 'expiration.fixed_window_in_days',
      type: 'number',
      label: applySchemaT(t, 'ui.strategy.schema.goal.exp_days', '到期窗口天数'),
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.goal.exp_days_tip',
        '持有多少天后自动平仓；计数口径见「到期计数模式」。',
      ),
      parse: (raw) => toNumberOrEmpty(raw, ''),
      visibleWhen: goalExpirationEnabled,
    },
    {
      name: 'expiration.mode',
      type: 'select',
      label: applySchemaT(t, 'ui.strategy.schema.goal.exp_mode', '到期计数模式'),
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.goal.exp_mode_tip',
        '与开市日 / 交易日 / 自然日选项说明一致。',
      ),
      options: buildExpirationModeOptions(t),
      visibleWhen: goalExpirationEnabled,
    },
  ];
}

function buildProtectLossFields(t) {
  return [
    {
      name: 'protect_loss.ratio',
      type: 'number',
      label: applySchemaT(t, 'ui.strategy.schema.goal.protect_ratio', '回撤到本金比例'),
      helperText: applySchemaT(
        t,
        'ui.strategy.schema.goal.protect_ratio_help',
        '支持小数，例如 0.02 表示达到保本目标后回撤 2% 清仓。',
      ),
      parse: (raw) => toNumberOrEmpty(raw, ''),
      visibleWhen: hasProtectLossAction,
    },
  ];
}

function buildDynamicLossFields(t) {
  return [
    {
      name: 'dynamic_loss.ratio',
      type: 'number',
      label: applySchemaT(t, 'ui.strategy.schema.goal.dynamic_ratio', '可承受最大回撤比例'),
      parse: (raw) => toNumberOrEmpty(raw, ''),
      visibleWhen: hasDynamicLossAction,
    },
    {
      name: 'dynamic_loss.close_invest',
      type: 'switch',
      label: applySchemaT(t, 'ui.strategy.schema.goal.dynamic_close', '动态止损触发清仓'),
      visibleWhen: hasDynamicLossAction,
    },
  ];
}

function buildGoalStageSchemas(t) {
  return [
    {
      key: 'stop_loss',
      title: applySchemaT(t, 'ui.strategy.schema.goal.sl_title', '止损阶段（stop_loss.stages）'),
      name: 'stop_loss.stages',
      initValue: () => ({
        ratio: '',
        close_invest: false,
        exit_ratio: '',
        actions: [],
      }),
      template: [
        inferredNameField('stop_loss', t),
        ...customStageFields(t),
        {
          key: 'ratio',
          type: 'number',
          label: applySchemaT(t, 'ui.strategy.schema.goal.trigger_ratio', '触发比例'),
          tooltip: applySchemaT(
            t,
            'ui.strategy.schema.goal.sl_ratio_tip',
            '当持仓相对买入价的盈亏达到该比例时触发本阶段（止损填负数，如 -0.1 表示亏损 10%；上方名称自动推断为 loss10%）',
          ),
          parse: (raw) => toNumberOrEmpty(raw, ''),
          visibleWhen: ({ item }) => !isCustomStage({ item }),
        },
        {
          key: 'exit_ratio',
          type: 'number',
          label: applySchemaT(t, 'ui.strategy.schema.goal.exit_ratio', '平仓比例'),
          tooltip: applySchemaT(
            t,
            'ui.strategy.schema.goal.exit_ratio_tip',
            '这个阶段完成时卖出多少仓位，用 0～1 的小数表示比例（如 0.5 表示卖出一半）',
          ),
          parse: (raw) => toNumberOrEmpty(raw, ''),
          visibleWhen: ({ item }) => !item?.close_invest,
        },
        {
          key: 'close_invest',
          type: 'switch',
          label: applySchemaT(t, 'ui.strategy.schema.goal.close_invest', '触发清仓'),
        },
      ],
    },
    {
      key: 'take_profit',
      title: applySchemaT(t, 'ui.strategy.schema.goal.tp_title', '止盈阶段（take_profit.stages）'),
      name: 'take_profit.stages',
      initValue: () => ({
        ratio: '',
        close_invest: false,
        exit_ratio: '',
        actions: [],
        action: ACTION_NONE,
      }),
      template: [
        inferredNameField('take_profit', t),
        ...customStageFields(t),
        {
          key: 'ratio',
          type: 'number',
          label: applySchemaT(t, 'ui.strategy.schema.goal.trigger_ratio', '触发比例'),
          tooltip: applySchemaT(
            t,
            'ui.strategy.schema.goal.tp_ratio_tip',
            '当持仓相对买入价的盈亏达到该比例时触发本阶段（止盈填正数，如 0.1 表示盈利 10%；上方名称自动推断为 win10%）',
          ),
          parse: (raw) => toNumberOrEmpty(raw, ''),
          visibleWhen: ({ item }) => !isCustomStage({ item }),
        },
        {
          key: 'exit_ratio',
          type: 'number',
          label: applySchemaT(t, 'ui.strategy.schema.goal.exit_ratio', '平仓比例'),
          tooltip: applySchemaT(
            t,
            'ui.strategy.schema.goal.exit_ratio_tip',
            '这个阶段完成时卖出多少仓位，用 0～1 的小数表示比例（如 0.5 表示卖出一半）',
          ),
          parse: (raw) => toNumberOrEmpty(raw, ''),
          visibleWhen: ({ item }) => !item?.close_invest,
        },
        {
          key: 'close_invest',
          type: 'switch',
          label: applySchemaT(t, 'ui.strategy.schema.goal.close_invest', '触发清仓'),
        },
        {
          key: 'action',
          type: 'select',
          label: applySchemaT(t, 'ui.strategy.schema.goal.trigger_action', '触发动作'),
          options: buildTakeProfitActionOptions(t),
        },
      ],
    },
  ];
}

function toEditorField(field) {
  return {
    name: field.name,
    type: field.type,
    label: field.label,
    tooltip: field.tooltip || '',
    description: field.helperText || field.description || '',
    parse: field.parse,
    visibleWhen: field.visibleWhen,
    readonlyWhen: field.readonlyWhen,
    options: field.options,
    multiple: field.multiple,
  };
}

function toFieldCollection(stageSchema, t) {
  return {
    name: stageSchema.name,
    type: 'fieldCollection',
    label: '',
    embedded: true,
    initValue: stageSchema.initValue,
    template: stageSchema.template,
    addLabel: applySchemaT(t, 'ui.strategy.schema.goal.add_stage', '增加阶段目标'),
    removeLabel: applySchemaT(t, 'ui.strategy.schema.goal.remove_stage', '删除阶段目标'),
    emptyText: applySchemaT(
      t,
      'ui.strategy.schema.goal.empty_stage',
      '暂无阶段目标，请点击「增加阶段目标」。',
    ),
  };
}

export function buildStrategyGoalSchema(t) {
  const goalStageSchemas = buildGoalStageSchemas(t);
  const stopLossStageSchema = goalStageSchemas.find((s) => s.key === 'stop_loss');
  const takeProfitStageSchema = goalStageSchemas.find((s) => s.key === 'take_profit');

  return {
    name: 'strategyGoal',
    type: 'fieldGroup',
    label: '',
    children: [
      {
        name: 'strategyGoal.base',
        type: 'fieldGroup',
        label: applySchemaT(t, 'ui.strategy.schema.goal.section.exp', '到期设置'),
        tooltip: applySchemaT(
          t,
          'ui.strategy.schema.goal.section.exp_tip',
          '给投资加上一个时间期限，到了时限自动结束交易，无论输赢。',
        ),
        children: buildGoalBaseFields(t).map(toEditorField),
      },
      {
        name: 'strategyGoal.stopLoss',
        type: 'fieldGroup',
        label: applySchemaT(t, 'ui.strategy.schema.goal.section.sl', '设置止损'),
        tooltip: applySchemaT(
          t,
          'ui.strategy.schema.goal.section.sl_tip',
          '设置止损目标，可以分为多个阶段。',
        ),
        children: [toFieldCollection(stopLossStageSchema, t)],
      },
      {
        name: 'strategyGoal.takeProfit',
        type: 'fieldGroup',
        label: applySchemaT(t, 'ui.strategy.schema.goal.section.tp', '设置止盈'),
        tooltip: applySchemaT(
          t,
          'ui.strategy.schema.goal.section.tp_tip',
          '设置止盈目标，可以分为多个阶段。',
        ),
        children: [toFieldCollection(takeProfitStageSchema, t)],
      },
      {
        name: 'strategyGoal.actionDerived.protectLoss',
        type: 'fieldGroup',
        label: applySchemaT(t, 'ui.strategy.schema.goal.section.protect', '保本止损设置'),
        visibleWhen: hasProtectLossAction,
        children: buildProtectLossFields(t).map(toEditorField),
      },
      {
        name: 'strategyGoal.actionDerived.dynamicLoss',
        type: 'fieldGroup',
        label: applySchemaT(t, 'ui.strategy.schema.goal.section.dynamic', '动态止损设置'),
        visibleWhen: hasDynamicLossAction,
        children: buildDynamicLossFields(t).map(toEditorField),
      },
    ],
  };
}

const strategyGoalSchema = buildStrategyGoalSchema();

export default strategyGoalSchema;
