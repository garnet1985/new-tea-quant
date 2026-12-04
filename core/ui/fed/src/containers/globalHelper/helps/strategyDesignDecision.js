import { parseStrategyDesignRoute } from 'containers/strategyDesign';

const DESIGN_PREFIX = '/strategy-design/';

/** 决策模拟步：与 parseStrategyDesignRoute 同一套 splat 解析。 */
export function matchStrategyDesignDecision(pathname) {
  const path = String(pathname || '');
  if (!path.startsWith(DESIGN_PREFIX)) return false;
  const { strategyName, step } = parseStrategyDesignRoute(path.slice(DESIGN_PREFIX.length));
  return Boolean(strategyName) && step === 'decision';
}

/**
 * 进决策步先讲本步在做什么（无挖洞）；控件引导仍走 appear。
 */
export const STRATEGY_DESIGN_DECISION_INTRO_HELP = {
  id: 'strategy-design-decision-intro',
  version: 1,
  trigger: 'enter',
  match: matchStrategyDesignDecision,
  steps: [
    {
      pages: [
        {
          titleKey: 'ui.help.strategy_design_decision.intro.p1.title',
          bodyKey: 'ui.help.strategy_design_decision.intro.p1.body',
          title: '决策模拟',
          body: '本步是对投资模拟结果的手动决策模拟：在给定资金下，由您自己决定投资对象和投资多少，来模拟实盘交易。',
        },
        {
          titleKey: 'ui.help.strategy_design_decision.intro.p2.title',
          bodyKey: 'ui.help.strategy_design_decision.intro.p2.body',
          title: '核心结果看什么',
          body: '模拟结束后会把您的手动决策结果与系统自动跑的结果对比，用来感受参数是否合理、风险承受是否适合您。',
        },
      ],
    },
  ],
};

/**
 * 决策模拟回测现场。机会盘点/投资未完成时只有闸门，回测 DOM 还没挂上，
 * 所以用 appear：等执行面板出现再弹。
 */
export const STRATEGY_DESIGN_DECISION_HELP = {
  id: 'strategy-design-decision',
  version: 1,
  trigger: 'appear',
  match: matchStrategyDesignDecision,
  steps: [
    {
      target: 'decision-exec',
      pages: [
        {
          titleKey: 'ui.help.strategy_design_decision.exec.p1.title',
          bodyKey: 'ui.help.strategy_design_decision.exec.p1.body',
          title: '决策模拟',
          body: '这是回测的最后一步：模拟器会把您放在回测起点，再按事件点逐步推进到结束。',
        },
        {
          titleKey: 'ui.help.strategy_design_decision.exec.p2.title',
          bodyKey: 'ui.help.strategy_design_decision.exec.p2.body',
          title: '推进事件点',
          body: '您可以手动推进时间。如果当前策略在当前时间点发现了机会，会马上汇报给您；请依据您在回测时注入的数据与已知条件来选择机会。',
        },
        {
          titleKey: 'ui.help.strategy_design_decision.exec.p3.title',
          bodyKey: 'ui.help.strategy_design_decision.exec.p3.body',
          title: '机会的跟进',
          body: '一旦您选择了某个机会，这个机会将转交给系统，严格按照您回测时的纪律执行。如果完成了某个策略目标，日历会停下向您汇报。',
        },
        {
          titleKey: 'ui.help.strategy_design_decision.exec.p4.title',
          bodyKey: 'ui.help.strategy_design_decision.exec.p4.body',
          title: '总结',
          body: '总而言之，在决策模拟中，您只能选择机会并决定投资的金额，其他的都无法直接干预。当所有模拟完成后，系统将会把您的结果和系统跑的结果进行对比。通过这个模式，您能更直观地感受策略的参数是否合理、风险承受是否适合您。',
        },
      ],
    },
    {
      target: 'decision-sessions',
      pages: [
        {
          titleKey: 'ui.help.strategy_design_decision.sessions.title',
          bodyKey: 'ui.help.strategy_design_decision.sessions.body',
          title: '模拟回测',
          body: '同一版本的回测可以开多局。「继续」回到未完成的局，「管理」里可以删除旧局，「新建模拟回测」从回测起点重新开始。',
        },
      ],
    },
    {
      target: 'decision-clock',
      pages: [
        {
          titleKey: 'ui.help.strategy_design_decision.clock.title',
          bodyKey: 'ui.help.strategy_design_decision.clock.body',
          title: '当前事件点',
          body: '这里显示当前模拟停在哪个事件点，以及已经走了多少个交易日。「事件回溯」可以打开月历，从而直观地看到过去发生的事件。',
        },
      ],
    },
    {
      target: 'decision-advance',
      pages: [
        {
          titleKey: 'ui.help.strategy_design_decision.advance.title',
          bodyKey: 'ui.help.strategy_design_decision.advance.body',
          title: '推进到下一事件',
          body: '点击「下一个事件」或按空格键提交当前事件点。如果本事件点有可买机会，会先让您确认；什么都不选等于本事件点不买。提交后本次选择不能再改。',
        },
      ],
    },
    {
      target: 'decision-metrics',
      pages: [
        {
          titleKey: 'ui.help.strategy_design_decision.metrics.title',
          bodyKey: 'ui.help.strategy_design_decision.metrics.body',
          title: '账户',
          body: '账户价值是现金加持仓市值；可用资金是当前还能用来买股票的钱。推进之后这两项会跟着买卖一起变。',
        },
      ],
    },
    {
      target: 'decision-holdings',
      pages: [
        {
          titleKey: 'ui.help.strategy_design_decision.holdings.title',
          bodyKey: 'ui.help.strategy_design_decision.holdings.body',
          title: '持仓',
          body: '左侧是当前还拿着的股票。点一行可以看买入价、浮动盈亏和策略目标。卖出由策略规则在推进时自动处理，不在这里手动卖。',
        },
      ],
    },
    {
      target: 'decision-events',
      pages: [
        {
          titleKey: 'ui.help.strategy_design_decision.events.title',
          bodyKey: 'ui.help.strategy_design_decision.events.body',
          title: '本事件点出场',
          body: '刚推进过来的这一停，如果有股票按策略卖出或结算，会列在这里。没有出场时会显示本事件点无出场结算。',
        },
      ],
    },
    {
      target: 'decision-opps',
      pages: [
        {
          titleKey: 'ui.help.strategy_design_decision.opps.title',
          bodyKey: 'ui.help.strategy_design_decision.opps.body',
          title: '本事件点机会',
          body: '当前事件点策略发现的可买股票。点股票名称可以看停在当前事件点的 K 线。可以点「建议买入」填入建议股数，或自己在投资栏改股数。已经持有的标的不能再买。',
        },
      ],
    },
  ],
};