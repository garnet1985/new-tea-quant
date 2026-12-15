import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link as RouterLink } from 'react-router-dom';
import { Button } from 'ui';
import RainbowButton from 'ntq-ui/rainbowButton';
import AssistantReplyStream from './assistantReplyStream';
import PendingStream from './pendingStream';
import {
  runAgent,
  clearAgentSession,
  fetchAgentSessionHistory,
  focusAgentPending,
  fetchAgentQuota,
  fetchAgentSettings,
} from 'api/agentApi';
import { listAiProviders } from 'api/aiApi';
import { fetchMembershipSettings, notifyMembershipChanged } from 'api/settingsApi';
import { FALLBACK_REGISTER_URL } from 'api/siteApi';
import { getShellSnapshot, subscribeShellSnapshot } from 'service/shellBus';
import { isHttpStatusError } from 'service/request';
import { GLOBAL_HELPER_SESSION_EVENT } from 'containers/globalHelper';
import {
  clearDockChat,
  clearDockLayout,
  hydrateMessages,
  isHeavyContext,
  loadDockLayout,
  loadDockStore,
  persistDockChat,
  persistDockLayout,
  persistDockSelectedId,
  readDockChat,
} from './dockChatStore';
import {
  clampDockLayout,
  isDockLayoutDesktop,
} from './dockLayout';
import { splitAssistantReply } from './splitAssistantReply';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import './style.scss';

const LOCALE_PREFIX = 'ui.assistant.';

function errorMessage(err, fallback) {
  if (isHttpStatusError(err) && err.message) return err.message;
  return String(err?.message || fallback);
}

function nextId(idRef) {
  const value = idRef.current;
  idRef.current += 1;
  return value;
}

function settingsLinkFor(content, t) {
  const text = String(content || '');
  // Remote NTQ failures are not fixed by BYOK — no settings CTA.
  if (/远端服务失败|远端模型|官网暂时不可用|官网应答超时|暂时连不上官网|HTTPS 证书校验失败|Install Certificates/.test(text)) {
    return null;
  }
  if (/凭证/.test(text)) {
    return {
      to: '/settings/membership',
      label: t('ui.assistant.settings_check_credentials', '去设置检查通用凭证'),
    };
  }
  if (/自己的密钥|未配置密钥|没有可用的供应商|API Key/.test(text)) {
    return {
      to: '/settings/ai',
      label: t('ui.assistant.settings_fill_api_key', '去设置填写 API Key'),
    };
  }
  return null;
}

function buildAiOptions(items, membership) {
  const options = [];
  if (membership?.configured) {
    options.push({ id: 'ntq', label: 'NTQ AI' });
  }
  (Array.isArray(items) ? items : []).forEach((item) => {
    if (item?.enabled && item?.hasApiKey && item.providerId) {
      options.push({ id: String(item.providerId), label: String(item.providerId) });
    }
  });
  return options;
}

function BubbleBody({ item, onNavigate, t }) {
  const link = item.error ? settingsLinkFor(item.content, t) : null;
  return (
    <>
      <p className="ntq-assistant-dock__bubble-text">{item.content}</p>
      {link ? (
        <RouterLink
          className="ntq-assistant-dock__settings-link"
          to={link.to}
          onClick={onNavigate}
        >
          {link.label}
        </RouterLink>
      ) : null}
    </>
  );
}

function interactiveHeadTarget(target) {
  if (!(target instanceof Element)) return false;
  return Boolean(
    target.closest(
      'button, a, input, textarea, select, label, .ntq-assistant-dock__window-controls',
    ),
  );
}

function AssistantChatDock() {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState('');
  const [messages, setMessages] = useState([]);
  const [pendingFrames, setPendingFrames] = useState({ top: null, shelf: [] });
  const [sending, setSending] = useState(false);
  const [hint, setHint] = useState('');
  const [needsKey, setNeedsKey] = useState(false);
  const [options, setOptions] = useState([]);
  const [selectedId, setSelectedId] = useState(() => loadDockStore().selectedId || '');
  const [ntqQuota, setNtqQuota] = useState(null);
  const [memberConfigured, setMemberConfigured] = useState(false);
  const [registerUrl, setRegisterUrl] = useState('');
  const [contextTipDismissed, setContextTipDismissed] = useState(false);
  const [layout, setLayout] = useState(() => loadDockLayout());
  const [desktopLayout, setDesktopLayout] = useState(() => isDockLayoutDesktop());
  const listRef = useRef(null);
  const inputRef = useRef(null);
  const panelRef = useRef(null);
  const layoutRef = useRef(layout);
  const dragRef = useRef(null);
  const idRef = useRef(1);
  const typedIdsRef = useRef(new Set());
  const messagesRef = useRef(messages);
  const messagesOwnerRef = useRef('');
  const prevSelectedRef = useRef('');

  messagesRef.current = messages;
  layoutRef.current = layout;

  const latestAssistantId = [...messages].reverse().find((item) => (
    item.role === 'assistant' && !item.error && !item.pending && item.content
  ))?.id ?? null;

  const showContextTip = !contextTipDismissed && isHeavyContext(messages);

  const applyMessages = useCallback((rows, { markAllTyped = true } = {}) => {
    const hydrated = hydrateMessages(rows, { idRef });
    setMessages(hydrated);
    if (markAllTyped) {
      typedIdsRef.current = new Set(hydrated.map((item) => item.id));
    }
    setContextTipDismissed(false);
    return hydrated;
  }, []);

  const scrollToBottom = useCallback(() => {
    const el = listRef.current;
    if (!el) return;
    el.scrollTop = el.scrollHeight;
  }, []);

  const toggleOpen = useCallback(() => {
    setOpen((value) => !value);
  }, []);

  const close = useCallback(() => {
    setOpen(false);
  }, []);

  const resetLayout = useCallback(() => {
    dragRef.current = null;
    document.body.classList.remove('ntq-assistant-dock--gesturing');
    clearDockLayout();
    setLayout(null);
  }, []);

  useEffect(() => {
    const onHelper = (event) => {
      if (event?.detail?.open) setOpen(false);
    };
    window.addEventListener(GLOBAL_HELPER_SESSION_EVENT, onHelper);
    return () => window.removeEventListener(GLOBAL_HELPER_SESSION_EVENT, onHelper);
  }, []);

  useEffect(() => {
    const apply = (snap) => {
      const url = String(snap?.siteUrls?.registerUrl || '').trim();
      const fromProfile = String(snap?.memberProfile?.register_url || '').trim();
      setRegisterUrl(url || fromProfile || FALLBACK_REGISTER_URL);
    };
    apply(getShellSnapshot());
    return subscribeShellSnapshot(apply);
  }, []);

  useEffect(() => {
    if (!open) return undefined;
    const timer = window.setTimeout(() => {
      inputRef.current?.focus();
    }, 40);
    return () => window.clearTimeout(timer);
  }, [open]);

  useEffect(() => {
    if (!open) return undefined;
    const onKey = (event) => {
      if (event.key === 'Escape') setOpen(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open]);

  useEffect(() => {
    const syncDesktop = () => setDesktopLayout(isDockLayoutDesktop());
    syncDesktop();
    const mq = window.matchMedia('(min-width: 768px)');
    const onChange = () => syncDesktop();
    if (mq.addEventListener) mq.addEventListener('change', onChange);
    else mq.addListener(onChange);
    window.addEventListener('resize', syncDesktop);
    return () => {
      if (mq.removeEventListener) mq.removeEventListener('change', onChange);
      else mq.removeListener(onChange);
      window.removeEventListener('resize', syncDesktop);
    };
  }, []);

  useEffect(() => {
    if (!layout || !desktopLayout) return undefined;
    const onResize = () => {
      setLayout((prev) => {
        if (!prev) return prev;
        const next = clampDockLayout(prev);
        persistDockLayout(next);
        return next;
      });
    };
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, [layout, desktopLayout]);

  const commitLayout = useCallback((next) => {
    const clamped = clampDockLayout(next);
    setLayout(clamped);
    persistDockLayout(clamped);
    return clamped;
  }, []);

  const capturePanelRect = useCallback(() => {
    const el = panelRef.current;
    if (!el) return layoutRef.current;
    const rect = el.getBoundingClientRect();
    return clampDockLayout({
      left: rect.left,
      top: rect.top,
      width: rect.width,
      height: rect.height,
    });
  }, []);

  const endPointerGesture = useCallback(() => {
    const gesture = dragRef.current;
    dragRef.current = null;
    document.body.classList.remove('ntq-assistant-dock--gesturing');
    if (!gesture?.layout) return;
    commitLayout(gesture.layout);
  }, [commitLayout]);

  useEffect(() => {
    const onMove = (event) => {
      const gesture = dragRef.current;
      if (!gesture) return;
      event.preventDefault();
      if (gesture.mode === 'move') {
        gesture.layout = clampDockLayout({
          ...gesture.base,
          left: event.clientX - gesture.offsetX,
          top: event.clientY - gesture.offsetY,
        });
      } else if (gesture.mode === 'resize') {
        const { edge, startX, startY, base } = gesture;
        let { left, top, width, height } = base;
        const dx = event.clientX - startX;
        const dy = event.clientY - startY;
        if (edge.includes('e')) width = base.width + dx;
        if (edge.includes('s')) height = base.height + dy;
        if (edge.includes('w')) {
          width = base.width - dx;
          left = base.left + dx;
        }
        if (edge.includes('n')) {
          height = base.height - dy;
          top = base.top + dy;
        }
        gesture.layout = clampDockLayout({ left, top, width, height });
      }
      setLayout(gesture.layout);
    };
    const onUp = () => endPointerGesture();
    window.addEventListener('pointermove', onMove);
    window.addEventListener('pointerup', onUp);
    window.addEventListener('pointercancel', onUp);
    return () => {
      window.removeEventListener('pointermove', onMove);
      window.removeEventListener('pointerup', onUp);
      window.removeEventListener('pointercancel', onUp);
    };
  }, [endPointerGesture]);

  const startMove = useCallback((event) => {
    if (!desktopLayout || !open) return;
    if (event.button != null && event.button !== 0) return;
    if (interactiveHeadTarget(event.target)) return;
    const base = capturePanelRect();
    if (!base) return;
    event.preventDefault();
    document.body.classList.add('ntq-assistant-dock--gesturing');
    dragRef.current = {
      mode: 'move',
      offsetX: event.clientX - base.left,
      offsetY: event.clientY - base.top,
      base,
      layout: base,
    };
    setLayout(base);
  }, [capturePanelRect, desktopLayout, open]);

  const startResize = useCallback((edge) => (event) => {
    if (!desktopLayout || !open) return;
    if (event.button != null && event.button !== 0) return;
    const base = capturePanelRect();
    if (!base) return;
    event.preventDefault();
    event.stopPropagation();
    document.body.classList.add('ntq-assistant-dock--gesturing');
    dragRef.current = {
      mode: 'resize',
      edge,
      startX: event.clientX,
      startY: event.clientY,
      base,
      layout: base,
    };
    setLayout(base);
  }, [capturePanelRect, desktopLayout, open]);

  useEffect(() => {
    const el = listRef.current;
    if (!el) return;
    scrollToBottom();
  }, [messages, open, scrollToBottom]);

  useEffect(() => {
    if (!open) return undefined;
    let cancelled = false;
    Promise.all([
      listAiProviders(),
      fetchMembershipSettings().catch(() => ({ configured: false })),
      fetchAgentSettings().catch(() => null),
    ])
      .then(([items, membership, agentSettings]) => {
        if (cancelled) return;
        const nextOptions = buildAiOptions(items, membership);
        setOptions(nextOptions);
        const storedId = loadDockStore().selectedId;
        const settingsDefault = String(agentSettings?.defaultProviderId || '').trim();
        setSelectedId((current) => {
          if (nextOptions.some((item) => item.id === current)) return current;
          if (storedId && nextOptions.some((item) => item.id === storedId)) return storedId;
          if (settingsDefault && nextOptions.some((item) => item.id === settingsDefault)) {
            return settingsDefault;
          }
          return nextOptions[0]?.id || '';
        });
        setNeedsKey(nextOptions.length === 0);
        setMemberConfigured(Boolean(membership?.configured));
        setHint('');
      })
      .catch((err) => {
        if (!cancelled) {
          setNeedsKey(false);
          setHint(errorMessage(err, t('ui.assistant.err_connect', '无法连接助理服务。')));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [open, t]);

  // SPA 内 dock 挂在 AppShell，切页不丢；刷新则从 localStorage / 本机 transcript 恢复。
  useEffect(() => {
    if (!selectedId) return undefined;
    let cancelled = false;
    const prev = prevSelectedRef.current;

    if (prev && prev !== selectedId && messagesOwnerRef.current === prev) {
      persistDockChat(prev, messagesRef.current);
    }
    if (prev === selectedId) return undefined;

    prevSelectedRef.current = selectedId;
    persistDockSelectedId(selectedId);

    const local = readDockChat(selectedId);
    if (local.length) {
      messagesOwnerRef.current = selectedId;
      applyMessages(local);
      return undefined;
    }

    messagesOwnerRef.current = selectedId;
    setMessages([]);
    typedIdsRef.current = new Set();
    setContextTipDismissed(false);

    if (selectedId !== 'ntq') return undefined;

    fetchAgentSessionHistory({ limit: 20 })
      .then((result) => {
        if (cancelled || prevSelectedRef.current !== 'ntq') return;
        if (result.pendingFrames) setPendingFrames(result.pendingFrames);
        if (!result.messages.length) return;
        messagesOwnerRef.current = 'ntq';
        const hydrated = applyMessages(result.messages);
        persistDockChat('ntq', hydrated);
      })
      .catch(() => {});

    return () => {
      cancelled = true;
    };
  }, [selectedId, applyMessages]);

  useEffect(() => {
    if (!selectedId || sending) return undefined;
    if (messagesOwnerRef.current !== selectedId) return undefined;
    const timer = window.setTimeout(() => {
      persistDockChat(selectedId, messagesRef.current);
    }, 200);
    return () => window.clearTimeout(timer);
  }, [messages, selectedId, sending]);

  useEffect(() => {
    const onUnload = () => {
      if (selectedId && messagesOwnerRef.current === selectedId) {
        persistDockChat(selectedId, messagesRef.current);
      }
    };
    window.addEventListener('beforeunload', onUnload);
    return () => window.removeEventListener('beforeunload', onUnload);
  }, [selectedId]);

  const refreshNtqQuota = useCallback(() => {
    fetchAgentQuota()
      .then((quota) => {
        setNtqQuota(quota?.available ? quota : null);
        if (quota?.available && quota.balance != null) {
          notifyMembershipChanged({ catfood: quota.balance });
        }
      })
      .catch(() => setNtqQuota(null));
  }, []);

  /** 打字结束后再露出消耗，并拉一次真实剩余猫粮（顶栏同步）。 */
  const revealBilling = useCallback((id) => {
    if (id == null) return;
    typedIdsRef.current.add(id);
    let shouldRefresh = false;
    setMessages((prev) => {
      let changed = false;
      const next = prev.map((item) => {
        if (item.id !== id || item.billingReady !== false) return item;
        changed = true;
        shouldRefresh = selectedId === 'ntq';
        return { ...item, billingReady: true };
      });
      return changed ? next : prev;
    });
    if (shouldRefresh) {
      refreshNtqQuota();
    }
  }, [refreshNtqQuota, selectedId]);

  useEffect(() => {
    if (!open || selectedId !== 'ntq') return undefined;
    refreshNtqQuota();
    return undefined;
  }, [open, selectedId, refreshNtqQuota]);

  const resizeDraft = useCallback((el) => {
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 140)}px`;
  }, []);

  const clearChat = useCallback(async () => {
    if (sending) return;
    try {
      if (selectedId === 'ntq') {
        await clearAgentSession();
      }
      clearDockChat(selectedId);
      messagesOwnerRef.current = selectedId;
      setMessages([]);
      setPendingFrames({ top: null, shelf: [] });
      typedIdsRef.current = new Set();
      setHint('');
      setContextTipDismissed(false);
      if (selectedId === 'ntq') refreshNtqQuota();
    } catch (err) {
      setHint(errorMessage(err, t('ui.assistant.err_clear', '清空会话失败')));
    }
  }, [refreshNtqQuota, selectedId, sending, t]);

  const send = useCallback(async (overrideContent) => {
    const content = String(overrideContent != null ? overrideContent : draft).trim();
    if (!content || sending || !selectedId) return;
    const userId = nextId(idRef);
    const pendingId = nextId(idRef);
    setDraft('');
    if (inputRef.current) {
      inputRef.current.style.height = '';
    }
    setSending(true);
    setMessages((prev) => [
      ...prev.map((item) => (
        item.role === 'assistant' && item.suggestions?.length
          ? { ...item, suggestions: undefined }
          : item
      )),
      { id: userId, role: 'user', content },
      {
        id: pendingId,
        role: 'assistant',
        content: '',
        pending: true,
        pendingKind: selectedId === 'ntq' ? 'work' : 'ask',
        pendingUserText: content,
      },
    ]);
    try {
      const startedAt = Date.now();
      const result = await runAgent({
        content,
        providerId: selectedId === 'ntq' ? 'ntq' : selectedId,
      }, {
        onProgress: (progress) => {
          setMessages((prev) => prev.map((item) => (
            item.id === pendingId && item.pending
              ? {
                ...item,
                liveStep: progress.step || item.liveStep || '',
                toolCount: progress.toolCount,
              }
              : item
          )));
        },
      });
      const spent = selectedId === 'ntq' ? result.catfoodSpent : null;
      const durationMs = Date.now() - startedAt;
      if (result.pendingFrames) setPendingFrames(result.pendingFrames);
      const rawReply = result.reply || t('ui.assistant.empty_reply', '（空回复）');
      const { body, suggestions, showDisclaimer } = splitAssistantReply(rawReply);
      // 气泡黄条：仅后端在回测/扫描结果写入硬免责时为 true（页脚另有总免责）
      const mode = result.mode || (selectedId === 'ntq' ? 'ask' : undefined);
      setMessages((prev) => prev.map((item) => (
        item.id === pendingId
          ? {
            ...item,
            pending: false,
            content: body || rawReply,
            suggestions: suggestions.length ? suggestions : undefined,
            showDisclaimer: Boolean(showDisclaimer),
            mode,
            catfoodSpent: spent,
            durationMs,
            billingReady: false,
          }
          : item
      )));
    } catch (err) {
      setMessages((prev) => prev.map((item) => (
        item.id === pendingId
          ? {
            ...item,
            pending: false,
            error: true,
            content: errorMessage(err, t('ui.assistant.err_chat', '对话失败')),
            billingReady: true,
          }
          : item
      )));
      if (selectedId === 'ntq') refreshNtqQuota();
    } finally {
      setSending(false);
    }
  }, [draft, refreshNtqQuota, selectedId, sending, t]);

  const sendNextStep = useCallback((text) => {
    void send(text);
  }, [send]);

  const onDraftKeyDown = (event) => {
    if (event.nativeEvent.isComposing || event.keyCode === 229) return;
    if (event.key !== 'Enter') return;
    if (event.shiftKey) return;
    event.preventDefault();
    send();
  };

  return (
    <div className="ntq-assistant-dock">
      <div className="ntq-assistant-dock__fab-slot">
        <RainbowButton
          size="lg"
          glow
          quiet={open}
          mark={open ? '' : 'ai'}
          icon={open ? 'chevronRight' : ''}
          onClick={toggleOpen}
          aria-label={open
            ? t('ui.assistant.aria_close', '收起新茶')
            : t('ui.assistant.aria_open', '打开新茶')}
          aria-expanded={open}
          aria-controls="ntq-assistant-dialog"
        />
      </div>

      {open ? (
        <section
          ref={panelRef}
          id="ntq-assistant-dialog"
          className={[
            'ntq-assistant-dock__panel',
            desktopLayout && layout ? 'is-placed' : '',
            desktopLayout ? 'is-desktop-layout' : '',
          ].filter(Boolean).join(' ')}
          style={desktopLayout && layout
            ? {
              left: layout.left,
              top: layout.top,
              width: layout.width,
              height: layout.height,
              right: 'auto',
            }
            : undefined}
          role="dialog"
          aria-modal="false"
          aria-label={t('ui.assistant.dialog_aria', '新茶')}
        >
          <header
            className={[
              'ntq-assistant-dock__head',
              desktopLayout ? 'is-draggable' : '',
            ].filter(Boolean).join(' ')}
            onPointerDown={startMove}
          >
            <div className="ntq-assistant-dock__brand">
              <img
                className="ntq-assistant-dock__mascot"
                src="/logo.png"
                alt=""
              />
              <div className="ntq-assistant-dock__head-text">
                <p className="ntq-assistant-dock__title">
                  {t('ui.assistant.title', '您好，我是新茶，有什么可以帮到您？')}
                </p>
                <p className="ntq-assistant-dock__subtitle">
                  {selectedId === 'ntq'
                    ? t(
                      'ui.assistant.subtitle_ntq',
                      '可以问策略、回测和扫描；我会在本机执行工具（走 NTQ 会员额度）。',
                    )
                    : t(
                      'ui.assistant.subtitle_byok',
                      '可以问策略、回测和扫描；我会在本机执行工具（走您自己的 API Key，不计 NTQ 猫粮）。',
                    )}
                </p>
              </div>
            </div>
            <div className="ntq-assistant-dock__window-controls">
              <div className="ntq-assistant-dock__window-dots">
                {desktopLayout && layout ? (
                  <button
                    type="button"
                    className="ntq-assistant-dock__window-reset"
                    onClick={resetLayout}
                    aria-label={t('ui.assistant.reset_layout', '回到默认')}
                    title={t('ui.assistant.reset_layout_title', '恢复默认位置与大小')}
                  />
                ) : null}
                <button
                  type="button"
                  className="ntq-assistant-dock__window-close"
                  onClick={close}
                  aria-label={t('ui.assistant.aria_close', '收起新茶')}
                  title={t('ui.assistant.aria_close', '收起新茶')}
                />
              </div>
              <button
                type="button"
                className="ntq-assistant-dock__clear"
                onClick={clearChat}
                disabled={sending || messages.length === 0}
              >
                {t('ui.assistant.clear_chat', '清空会话')}
              </button>
            </div>
          </header>
          {desktopLayout ? (
            <>
              <span
                className="ntq-assistant-dock__resize ntq-assistant-dock__resize--e"
                onPointerDown={startResize('e')}
                aria-hidden="true"
              />
              <span
                className="ntq-assistant-dock__resize ntq-assistant-dock__resize--s"
                onPointerDown={startResize('s')}
                aria-hidden="true"
              />
              <span
                className="ntq-assistant-dock__resize ntq-assistant-dock__resize--se"
                onPointerDown={startResize('se')}
                aria-hidden="true"
              />
            </>
          ) : null}

          <div ref={listRef} className="ntq-assistant-dock__messages">
            {showContextTip ? (
              <div className="ntq-assistant-dock__context-tip" role="status">
                <p className="ntq-assistant-dock__context-tip-text">
                  {t(
                    'ui.assistant.context_tip',
                    '对话已经比较长，继续追问会多耗猫粮。策略与回测结果在本机，可放心开新会话。',
                  )}
                </p>
                <div className="ntq-assistant-dock__context-tip-actions">
                  <button
                    type="button"
                    className="ntq-assistant-dock__context-tip-btn"
                    onClick={clearChat}
                    disabled={sending}
                  >
                    {t('ui.assistant.new_session', '新开会话')}
                  </button>
                  <button
                    type="button"
                    className="ntq-assistant-dock__context-tip-dismiss"
                    onClick={() => setContextTipDismissed(true)}
                  >
                    {t('ui.assistant.got_it', '知道了')}
                  </button>
                </div>
              </div>
            ) : null}
            {messages.length === 0 ? (
              <p className="ntq-assistant-dock__empty">
                {needsKey ? (
                  <>
                    {t(
                      'ui.assistant.empty_needs_key',
                      '还没有可用的 AI。可以在设置里填写自己的 API Key，或到官网注册会员，把通用凭证放进设置。',
                    )}
                    {' '}
                    <RouterLink
                      className="ntq-assistant-dock__settings-link"
                      to="/settings/ai"
                      onClick={close}
                    >
                      {t('ui.assistant.link_config_ai', '自己配置 AI')}
                    </RouterLink>
                    {registerUrl ? (
                      <>
                        {' '}
                        <a
                          className="ntq-assistant-dock__settings-link"
                          href={registerUrl}
                          target="_blank"
                          rel="noreferrer"
                        >
                          {t('ui.assistant.link_become_member', '成为会员')}
                        </a>
                        {' '}
                      </>
                    ) : null}
                    <RouterLink
                      className="ntq-assistant-dock__settings-link"
                      to="/settings/membership"
                      onClick={close}
                    >
                      {t('ui.assistant.link_put_settings', '放入设置')}
                    </RouterLink>
                  </>
                ) : (hint || t('ui.assistant.listening', '新茶在听。'))}
              </p>
            ) : null}
            {messages.map((item) => {
              const choices = (
                !item.pending
                && !item.error
                && item.billingReady
                && Array.isArray(item.suggestions)
              ) ? item.suggestions.filter(Boolean).slice(0, 2) : [];
              return (
                <div key={item.id} className="ntq-assistant-dock__turn">
                  <div
                    className={[
                      'ntq-assistant-dock__bubble',
                      `is-${item.role}`,
                      item.error ? 'is-error' : '',
                      item.pending ? 'is-pending' : '',
                    ].filter(Boolean).join(' ')}
                  >
                    {item.pending ? (
                      <PendingStream
                        step={item.liveStep || ''}
                        onTick={scrollToBottom}
                      />
                    ) : item.role === 'assistant' && !item.error ? (
                      <AssistantReplyStream
                        body={item.content}
                        spent={item.catfoodSpent}
                        durationMs={item.durationMs}
                        suggestions={[]}
                        showDisclaimer={Boolean(item.showDisclaimer)}
                        animate={item.id === latestAssistantId && !typedIdsRef.current.has(item.id)}
                        onProgress={scrollToBottom}
                        onComplete={() => revealBilling(item.id)}
                      />
                    ) : (
                      <BubbleBody
                        item={item}
                        onNavigate={close}
                        t={t}
                      />
                    )}
                  </div>
                  {choices.length ? (
                    <div
                      className="ntq-assistant-dock__choices"
                      role="group"
                      aria-label={t('ui.assistant.next_steps_aria', '建议的下一步')}
                    >
                      {choices.map((text) => (
                        <button
                          key={text}
                          type="button"
                          className="ntq-assistant-dock__next-step"
                          disabled={sending}
                          onClick={() => sendNextStep(text)}
                        >
                          <span className="ntq-assistant-dock__next-step-text">{text}</span>
                          <span className="ntq-assistant-dock__next-step-arrow" aria-hidden="true">→</span>
                        </button>
                      ))}
                    </div>
                  ) : null}
                </div>
              );
            })}
          </div>

          {!memberConfigured ? (
            <p className="ntq-assistant-dock__framework-hint" role="note">
              {t(
                'ui.assistant.framework_hint',
                '当前为开源框架态（本地准则，可被本机修改）。使用 NTQ 会员通道时，官网会在每次补全强制注入产品准则。',
              )}
            </p>
          ) : null}

          <div className="ntq-assistant-dock__ai-rule" role="note">
            <span className="ntq-assistant-dock__ai-rule-line" aria-hidden="true" />
            <span className="ntq-assistant-dock__ai-rule-text">
              {t(
                'ui.assistant.ai_disclaimer',
                '以上内容由 AI 生成，可能不准确，请谨慎使用',
              )}
            </span>
            <span className="ntq-assistant-dock__ai-rule-line" aria-hidden="true" />
          </div>

          {sending ? (
            <p className="ntq-assistant-dock__tool-count" role="status">
              {t(
                'ui.assistant.tool_count',
                '已调用工具 {n} 次',
                {
                  n: messages.reduce(
                    (max, item) => (item.pending ? Math.max(max, Number(item.toolCount) || 0) : max),
                    0,
                  ),
                },
              )}
            </p>
          ) : null}

          {selectedId === 'ntq' && (pendingFrames.top || pendingFrames.shelf.length) ? (
            <div className="ntq-assistant-dock__frames">
              {pendingFrames.top ? (
                <button
                  type="button"
                  className="ntq-assistant-dock__frame ntq-assistant-dock__frame--top"
                  disabled={sending}
                  onClick={() => send('先放下')}
                >
                  {pendingFrames.top.goal || '当前这件事'}
                  <span>先放下</span>
                </button>
              ) : null}
              {pendingFrames.shelf.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  className="ntq-assistant-dock__frame"
                  disabled={sending}
                  onClick={() => {
                    focusAgentPending({ taskId: item.id })
                      .then((result) => setPendingFrames(result.pendingFrames))
                      .catch((err) => setHint(errorMessage(err, '没能放回这件')));
                  }}
                >
                  {item.goal || '刚才的事'}
                </button>
              ))}
            </div>
          ) : null}

          <form
            className="ntq-assistant-dock__composer"
            onSubmit={(event) => {
              event.preventDefault();
              send();
            }}
          >
            <p className="ntq-assistant-dock__composer-hint">
              {t('ui.assistant.composer_hint', 'Enter 发送 · Shift+Enter 换行')}
            </p>
            <textarea
              ref={inputRef}
              className="ntq-assistant-dock__input"
              value={draft}
              onChange={(event) => {
                setDraft(event.target.value);
                resizeDraft(event.target);
              }}
              onKeyDown={onDraftKeyDown}
              placeholder={selectedId === 'ntq'
                ? t('ui.assistant.placeholder_ntq', '例如：帮我建一个双均线策略并回测')
                : t(
                  'ui.assistant.placeholder_byok',
                  '可以问任何 NTQ 问题，例如：我该怎么制定一个策略？',
                )}
              rows={2}
              disabled={sending}
              aria-label={t('ui.assistant.input_aria', '给新茶的问题')}
            />
            <div className="ntq-assistant-dock__actions">
              <span className="ntq-assistant-dock__quota" aria-live="polite">
                {selectedId === 'ntq' && sending
                  ? (
                    messages.find((m) => m.pending)?.liveStep
                    || t('ui.assistant.pending.starting', '正在开始')
                  )
                  : selectedId === 'ntq' && ntqQuota
                    ? `${Number(ntqQuota.balance).toFixed(2)} ${
                      !ntqQuota.currency
                      || ntqQuota.currency === 'catfood'
                      || ntqQuota.currency === '猫粮'
                        ? t('ui.assistant.catfood', '猫粮')
                        : ntqQuota.currency
                    }`
                    : ''}
              </span>
              <div className="ntq-assistant-dock__actions-end">
                {options.length > 0 ? (
                  <select
                    className="ntq-assistant-dock__picker"
                    value={selectedId}
                    onChange={(event) => setSelectedId(event.target.value)}
                    disabled={sending}
                    aria-label={t('ui.assistant.picker_aria', '选择 AI')}
                  >
                    {options.map((item) => (
                      <option key={item.id} value={item.id}>{item.label}</option>
                    ))}
                  </select>
                ) : null}
                <button
                  type="submit"
                  className="ntq-assistant-dock__send"
                  disabled={sending || !draft.trim() || !selectedId}
                >
                  {t('ui.assistant.send', '发送')}
                </button>
              </div>
            </div>
          </form>
        </section>
      ) : null}
    </div>
  );
}

export default AssistantChatDock;
