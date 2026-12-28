import request, { API_VERSION_PREFIX, HTTP_TIMEOUT_MS } from 'service/request';

const API_AGENT_RUN = `${API_VERSION_PREFIX}/agent/run`;
const API_AGENT_RUN_START = `${API_VERSION_PREFIX}/agent/run/start`;
const API_AGENT_RUN_PROGRESS = `${API_VERSION_PREFIX}/agent/run/progress`;
const API_AGENT_QUOTA = `${API_VERSION_PREFIX}/agent/quota`;
const API_AGENT_SESSION_CLEAR = `${API_VERSION_PREFIX}/agent/session/clear`;
const API_AGENT_SESSION_FOCUS = `${API_VERSION_PREFIX}/agent/session/focus`;
const API_AGENT_SESSION_HISTORY = `${API_VERSION_PREFIX}/agent/session/history`;
const API_AGENT_SETTINGS = `${API_VERSION_PREFIX}/agent/settings`;

/** UI 轮询间隔：靠 turn 心跳保活，勿再挂超长同步 POST。 */
const AGENT_PROGRESS_POLL_MS = 1000;
const AGENT_PROGRESS_MAX_WAIT_MS = HTTP_TIMEOUT_MS.AGENT;

/**
 * @returns {Promise<{
 *   available: boolean,
 *   balance: number|null,
 *   tokenBalance: number|null,
 *   currency: string,
 *   usage: object|null,
 *   models: object|null,
 *   limit: number|null,
 *   remaining: number|null,
 * }>}
 */
export async function fetchAgentQuota() {
  const json = await request.getJson(API_AGENT_QUOTA);
  const m = json?.message || {};
  const balance = m.balance == null ? null : Number(m.balance);
  const tokenBalance = m.token_balance == null ? null : Number(m.token_balance);
  const remaining = m.remaining == null ? balance : Number(m.remaining);
  const limit = m.limit == null ? null : Number(m.limit);
  return {
    available: Boolean(m.available) && Number.isFinite(remaining),
    balance: Number.isFinite(balance) ? Number(balance.toFixed(2)) : null,
    tokenBalance: Number.isFinite(tokenBalance) ? tokenBalance : null,
    currency: String(m.currency || '猫粮'),
    usage: m.usage && typeof m.usage === 'object' ? m.usage : null,
    models: m.models && typeof m.models === 'object' ? m.models : null,
    limit: Number.isFinite(limit) ? limit : null,
    remaining: Number.isFinite(remaining) ? Number(Number(remaining).toFixed(2)) : null,
  };
}

function sleep(ms) {
  return new Promise((resolve) => {
    window.setTimeout(resolve, ms);
  });
}

function mapPendingFrames(raw) {
  const frames = raw?.pendingFrames || raw?.pending_frames || {};
  const top = frames.top && frames.top.id ? frames.top : null;
  const shelf = Array.isArray(frames.shelf)
    ? frames.shelf.filter((item) => item && item.id)
    : [];
  return { top, shelf };
}

function mapAgentResult(m) {
  const spent = m?.catfoodSpent == null ? m?.catfood_spent : m.catfoodSpent;
  const balance = m?.balance;
  const mode = String(m?.mode || '').trim().toLowerCase();
  return {
    reply: String(m?.reply || ''),
    sessionId: String(m?.sessionId || 'default'),
    pendingFrames: mapPendingFrames(m),
    mode: mode === 'work' || mode === 'ask' ? mode : (m?.handoff ? 'work' : 'ask'),
    catfoodSpent: spent == null || spent === '' || Number.isNaN(Number(spent))
      ? null
      : Number(Number(spent).toFixed(2)),
    balance: balance == null || balance === '' || Number.isNaN(Number(balance))
      ? null
      : Number(Number(balance).toFixed(2)),
  };
}

/**
 * 启动一轮异步执行（立刻返回 turnId）。
 * @param {{ content: string, sessionId?: string, providerId?: string }} body
 */
export async function startAgentRun(body) {
  const json = await request.postJson(API_AGENT_RUN_START, {
    timeoutMs: HTTP_TIMEOUT_MS.DEFAULT,
    body: {
      content: String(body?.content || ''),
      sessionId: String(body?.sessionId || '').trim() || undefined,
      providerId: String(body?.providerId || '').trim() || undefined,
    },
  });
  const m = json?.message || {};
  return {
    turnId: String(m.turnId || m.turn_id || '').trim(),
    sessionId: String(m.sessionId || 'default'),
    status: String(m.status || 'running'),
    phase: String(m.phase || ''),
  };
}

/**
 * @param {string} turnId
 */
export async function fetchAgentRunProgress(turnId) {
  const tid = encodeURIComponent(String(turnId || '').trim());
  const json = await request.getJson(`${API_AGENT_RUN_PROGRESS}?turnId=${tid}`, {
    timeoutMs: HTTP_TIMEOUT_MS.POLL,
  });
  return json?.message || null;
}

function mapProgress(progress) {
  const toolCount = Number(progress?.toolCount);
  const elapsedMs = Number(progress?.elapsedMs);
  return {
    status: String(progress?.status || '').toLowerCase(),
    step: String(progress?.step || '').trim(),
    toolCount: Number.isFinite(toolCount) ? toolCount : 0,
    elapsedMs: Number.isFinite(elapsedMs) ? elapsedMs : 0,
    error: String(progress?.error || ''),
  };
}

/**
 * UI 主路径：start + 短轮询 progress（靠服务端心跳刷新 updatedAt）。
 * @param {{ content: string, sessionId?: string, providerId?: string }} body
 * @param {{ onProgress?: (progress: { status: string, step: string, toolCount: number, elapsedMs: number }) => void }} [opts]
 * @returns {Promise<{
 *   reply: string,
 *   sessionId: string,
 *   mode: 'ask'|'work'|string,
 *   catfoodSpent: number|null,
 *   balance: number|null,
 *   toolCount: number,
 *   elapsedMs: number,
 * }>}
 */
export async function runAgent(body, opts = {}) {
  const started = await startAgentRun(body);
  const turnId = String(started.turnId || '').trim();
  if (!turnId) {
    throw new Error('助理未返回 turnId');
  }
  const onProgress = typeof opts.onProgress === 'function' ? opts.onProgress : null;
  const deadline = Date.now() + AGENT_PROGRESS_MAX_WAIT_MS;
  while (Date.now() < deadline) {
    const raw = await fetchAgentRunProgress(turnId);
    const progress = mapProgress(raw);
    onProgress?.(progress);
    if (progress.status === 'completed') {
      return {
        ...mapAgentResult(raw),
        toolCount: progress.toolCount,
        elapsedMs: progress.elapsedMs,
      };
    }
    if (progress.status === 'failed') {
      throw new Error(progress.error || '助理执行失败');
    }
    await sleep(AGENT_PROGRESS_POLL_MS);
  }
  throw new Error('助理回合等待超时');
}

/**
 * 同步跑完一轮（调试/兼容）。产品 UI 请用 ``runAgent``（异步+心跳）。
 */
export async function runAgentSync(body) {
  const json = await request.postJson(API_AGENT_RUN, {
    timeoutMs: HTTP_TIMEOUT_MS.AGENT,
    body: {
      content: String(body?.content || ''),
      sessionId: String(body?.sessionId || '').trim() || undefined,
      providerId: String(body?.providerId || '').trim() || undefined,
    },
  });
  return mapAgentResult(json?.message || {});
}

/**
 * @param {{ sessionId?: string }} [body]
 * @returns {Promise<{ cleared: boolean, sessionId: string }>}
 */
export async function focusAgentPending(body = {}) {
  const json = await request.postJson(API_AGENT_SESSION_FOCUS, {
    body: {
      sessionId: String(body?.sessionId || '').trim() || undefined,
      taskId: String(body?.taskId || '').trim(),
    },
  });
  const m = json?.message || {};
  return {
    sessionId: String(m.sessionId || 'default'),
    focused: String(m.focused || ''),
    pendingFrames: mapPendingFrames(m),
  };
}

export async function clearAgentSession(body = {}) {
  const json = await request.postJson(API_AGENT_SESSION_CLEAR, {
    body: {
      sessionId: String(body?.sessionId || '').trim() || undefined,
    },
  });
  const m = json?.message || {};
  return {
    cleared: Boolean(m.cleared),
    sessionId: String(m.sessionId || 'default'),
  };
}

/**
 * @param {{ sessionId?: string, limit?: number }} [body]
 * @returns {Promise<{ sessionId: string, messages: Array<{ role: string, content: string }> }>}
 */
export async function fetchAgentSessionHistory(body = {}) {
  const params = new URLSearchParams();
  const sessionId = String(body?.sessionId || '').trim();
  if (sessionId) params.set('sessionId', sessionId);
  params.set('limit', String(body?.limit == null ? 20 : body.limit));
  const url = `${API_AGENT_SESSION_HISTORY}?${params.toString()}`;
  const json = await request.getJson(url);
  const m = json?.message || {};
  const rows = Array.isArray(m.messages) ? m.messages : [];
  return {
    sessionId: String(m.sessionId || 'default'),
    pendingFrames: mapPendingFrames(m),
    messages: rows
      .filter((item) => item && (item.role === 'user' || item.role === 'assistant') && item.content)
      .map((item) => ({
        role: item.role === 'user' ? 'user' : 'assistant',
        content: String(item.content),
      })),
  };
}

/**
 * @returns {Promise<{
 *   defaultProviderId: string,
 *   contextPrompt: string,
 *   contextPromptMaxChars: number,
 *   preferences: string[],
 *   preferenceMaxRules: number,
 *   preferenceMaxChars: number,
 * }>}
 */
export async function fetchAgentSettings() {
  const json = await request.getJson(API_AGENT_SETTINGS);
  const m = json?.message || {};
  const prefs = Array.isArray(m.preferences) ? m.preferences : [];
  return {
    defaultProviderId: String(m.defaultProviderId || 'ntq').trim() || 'ntq',
    contextPrompt: String(m.contextPrompt || ''),
    contextPromptMaxChars: Number(m.contextPromptMaxChars) || 2000,
    preferences: prefs.map((item) => String(item || '').trim()).filter(Boolean),
    preferenceMaxRules: Number(m.preferenceMaxRules) || 40,
    preferenceMaxChars: Number(m.preferenceMaxChars) || 200,
  };
}

/**
 * @param {{
 *   defaultProviderId?: string,
 *   contextPrompt?: string,
 *   preferences?: string[],
 * }} body
 */
export async function saveAgentSettings(body) {
  const payload = {};
  if (body && Object.prototype.hasOwnProperty.call(body, 'defaultProviderId')) {
    payload.defaultProviderId = String(body.defaultProviderId || '').trim() || 'ntq';
  }
  if (body && Object.prototype.hasOwnProperty.call(body, 'contextPrompt')) {
    payload.contextPrompt = String(body.contextPrompt || '');
  }
  if (body && Object.prototype.hasOwnProperty.call(body, 'preferences')) {
    payload.preferences = Array.isArray(body.preferences)
      ? body.preferences.map((item) => String(item || '').trim()).filter(Boolean)
      : [];
  }
  const json = await request.putJson(API_AGENT_SETTINGS, { body: payload });
  const m = json?.message || {};
  const prefs = Array.isArray(m.preferences) ? m.preferences : [];
  return {
    defaultProviderId: String(m.defaultProviderId || 'ntq').trim() || 'ntq',
    contextPrompt: String(m.contextPrompt || ''),
    contextPromptMaxChars: Number(m.contextPromptMaxChars) || 2000,
    preferences: prefs.map((item) => String(item || '').trim()).filter(Boolean),
    preferenceMaxRules: Number(m.preferenceMaxRules) || 40,
    preferenceMaxChars: Number(m.preferenceMaxChars) || 200,
  };
}
