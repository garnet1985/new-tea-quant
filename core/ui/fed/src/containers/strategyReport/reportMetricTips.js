/** 回测报告说明：略口语、含数值方向与优劣判断（无统一标准的不写「越大越好」） */
import { applyReportT } from './lib/reportLocale';

export function buildReportStockGridTips(t) {
  return {
  enum: applyReportT(
    t,
    'ui.strategy.report.tip.grid.enum',
    '逐只股票在机会盘点阶段的明细：机会数、完整度、平均间隔等。可搜索与排序，用于对照总体指标。',
  ),
  price: applyReportT(
    t,
    'ui.strategy.report.tip.grid.price',
    '逐只股票在价格回测中的明细：代码、名称、平均收益（ROI）、胜率、机会总数、平均交易时长、过期比例等。默认按 ROI 降序；点击代码可进入单股 K 线与交易标注。',
  ),
  portfolio: applyReportT(
    t,
    'ui.strategy.report.tip.grid.portfolio',
    '逐只股票在投资模拟中的明细：交易次数、累计盈亏、胜率等。便于定位拖累或贡献较大的个股。',
  ),
};
}

export function buildEnumSectionTips(t) {
  return {
  overview: applyReportT(
    t,
    'ui.strategy.report.tip.enum.sec.overview',
    '汇总机会数量与完成比例，用于判断样本是否充足、结果是否可信。',
  ),
  stockStats: applyReportT(
    t,
    'ui.strategy.report.tip.enum.sec.stockStats',
    '观察机会在股票间的分布是否均衡；下方柱状图为「每股机会数」的分布形态。',
  ),
  timing: applyReportT(
    t,
    'ui.strategy.report.tip.enum.sec.timing',
    '观察机会在时间上的疏密与持续长度，评估是否易出现集中触发。',
  ),
  tradability: applyReportT(
    t,
    'ui.strategy.report.tip.enum.sec.tradability',
    '统计目标日处于涨跌停等不可成交情形的机会占比，用于评估信号可执行性。',
  ),
};
}

export function buildEnumMetricTips(t) {
  return {
  totalOpportunities: applyReportT(
    t,
    'ui.strategy.report.tip.enum.m.totalOpportunities',
    '样本期内触发的机会总次数（括号内为参与统计的股票只数）。数值越大表示信号越多；越小表示触发较少。需结合策略设计判断，并非单纯越多越好。若股票只数少于设置样本，常见原因为部分股票 K 线不足等，未纳入回测。',
  ),

  completeness: applyReportT(
    t,
    'ui.strategy.report.tip.enum.m.completeness',
    '截至回测结束日，已完整达成策略目标的机会占全部机会的比例。比例越高，未完成样本越少；越低则尾部未完成较多。通常越高越好。',
  ),

  winRate: applyReportT(
    t,
    'ui.strategy.report.tip.enum.m.winRate',
    '在「已完成」的机会中，ROI 为正（win）所占比例；负 ROI（loss）为败。未完成（如回测结束日仍持仓、机会盘点结束强制平仓）不计入分母。与上方「机会完整度」不同：完整度看是否走完目标，胜率只看已完成里的盈亏方向。通常越高越好（须结合单笔盈亏幅度）。',
  ),

  triggerStocksRatio: applyReportT(
    t,
    'ui.strategy.report.tip.enum.m.triggerStocksRatio',
    '至少出现过一次机会的股票数占样本池的比例。比例越高，覆盖面越广；越低则机会更集中于少数股票。是否合理取决于策略定位，无统一阈值。',
  ),

  avgPerStock: applyReportT(
    t,
    'ui.strategy.report.tip.enum.m.avgPerStock',
    '总机会数除以参与股票数，即平均每只股票的机会次数。数值越大，单股触发越频繁；越小则多数股票较冷清。宜与分布图对照，警惕少数股票拉高均值。',
  ),

  meanGap: applyReportT(
    t,
    'ui.strategy.report.tip.enum.m.meanGap',
    '同一只股票相邻两次机会之间的平均间隔（自然日）。间隔越短，机会越密集；越长则节奏越疏。需与资金容量、持仓周期匹配，无统一优劣。',
  ),

  meanDuration: applyReportT(
    t,
    'ui.strategy.report.tip.enum.m.meanDuration',
    '单次机会从触发到结束的平均持续天数。持续越长，单笔占用时间越长；越短则周转越快。取决于策略规则，无统一优劣。',
  ),

  dispersion: applyReportT(
    t,
    'ui.strategy.report.tip.enum.m.dispersion',
    '各股机会间隔的离散程度（标准差为天数，变异系数衡量相对波动）。数值越大，节奏越不均匀；越小则越接近。通常宜适中或偏小，以利于资金安排；下方为系统摘要。',
  ),

  limitUpBuy: applyReportT(
    t,
    'ui.strategy.report.tip.enum.m.limitUpBuy',
    '目标买入日处于涨停、按回测假设无法买入的机会次数及占可评估买入样本的比例。比例越高，越多信号在实盘中可能买不到。通常越低越好。',
  ),

  limitDownSell: applyReportT(
    t,
    'ui.strategy.report.tip.enum.m.limitDownSell',
    '目标卖出日处于跌停、按回测假设无法卖出的机会次数及占可评估卖出样本的比例。比例越高，平仓越可能受阻。通常越低越好。',
  ),
};
}

export function buildEnumChartTips(t) {
  return {
  opportunityDistribution: applyReportT(
    t,
    'ui.strategy.report.tip.enum.chart.opportunityDistribution',
    '横轴为每股机会数区间，柱高为落入该区间的股票数（标注为占比）。若柱体集中在低区间，说明多数股票机会较少；集中在高区间则少数股票机会偏多。分布越均匀通常越利于分散；过度右偏需关注集中度风险。',
  ),
};
}

export function buildPriceSectionTips(t) {
  return {
  overview: applyReportT(
    t,
    'ui.strategy.report.tip.price.sec.overview',
    '价格层单股规则下的胜率、收益率、持仓与年化折算，用于评估信号质量。',
  ),
  sampleCoverage: applyReportT(
    t,
    'ui.strategy.report.tip.price.sec.sampleCoverage',
    '核对交易笔数、覆盖股票数及未平仓数量，样本不足或尾仓过多会影响结论。',
  ),
  profitStructure: applyReportT(
    t,
    'ui.strategy.report.tip.price.sec.profitStructure',
    '除平均盈亏外，关注赢亏结构及收益率（ROI）分布是否均衡。',
  ),
  executionSkips: applyReportT(
    t,
    'ui.strategy.report.tip.price.sec.executionSkips',
    '因涨跌停或股票状态设置而跳过模拟投资的笔数，用于对照回测假设是否过于乐观。',
  ),
};
}

export function buildPriceMetricTips(t) {
  return {
  winRate: applyReportT(
    t,
    'ui.strategy.report.tip.price.m.winRate',
    '已平仓交易中，盈利笔数所占比例。比例越高，赢面越大；越低则亏损笔数占比更高。通常越高越好（须结合单笔盈亏，避免「小赢大亏」）。',
  ),

  avgRoi: applyReportT(
    t,
    'ui.strategy.report.tip.price.m.avgRoi',
    '每笔投资的平均收益率（ROI，百分比）。数值越高，单笔回报越好；为负则平均亏损。通常越高越好。',
  ),

  avgDurationDays: applyReportT(
    t,
    'ui.strategy.report.tip.price.m.avgDurationDays',
    '单笔投资从买入到卖出的自然日相减，同一天买卖是 0 天。交易日持有另计，含入场和出场两个开市日，同一天是 1。天数越长，周转越慢。是否合理取决于策略周期。',
  ),

  annualReturn: applyReportT(
    t,
    'ui.strategy.report.tip.price.m.annualReturn',
    '按自然日折算：平均每笔收益率（ROI）×（365 ÷ 平均持仓天数），为线性年化而非复利。数值越高，在同等持仓节奏下信号层表现越好；为负则亏损。本指标基于价格层假设：每笔机会均可按规则成交，未考虑资金上限、仓位冲突、闲置现金等约束，因此通常偏乐观。完成投资模拟后，请以投资模拟报告中的总收益率、资产曲线为准；实盘可得的年化往往明显低于此数。回测区间很短时该值还会被进一步放大，不宜单独作为预期收益。',
  ),

  totalInvestments: applyReportT(
    t,
    'ui.strategy.report.tip.price.m.totalInvestments',
    '价格回测中模拟的买入总笔数（含期末仍持仓）。笔数越多，样本越大；越少则统计波动更大。需与策略频率匹配，无单纯优劣。',
  ),

  stocksWithOpportunities: applyReportT(
    t,
    'ui.strategy.report.tip.price.m.stocksWithOpportunities',
    '至少发生一笔投资的股票只数。只数越多，覆盖面越广；越少则更集中。是否合理视策略而定。',
  ),

  avgInvestmentsPerStock: applyReportT(
    t,
    'ui.strategy.report.tip.price.m.avgInvestmentsPerStock',
    '总笔数除以有交易的股票数。数值越大，单股交易越频繁。宜警惕少数股票反复交易拉高均值。',
  ),

  totalOpenInvestments: applyReportT(
    t,
    'ui.strategy.report.tip.price.m.totalOpenInvestments',
    '回测结束日仍未平仓的笔数。数值越大，截止日截断的未平仓越多；越小则大多已平仓。通常宜较少，以便结论更完整。',
  ),

  winLossCount: applyReportT(
    t,
    'ui.strategy.report.tip.price.m.winLossCount',
    '盈利笔数与亏损笔数（下方为赢单/亏单说明）。盈利侧越大越好；亏损侧越大越需关注。宜同时查看「每笔平均盈利」。',
  ),

  avgProfitPerInvestment: applyReportT(
    t,
    'ui.strategy.report.tip.price.m.avgProfitPerInvestment',
    '每笔投资平均盈亏金额（元，含正负）。数值越大越好；为负表示平均每笔亏损。通常越高越好。',
  ),

  avgProfitPerStock: applyReportT(
    t,
    'ui.strategy.report.tip.price.m.avgProfitPerStock',
    '各股累计盈亏的平均值（元）。数值越大，票池整体贡献越正向。通常越高越好。',
  ),

  roiVolatility: applyReportT(
    t,
    'ui.strategy.report.tip.price.m.roiVolatility',
    '各笔收益率（ROI）的离散程度；有标准差时展示波动，否则展示分位数。波动越大，收益越不稳定；越平稳则分布越集中。在平均收益相近时，通常越小越稳健。',
  ),

  skippedBuyAtLimitUp: applyReportT(
    t,
    'ui.strategy.report.tip.price.m.skippedBuyAtLimitUp',
    '因涨停且规则不允许买入而跳过的投资笔数。数值越大，越多机会未进入回测。通常越低越好（或反映你关闭「涨停日允许买入」后的保守程度）。',
  ),

  skippedSellAtLimitDown: applyReportT(
    t,
    'ui.strategy.report.tip.price.m.skippedSellAtLimitDown',
    '因跌停且规则不允许卖出而跳过的卖出笔数。数值越大，平仓假设越受阻。通常越低越好。',
  ),

  skippedStockStatus: applyReportT(
    t,
    'ui.strategy.report.tip.price.m.skippedStockStatus',
    '因触发日股票状态命中「跳过投资机会」配置而跳过的投资笔数。数值越大，越多 ST/*ST 等机会未模拟。需与策略风控设定一并理解，无单纯优劣。',
  ),

  skippedBuyParticipation: applyReportT(
    t,
    'ui.strategy.report.tip.price.m.skippedBuyParticipation',
    '因计划买入股数超过当日成交量×最大参与率且选择「跳过」而未成交的笔数。反映流动性约束下的可执行性。',
  ),

  skippedSellParticipation: applyReportT(
    t,
    'ui.strategy.report.tip.price.m.skippedSellParticipation',
    '因计划卖出股数超过当日成交量×最大参与率且选择「跳过」而未成交的笔数。',
  ),

  clippedBuyParticipation: applyReportT(
    t,
    'ui.strategy.report.tip.price.m.clippedBuyParticipation',
    '买入时因参与率上限被缩量至可成交股数、仍完成成交的笔数。与「跳过」对照，反映「缩量成交」模式下的部分成交。',
  ),

  clippedSellParticipation: applyReportT(
    t,
    'ui.strategy.report.tip.price.m.clippedSellParticipation',
    '卖出时因参与率上限被缩量、仍完成成交的笔数。',
  ),
};
}

export function buildPriceChartTips(t) {
  return {
  roiPercentileUnavailable: applyReportT(
    t,
    'ui.strategy.report.tip.price.chart.roiPercentileUnavailable',
    '暂无收益率分位数据，请重新执行价格回测。',
  ),
  roiPercentileUnavailableAllTruncated: (count) => applyReportT(
    t,
    'ui.strategy.report.tip.price.chart.roiPercentileUnavailableAllTruncated',
    '当前 {count} 笔已平仓均为回测区间结束强平，未计入分位图（换仓周期末与按持仓目标规则退出会计入）。设置持仓目标 / 换仓规则后重新回测即可看到分位。',
    { count },
  ),
  roiPercentileCaption: applyReportT(
    t,
    'ui.strategy.report.tip.price.chart.roiPercentileCaption',
    '横轴为 10%～90% 分位，纵轴为该分位的收益率（ROI）水平。计入按持仓目标规则退出（止损/止盈/到期等）与换仓周期末清仓；仅回测区间结束强制平仓不计入。整体偏上且负值分位较短，分布较健康；若极少数分位极高，需警惕少数大单拉高。宜结合胜率与平均收益率一并判断。',
  ),
  roiBucketUnavailable: applyReportT(
    t,
    'ui.strategy.report.tip.price.chart.roiBucketUnavailable',
    '暂无收益率区间分布数据，请重新执行价格回测。',
  ),
  roiBucketUnavailableAllTruncated: (count) => applyReportT(
    t,
    'ui.strategy.report.tip.price.chart.roiBucketUnavailableAllTruncated',
    '当前 {count} 笔已平仓均为回测区间结束强平，未计入区间分布（换仓周期末与按持仓目标规则退出会计入）。设置持仓目标 / 换仓规则后重新回测即可看到分布。',
    { count },
  ),
  roiBucketCaption: applyReportT(
    t,
    'ui.strategy.report.tip.price.chart.roiBucketCaption',
    '各笔 ROI 按固定档位统计：负侧 6 档（封顶 -100%），正侧含 0–5%、…、50–100% 与 >100%；负区间红柱、正区间青柱。计入按持仓目标规则退出与换仓周期末清仓；若设置了止损/止盈，主峰应落在对应档位附近。另有「回测区间结束强平」的仓位单独计数，不计入本图。重新执行价格回测后更新。',
  ),
  roiBucketTruncatedNote: (count) => applyReportT(
    t,
    'ui.strategy.report.tip.price.chart.roiBucketTruncatedNote',
    '另有 {count} 笔因回测区间结束强制平仓，未计入上图。',
    { count },
  ),
};
}

export function buildCapitalSectionTips(t) {
  return {
  overview: applyReportT(
    t,
    'ui.strategy.report.tip.capital.sec.overview',
    '账户层面的收益、回撤与日频盯市资产曲线，最接近实盘资金表现。',
  ),
  tradeQuality: applyReportT(
    t,
    'ui.strategy.report.tip.capital.sec.tradeQuality',
    '从交易笔数、胜率与盈亏金额判断收益是否稳定。',
  ),
  utilization: applyReportT(
    t,
    'ui.strategy.report.tip.capital.sec.utilization',
    '观察仓位与现金占用，评估资金是否闲置或长期满负荷。',
  ),
  risk: applyReportT(
    t,
    'ui.strategy.report.tip.capital.sec.risk',
    '关注回撤深度、持续时间、连续亏损，以及盈亏最低的卖出。',
  ),
  concentration: applyReportT(
    t,
    'ui.strategy.report.tip.capital.sec.concentration',
    '评估收益是否过度依赖少数股票。',
  ),
  executionSkips: applyReportT(
    t,
    'ui.strategy.report.tip.capital.sec.executionSkips',
    '因涨跌停、股票状态或成交量参与率约束而跳过/缩量的笔数，用于对照资金层成交假设。',
  ),
};
}

export function buildCapitalMetricTips(t) {
  return {
  initialCapital: applyReportT(
    t,
    'ui.strategy.report.tip.capital.m.initialCapital',
    '回测起始投入资金（元）。为计算收益率的基准，本身无优劣。',
  ),

  finalEquity: applyReportT(
    t,
    'ui.strategy.report.tip.capital.m.finalEquity',
    '回测结束日账户总资产，含现金与持仓市值（元）。结束仍持仓时含未实现（后复权同股等价盯市，分红视为再投资同一标的）。高于初始资金为盈利，低于为亏损。通常越高越好。',
  ),

  totalReturnPct: applyReportT(
    t,
    'ui.strategy.report.tip.capital.m.totalReturnPct',
    '（最终总资产 − 初始资金）÷ 初始资金，以百分比表示。与最终总资产同一条日频盯市曲线；结束仍持仓时含未实现。数值越高，区间收益越好。通常越高越好。',
  ),

  calmarRatio: applyReportT(
    t,
    'ui.strategy.report.tip.capital.m.calmarRatio',
    '区间总收益率与最大回撤的比值（回撤接近 0 时仅供参考）。回撤来自每个开市日的盯市净值，不是成交日成本点。数值越大，单位回撤对应的收益越高。通常越大越好。',
  ),

  sharpeRatio: applyReportT(
    t,
    'ui.strategy.report.tip.capital.m.sharpeRatio',
    '日频盯市超额收益的年化夏普：用日均超额收益除以波动，再按当前市场年化交易日数缩放。无风险利率取隔夜 SHIBOR；缺日沿用最近值。段数不足或波动为 0 时显示 —。通常越大越好。',
  ),

  sortinoRatio: applyReportT(
    t,
    'ui.strategy.report.tip.capital.m.sortinoRatio',
    '日频盯市超额收益的年化索提诺：用日均超额收益除以下行波动，再按当前市场年化交易日数缩放。无风险利率与最低可接受收益均取隔夜 SHIBOR。段数不足或从未低于无风险时显示 —。通常越大越好。',
  ),

  totalTrades: applyReportT(
    t,
    'ui.strategy.report.tip.capital.m.totalTrades',
    '买入与卖出成交总次数（下方为买、卖拆分）。次数越多，换手越高。是否合理取决于策略与成本假设。',
  ),

  winRate: applyReportT(
    t,
    'ui.strategy.report.tip.capital.m.winRate',
    '已平仓交易中盈利笔数占比（下方为盈/亏笔数）。比例越高越好。须结合单笔平均盈亏判断。',
  ),

  totalProfit: applyReportT(
    t,
    'ui.strategy.report.tip.capital.m.totalProfit',
    '已平仓交易累计盈亏（元）。数值越大越好；为负表示净亏损。通常越高越好。',
  ),

  avgPnlPerTrade: applyReportT(
    t,
    'ui.strategy.report.tip.capital.m.avgPnlPerTrade',
    '每笔已平仓交易平均盈亏（元）。数值越大越好。通常越高越好。',
  ),

  avgOpenPositions: applyReportT(
    t,
    'ui.strategy.report.tip.capital.m.avgOpenPositions',
    '回测期间平均同时持仓只数 / 历史最高同时持仓只数。反映仓位占用水平。需与风控与策略设计匹配，无统一优劣。',
  ),

  fullExposureDaysRatio: applyReportT(
    t,
    'ui.strategy.report.tip.capital.m.fullExposureDaysRatio',
    '仓位接近满仓的交易日占回测区间的比例。比例越高，资金越常满负荷；越低则空仓时间越多。视策略风格而定。',
  ),

  avgCashRatio: applyReportT(
    t,
    'ui.strategy.report.tip.capital.m.avgCashRatio',
    '现金占总资产的平均比例。比例越高，闲置现金越多；越低则资金更投入市场。无统一优劣。',
  ),

  capitalUtilization: applyReportT(
    t,
    'ui.strategy.report.tip.capital.m.capitalUtilization',
    '各交易日「1 − 现金/总资产」的平均值（%）。比例越高，资金平均投入越充分。在风险可控前提下，长期偏低可能拉低收益。',
  ),

  peakCapitalUtilization: applyReportT(
    t,
    'ui.strategy.report.tip.capital.m.peakCapitalUtilization',
    '回测区间内单日资金利用率的最高值（%）。反映峰值仓位压力；与平均利用率对照可看出是否偶发满仓。视策略与风控上限而定。',
  ),

  maxDrawdown: applyReportT(
    t,
    'ui.strategy.report.tip.capital.m.maxDrawdown',
    '净值相对这条曲线出现过的最高点的最大回落（%），不是相对起始资金。即使现在仍高于本金，只要从最高点下来了，这里也会大于 0。通常越小越好。',
  ),

  maxDrawdownDuration: applyReportT(
    t,
    'ui.strategy.report.tip.capital.m.maxDrawdownDuration',
    '从回撤开始到收复前高的最长开市日天数（日频盯市曲线）。天数越长，恢复期越久。通常越短越好。',
  ),

  maxLossStreak: applyReportT(
    t,
    'ui.strategy.report.tip.capital.m.maxLossStreak',
    '连续亏损的最长笔数。笔数越多，连续亏损压力越大。通常越小越好。',
  ),

  worstTradePnls: applyReportT(
    t,
    'ui.strategy.report.tip.capital.m.worstTradePnls',
    '单笔卖出盈亏从低到高的三笔金额（元），不一定都是亏损。越低说明尾部越差；若后两笔仍为正，说明大亏之后其余卖出仍赚。通常越高越好。',
  ),

  stockCount: applyReportT(
    t,
    'ui.strategy.report.tip.capital.m.stockCount',
    '至少成交过一笔的股票只数。只数越多，覆盖面越广。是否合理视策略而定。',
  ),

  avgTradesPerStock: applyReportT(
    t,
    'ui.strategy.report.tip.capital.m.avgTradesPerStock',
    '总成交次数除以股票数。数值越大，单股交易越频繁。宜关注是否过度集中。',
  ),

  top5ContributionRatio: applyReportT(
    t,
    'ui.strategy.report.tip.capital.m.top5ContributionRatio',
    '盈利最高的 5 只股票贡献的盈利占总盈利的比例。括号内为触发股票总数；样本很少时（如仅 6 只），前 5 占比可能接近 100%，需结合总股数解读。比例越高，收益越集中；通常越低越稳健。',
  ),

  stockPnlCv: applyReportT(
    t,
    'ui.strategy.report.tip.capital.m.stockPnlCv',
    '各股盈亏的变异系数（CV）。数值越大，个股差异越大、结果越依赖个别股票。在总收益相近时，通常越小越好。',
  ),

  skippedBuyAtLimitUp: applyReportT(
    t,
    'ui.strategy.report.tip.price.m.skippedBuyAtLimitUp',
    '因涨停且规则不允许买入而跳过的投资笔数。数值越大，越多机会未进入回测。通常越低越好（或反映你关闭「涨停日允许买入」后的保守程度）。',
  ),
  skippedSellAtLimitDown: applyReportT(
    t,
    'ui.strategy.report.tip.price.m.skippedSellAtLimitDown',
    '因跌停且规则不允许卖出而跳过的卖出笔数。数值越大，平仓假设越受阻。通常越低越好。',
  ),
  skippedStockStatus: applyReportT(
    t,
    'ui.strategy.report.tip.price.m.skippedStockStatus',
    '因触发日股票状态命中「跳过投资机会」配置而跳过的投资笔数。数值越大，越多 ST/*ST 等机会未模拟。需与策略风控设定一并理解，无单纯优劣。',
  ),
  skippedBuyParticipation: applyReportT(
    t,
    'ui.strategy.report.tip.price.m.skippedBuyParticipation',
    '因计划买入股数超过当日成交量×最大参与率且选择「跳过」而未成交的笔数。反映流动性约束下的可执行性。',
  ),
  skippedSellParticipation: applyReportT(
    t,
    'ui.strategy.report.tip.price.m.skippedSellParticipation',
    '因计划卖出股数超过当日成交量×最大参与率且选择「跳过」而未成交的笔数。',
  ),
  clippedBuyParticipation: applyReportT(
    t,
    'ui.strategy.report.tip.price.m.clippedBuyParticipation',
    '买入时因参与率上限被缩量至可成交股数、仍完成成交的笔数。与「跳过」对照，反映「缩量成交」模式下的部分成交。',
  ),
  clippedSellParticipation: applyReportT(
    t,
    'ui.strategy.report.tip.price.m.clippedSellParticipation',
    '卖出时因参与率上限被缩量、仍完成成交的笔数。',
  ),
  skippedSellBelowMinLot: applyReportT(
    t,
    'ui.strategy.report.tip.capital.m.skippedSellBelowMinLot',
    '计划减仓的股数不足一手，按申报规则不能成交，仓位保持不动。不是卖出失败，也不是全卖。',
  ),
};
}

export function buildCapitalChartTips(t) {
  return {
  equityEventCurve: applyReportT(
    t,
    'ui.strategy.report.tip.capital.chart.equityEventCurve',
    '上图为账户总资产（每个开市日按后复权同股等价盯市），下图回撤是相对「这条曲线出现过的最高净值」的跌幅，不是相对起始资金。所以总资产仍高于本金时，只要从高点下来了，回撤也可以是 6%。曲线往上表示回撤加深。两图共用时间轴。底部滑条缩放，右上角还原。滚轮不会缩放。结束仍持仓时曲线含未实现；分红按再投资同一标的假设。买卖点不画在净值图上，见下方逐笔投资表。',
  ),
  tradeLifecycle: applyReportT(
    t,
    'ui.strategy.report.tip.capital.chart.tradeLifecycle',
    '逐笔投资列表：数据来自本步成交记录。点击股票打开该股的投资模拟 K 线，上面有买入和卖出。买入时间默认倒序；可按卖出时间、持有天数、投资花费、买入价、ROI、盈亏分别排序。未平仓行在卖出/持有/ROI/盈亏列标出。右上角带边框图标打开整表事件图：净值曲线上只标开仓起点，同日多笔合并为一点；点色按合并后总盈亏金额（赚红亏绿），点大小按 |盈亏金额| 分小/中/大三档。',
  ),
};
}

