import React, { useEffect, useMemo, useRef, useState } from 'react';
import PropTypes from 'prop-types';
import LoadingBars from 'ui/progress/loadingBars';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';

const LOCALE_PREFIX = 'ui.assistant.';

const STEPS_CREATE = [
  'ui.assistant.pending.create.1',
  'ui.assistant.pending.create.2',
  'ui.assistant.pending.create.3',
  'ui.assistant.pending.create.4',
  'ui.assistant.pending.create.5',
];

const STEPS_BACKTEST = [
  'ui.assistant.pending.backtest.1',
  'ui.assistant.pending.backtest.2',
  'ui.assistant.pending.backtest.3',
  'ui.assistant.pending.backtest.4',
  'ui.assistant.pending.backtest.5',
  'ui.assistant.pending.backtest.6',
];

const STEPS_ATTRIBUTE = [
  'ui.assistant.pending.attr.1',
  'ui.assistant.pending.attr.2',
  'ui.assistant.pending.attr.3',
  'ui.assistant.pending.attr.4',
  'ui.assistant.pending.attr.5',
  'ui.assistant.pending.attr.6',
];

const STEPS_SCAN = [
  'ui.assistant.pending.scan.1',
  'ui.assistant.pending.scan.2',
  'ui.assistant.pending.scan.3',
  'ui.assistant.pending.scan.4',
  'ui.assistant.pending.scan.5',
];

const STEPS_ASK = [
  'ui.assistant.pending.ask.1',
  'ui.assistant.pending.ask.2',
];

const STEPS_DEFAULT = [
  'ui.assistant.pending.default.1',
  'ui.assistant.pending.default.2',
  'ui.assistant.pending.default.3',
  'ui.assistant.pending.default.4',
  'ui.assistant.pending.default.5',
];

/** 主轨道走完后轮换，避免长时间停在同一句。 */
const HOLDING_LINES = [
  'ui.assistant.pending.hold.01',
  'ui.assistant.pending.hold.02',
  'ui.assistant.pending.hold.03',
  'ui.assistant.pending.hold.04',
  'ui.assistant.pending.hold.05',
  'ui.assistant.pending.hold.06',
  'ui.assistant.pending.hold.07',
  'ui.assistant.pending.hold.08',
  'ui.assistant.pending.hold.09',
  'ui.assistant.pending.hold.10',
];

const STEP_FALLBACKS = {
  'ui.assistant.pending.create.1': '新茶正在理解你的需求...',
  'ui.assistant.pending.create.2': '正在拼策略骨架...',
  'ui.assistant.pending.create.3': '正在写入策略文件...',
  'ui.assistant.pending.create.4': '正在校验配置有没有穿帮...',
  'ui.assistant.pending.create.5': '新茶正在整理刚才做了什么...',
  'ui.assistant.pending.backtest.1': '新茶正在理解你的需求...',
  'ui.assistant.pending.backtest.2': '正在核对策略参数...',
  'ui.assistant.pending.backtest.3': '回测引擎开跑了，稍等片刻...',
  'ui.assistant.pending.backtest.4': 'K 线还在过筛，没卡住...',
  'ui.assistant.pending.backtest.5': '正在读取回测报告...',
  'ui.assistant.pending.backtest.6': '新茶正在整理数字...',
  'ui.assistant.pending.attr.1': '新茶正在理解你的需求...',
  'ui.assistant.pending.attr.2': '正在检查归因配置...',
  'ui.assistant.pending.attr.3': '对照轴展开中，这一步通常更久...',
  'ui.assistant.pending.attr.4': '各档参数还在逐个回放...',
  'ui.assistant.pending.attr.5': '正在汇总敏感度...',
  'ui.assistant.pending.attr.6': '新茶正在整理归因结论...',
  'ui.assistant.pending.scan.1': '新茶正在理解你的需求...',
  'ui.assistant.pending.scan.2': '正在准备扫描任务...',
  'ui.assistant.pending.scan.3': '机会扫描进行中...',
  'ui.assistant.pending.scan.4': '正在整理扫描结果...',
  'ui.assistant.pending.scan.5': '新茶正在整理名单...',
  'ui.assistant.pending.ask.1': '新茶正在联络喵星，请稍等...',
  'ui.assistant.pending.ask.2': '正在组织回答...',
  'ui.assistant.pending.default.1': '新茶正在联络喵星，请稍等...',
  'ui.assistant.pending.default.2': '正在准备执行步骤...',
  'ui.assistant.pending.default.3': '本机工具运行中...',
  'ui.assistant.pending.default.4': '正在核对结果...',
  'ui.assistant.pending.default.5': '新茶正在整理答复...',
  'ui.assistant.pending.hold.01': '还在算，新茶没有睡着...',
  'ui.assistant.pending.hold.02': '这一步比预想久一点，继续盯着...',
  'ui.assistant.pending.hold.03': '后台还在干活，不是卡住了...',
  'ui.assistant.pending.hold.04': '数字正在排队过安检...',
  'ui.assistant.pending.hold.05': '喝口水再等一下，马上就好...',
  'ui.assistant.pending.hold.06': '新茶在对账，别眨眼...',
  'ui.assistant.pending.hold.07': '进度条在心里，表面上很淡定...',
  'ui.assistant.pending.hold.08': '喵星线路有点挤，还在连...',
  'ui.assistant.pending.hold.09': '复杂任务需要多炖一会儿...',
  'ui.assistant.pending.hold.10': '马上回来，别把我关了...',
};

/**
 * 按用户原话猜一条进度文案轨道（尚无后端逐步推送时的前端分段）。
 * @param {string} userText
 * @param {'ask'|'work'} kind
 */
export function resolvePendingSteps(userText, kind = 'work') {
  if (kind === 'ask') return STEPS_ASK;
  const text = String(userText || '');
  if (/归因|敏感度|止损|止盈/.test(text)) return STEPS_ATTRIBUTE;
  if (/扫描|选股|机会/.test(text)) return STEPS_SCAN;
  if (/回测|重跑|再跑|均线|参数|改成|变成/.test(text)) return STEPS_BACKTEST;
  if (/创建|新建|写(一个)?策略|生成策略|建(一个)?策略/.test(text)) return STEPS_CREATE;
  return STEPS_DEFAULT;
}

function formatElapsed(seconds, t) {
  const total = Math.max(0, Math.floor(Number(seconds) || 0));
  if (total < 15) return '';
  if (total < 60) {
    return t('ui.assistant.pending.wait_sec', '已等待{n}秒', { n: total });
  }
  const minutes = Math.floor(total / 60);
  const rest = total % 60;
  return rest
    ? t('ui.assistant.pending.wait_min_sec', '已等待{m}分{s}秒', { m: minutes, s: rest })
    : t('ui.assistant.pending.wait_min', '已等待{m}分钟', { m: minutes });
}

/**
 * 进行中气泡：先走任务轨道，再轮换轻松文案，并显示等待时长。
 */
function PendingStream({ userText = '', kind = 'work', onTick }) {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const stepKeys = useMemo(() => resolvePendingSteps(userText, kind), [userText, kind]);
  const stepIntervalMs = kind === 'ask' ? 2400 : 4200;
  const holdIntervalMs = 5000;
  const [index, setIndex] = useState(0);
  const [holding, setHolding] = useState(false);
  const [holdIndex, setHoldIndex] = useState(0);
  const [elapsedSec, setElapsedSec] = useState(0);
  const onTickRef = useRef(onTick);
  onTickRef.current = onTick;

  useEffect(() => {
    setIndex(0);
    setHolding(false);
    setHoldIndex(0);
    setElapsedSec(0);
  }, [userText, kind]);

  useEffect(() => {
    const timer = window.setInterval(() => {
      setElapsedSec((value) => value + 1);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [userText, kind]);

  useEffect(() => {
    onTickRef.current?.();
  }, [index, holding, holdIndex]);

  useEffect(() => {
    if (holding) return undefined;
    if (index >= stepKeys.length - 1) {
      const timer = window.setTimeout(() => {
        setHolding(true);
        setHoldIndex(0);
      }, stepIntervalMs);
      return () => window.clearTimeout(timer);
    }
    const timer = window.setTimeout(() => {
      setIndex((value) => Math.min(value + 1, stepKeys.length - 1));
    }, stepIntervalMs);
    return () => window.clearTimeout(timer);
  }, [holding, index, stepIntervalMs, stepKeys.length]);

  useEffect(() => {
    if (!holding) return undefined;
    const timer = window.setTimeout(() => {
      setHoldIndex((value) => (value + 1) % HOLDING_LINES.length);
    }, holdIntervalMs);
    return () => window.clearTimeout(timer);
  }, [holding, holdIndex, holdIntervalMs]);

  const activeKey = holding
    ? HOLDING_LINES[holdIndex % HOLDING_LINES.length]
    : (stepKeys[Math.min(index, stepKeys.length - 1)] || STEPS_DEFAULT[0]);
  const label = t(activeKey, STEP_FALLBACKS[activeKey] || '');
  const elapsedLabel = formatElapsed(elapsedSec, t);

  return (
    <div className="ntq-assistant-dock__waiting" role="status" aria-live="polite">
      <LoadingBars size="sm" aria-label={label} />
      <span key={label} className="ntq-assistant-dock__waiting-text">
        {label}
        {elapsedLabel ? (
          <span className="ntq-assistant-dock__waiting-elapsed">
            {t('ui.assistant.pending.elapsed_wrap', '（{label}）', { label: elapsedLabel })}
          </span>
        ) : null}
      </span>
    </div>
  );
}

PendingStream.propTypes = {
  userText: PropTypes.string,
  kind: PropTypes.oneOf(['ask', 'work']),
  onTick: PropTypes.func,
};

export default PendingStream;
