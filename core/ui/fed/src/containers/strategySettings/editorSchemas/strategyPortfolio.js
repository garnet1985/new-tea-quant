import { applySchemaT } from './schemaLocale';

function parseNumber(raw) {
  if (raw === '' || raw === null || raw === undefined) return '';
  const n = Number(raw);
  return Number.isNaN(n) ? '' : n;
}

function parseIntNumber(raw) {
  if (raw === '' || raw === null || raw === undefined) return '';
  const n = Number(raw);
  if (Number.isNaN(n)) return '';
  return Math.trunc(n);
}

function buildAllocationModeMeta(t) {
  return {
    equal_capital: {
      label: applySchemaT(t, 'ui.strategy.schema.portfolio.mode.equal_capital', '等额资金'),
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.portfolio.mode.equal_capital_tip',
        '每个新开仓机会分配相近的现金额度（总资金 ÷ 最大持股数），股数随价格浮动。',
      ),
    },
    equal_shares: {
      label: applySchemaT(t, 'ui.strategy.schema.portfolio.mode.equal_shares', '等额股数'),
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.portfolio.mode.equal_shares_tip',
        '每个机会买入相同手数（由「每次买入手数」与市场最小交易单位决定）。',
      ),
    },
    kelly: {
      label: applySchemaT(t, 'ui.strategy.schema.portfolio.mode.kelly', '凯利公式'),
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.portfolio.mode.kelly_tip',
        '按已平仓机会的胜率和盈亏比估算仓位，再乘以「凯利折扣系数」。还没有样本时用默认资金或默认股数开仓。',
      ),
    },
    custom: {
      label: applySchemaT(t, 'ui.strategy.schema.portfolio.mode.custom', '自定义'),
      tooltip: applySchemaT(
        t,
        'ui.strategy.schema.portfolio.mode.custom_tip',
        '使用策略或引擎扩展的自定义分配逻辑（高级用法）。',
      ),
    },
  };
}

function resolveAllocationModeOptions(allocationModeOptions, t) {
  const meta = buildAllocationModeMeta(t);
  const defaults = Object.entries(meta).map(([value, row]) => ({ value, ...row }));
  const raw = Array.isArray(allocationModeOptions) && allocationModeOptions.length > 0
    ? allocationModeOptions
    : defaults;
  return raw.map((row) => {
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

export function buildStrategyPortfolioSchema(allocationModeOptions, t) {
  const modeOptions = resolveAllocationModeOptions(allocationModeOptions, t);

  return {
    name: 'strategyPortfolio',
    type: 'fieldGroup',
    label: '',
    children: [
      {
        name: 'initial_capital',
        type: 'number',
        label: applySchemaT(t, 'ui.strategy.schema.portfolio.initial_capital', '初始资金'),
        tooltip: applySchemaT(
          t,
          'ui.strategy.schema.portfolio.initial_capital_tip',
          '组合账户的起始可用资金（元），用于计算仓位规模与净值曲线。',
        ),
        parse: parseNumber,
      },
      {
        name: 'allocation.max_portfolio_size',
        type: 'number',
        label: applySchemaT(t, 'ui.strategy.schema.portfolio.max_size', '最大同时持股数'),
        tooltip: applySchemaT(
          t,
          'ui.strategy.schema.portfolio.max_size_tip',
          '同一时刻最多持有的股票只数；与分配模式共同决定每笔新开仓的可用额度。',
        ),
        parse: parseIntNumber,
      },
      {
        name: 'allocation.mode',
        type: 'select',
        label: applySchemaT(t, 'ui.strategy.schema.portfolio.alloc_mode', '资金分配策略'),
        tooltip: applySchemaT(
          t,
          'ui.strategy.schema.portfolio.alloc_mode_tip',
          '有新信号开仓时，如何把账户可用资金分配到该笔交易。',
        ),
        options: modeOptions,
      },
      {
        name: 'allocation.max_weight_per_stock',
        type: 'number',
        label: applySchemaT(t, 'ui.strategy.schema.portfolio.max_weight', '单票最大权重'),
        tooltip: applySchemaT(
          t,
          'ui.strategy.schema.portfolio.max_weight_tip',
          '单只股票市值占账户净值的上限比例（0～1），用于限制过度集中持仓。',
        ),
        parse: parseNumber,
      },
      {
        name: 'allocation.lots_per_trade',
        type: 'number',
        label: applySchemaT(t, 'ui.strategy.schema.portfolio.lots', '每次买入手数'),
        tooltip: applySchemaT(
          t,
          'ui.strategy.schema.portfolio.lots_tip',
          '仅在「等额股数」下生效：买入手数 = 市场最小交易单位 × 本值（手数由市场规则 profile 决定）。',
        ),
        parse: parseIntNumber,
        visibleWhen: ({ values }) => values?.allocation?.mode === 'equal_shares',
      },
      {
        name: 'allocation.skip_trade_when_insufficient',
        type: 'switch',
        label: applySchemaT(
          t,
          'ui.strategy.schema.portfolio.skip_insufficient',
          '资金不足整手时跳过开仓',
        ),
        tooltip: applySchemaT(
          t,
          'ui.strategy.schema.portfolio.skip_insufficient_tip',
          '开启：按计划资金买不起一整手则跳过该笔；关闭：在可用额度内尽量买满整手。',
        ),
      },
      {
        name: 'allocation.kelly_fraction',
        type: 'number',
        label: applySchemaT(t, 'ui.strategy.schema.portfolio.kelly_fraction', '凯利折扣系数'),
        tooltip: applySchemaT(
          t,
          'ui.strategy.schema.portfolio.kelly_fraction_tip',
          '仅在「凯利公式」下生效：在理论凯利仓位上乘以该系数（0～1），默认偏保守。',
        ),
        parse: parseNumber,
        visibleWhen: ({ values }) => values?.allocation?.mode === 'kelly',
      },
      {
        name: 'allocation.default_cash',
        type: 'number',
        label: applySchemaT(t, 'ui.strategy.schema.portfolio.kelly_cash', '凯利默认资金'),
        tooltip: applySchemaT(
          t,
          'ui.strategy.schema.portfolio.kelly_cash_tip',
          '仅在「凯利公式」下生效：还没有已平仓样本时，每笔按这个金额开仓。与「默认股数」至少填一个；两个都填时用资金。',
        ),
        parse: parseNumber,
        visibleWhen: ({ values }) => values?.allocation?.mode === 'kelly',
      },
      {
        name: 'allocation.default_shares',
        type: 'number',
        label: applySchemaT(t, 'ui.strategy.schema.portfolio.kelly_shares', '凯利默认股数'),
        tooltip: applySchemaT(
          t,
          'ui.strategy.schema.portfolio.kelly_shares_tip',
          '仅在「凯利公式」下生效：还没有已平仓样本、且没填默认资金时，每笔按这个股数开仓。',
        ),
        parse: parseIntNumber,
        visibleWhen: ({ values }) => values?.allocation?.mode === 'kelly',
      },
    ],
  };
}

const strategyPortfolioSchema = buildStrategyPortfolioSchema();

export default strategyPortfolioSchema;
