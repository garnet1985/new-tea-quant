import React, { useEffect, useMemo, useRef, useState } from 'react';
import PropTypes from 'prop-types';
import AssistantMarkdown from './assistantMarkdown';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';

const LOCALE_PREFIX = 'ui.assistant.';

const CJK = /[\u4e00-\u9fff]/;
const WORD = /[a-zA-Z0-9_]/;

function prefersReducedMotion() {
  if (typeof window === 'undefined' || !window.matchMedia) return false;
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

function insideFence(text, index) {
  const marks = text.slice(0, index).match(/```/g);
  return Boolean(marks && marks.length % 2 === 1);
}

const TABLE_PAUSE_MS = 1000;

function unitsThisFrame(remaining) {
  if (remaining > 1800) return 10;
  if (remaining > 700) return 5;
  if (remaining > 180) return 2;
  return 1;
}

function isTableLine(line) {
  const trimmed = String(line || '').trim();
  return trimmed.startsWith('|') && trimmed.indexOf('|', 1) > 0;
}

/** 光标正停在表格第一行行首时，返回整张表结束后的下标。 */
function tableBlockEnd(text, index) {
  if (index >= text.length) return null;
  if (index > 0 && text[index - 1] !== '\n') return null;
  if (insideFence(text, index)) return null;
  const firstBreak = text.indexOf('\n', index);
  const firstLine = text.slice(index, firstBreak === -1 ? text.length : firstBreak);
  if (!isTableLine(firstLine)) return null;
  let end = index;
  while (end < text.length) {
    const breakAt = text.indexOf('\n', end);
    const lineEnd = breakAt === -1 ? text.length : breakAt;
    if (!isTableLine(text.slice(end, lineEnd))) break;
    if (breakAt === -1) return text.length;
    end = breakAt + 1;
  }
  return end;
}

function advance(text, index, unitBudget) {
  const len = text.length;
  let i = index;
  let units = 0;
  while (i < len && units < unitBudget) {
    const rest = text.slice(i);
    if (insideFence(text, i)) {
      const nl = rest.indexOf('\n');
      i += nl === -1 ? rest.length : nl + 1;
      units += 1;
      continue;
    }
    const ch = text[i];
    if (CJK.test(ch)) {
      i += 1;
      units += 1;
      continue;
    }
    if (WORD.test(ch)) {
      const match = rest.match(/^[a-zA-Z0-9_]+/);
      i += match ? match[0].length : 1;
      units += 1;
      continue;
    }
    i += 1;
    if (text[i] === ' ') i += 1;
    units += 1;
  }
  return i;
}

function AssistantTypewriter({ text = '', animate = false, onProgress, onDone }) {
  const source = String(text || '');
  const reduceMotion = useMemo(() => prefersReducedMotion(), []);
  const shouldType = Boolean(animate) && !reduceMotion && source.length > 0;
  const [shownCount, setShownCount] = useState(() => (shouldType ? 0 : source.length));
  const skipRef = useRef(false);
  const onProgressRef = useRef(onProgress);
  const onDoneRef = useRef(onDone);

  onProgressRef.current = onProgress;
  onDoneRef.current = onDone;

  useEffect(() => {
    if (!shouldType) {
      setShownCount(source.length);
      onDoneRef.current?.();
      return undefined;
    }
    skipRef.current = false;
    setShownCount(0);
    let index = 0;
    let frame = 0;
    let last = 0;
    let pauseUntil = 0;
    let pendingTableEnd = 0;
    const tick = (now) => {
      if (skipRef.current) return;
      if (pauseUntil && now < pauseUntil) {
        frame = window.requestAnimationFrame(tick);
        return;
      }
      if (pendingTableEnd) {
        index = pendingTableEnd;
        pendingTableEnd = 0;
        pauseUntil = 0;
        setShownCount(index);
        onProgressRef.current?.();
        if (index < source.length) {
          frame = window.requestAnimationFrame(tick);
        } else {
          onDoneRef.current?.();
        }
        return;
      }
      if (now - last < 18) {
        frame = window.requestAnimationFrame(tick);
        return;
      }
      last = now;
      const tableEnd = tableBlockEnd(source, index);
      if (tableEnd != null && tableEnd > index) {
        pauseUntil = now + TABLE_PAUSE_MS;
        pendingTableEnd = tableEnd;
        frame = window.requestAnimationFrame(tick);
        return;
      }
      index = advance(source, index, unitsThisFrame(source.length - index));
      setShownCount(index);
      onProgressRef.current?.();
      if (index < source.length) {
        frame = window.requestAnimationFrame(tick);
      } else {
        onDoneRef.current?.();
      }
    };
    frame = window.requestAnimationFrame(tick);
    return () => window.cancelAnimationFrame(frame);
  }, [source, shouldType]);

  const typing = shouldType && shownCount < source.length;
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const visible = source.slice(0, typing ? shownCount : source.length);

  const skip = () => {
    if (!typing) return;
    skipRef.current = true;
    setShownCount(source.length);
    onDoneRef.current?.();
  };

  return (
    <div
      className={['ntq-assistant-typewriter', typing ? 'is-typing' : ''].filter(Boolean).join(' ')}
      onClick={skip}
      onKeyDown={(event) => {
        if (event.key === 'Enter' || event.key === ' ') skip();
      }}
      role={typing ? 'button' : undefined}
      tabIndex={typing ? 0 : undefined}
      title={typing ? t('ui.assistant.show_full_title', '点击显示全文') : undefined}
    >
      <AssistantMarkdown text={visible} />
    </div>
  );
}

AssistantTypewriter.propTypes = {
  text: PropTypes.string,
  animate: PropTypes.bool,
  onProgress: PropTypes.func,
  onDone: PropTypes.func,
};

export default AssistantTypewriter;
