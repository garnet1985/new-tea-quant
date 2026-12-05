import request, { HTTP_TIMEOUT_MS } from 'service/request';

/** @returns {Promise<object>} */
export async function probeAppUpdate() {
  const json = await request.getJson('/api/v1/update/probe', {
    timeoutMs: HTTP_TIMEOUT_MS.POLL,
  });
  return json?.message || {};
}

/** @returns {Promise<object>} */
export async function fetchUpdateStatus() {
  const json = await request.getJson('/api/v1/update/status', {
    timeoutMs: HTTP_TIMEOUT_MS.POLL,
  });
  return json?.message || {};
}

/** @param {object} session */
export async function saveUpdateSession(session) {
  const json = await request.postJson('/api/v1/update/session', {
    body: session || {},
  });
  return json?.message || {};
}

/**
 * @param {object} [payload]
 * @param {object} [payload.session]
 */
export async function startAppUpdate(payload = {}) {
  const json = await request.postJson('/api/v1/update/start', {
    body: payload,
  });
  return json?.message || {};
}

/** @returns {Promise<{ session: object|null, has_message: boolean }>} */
export async function consumeUpdateCompletion() {
  const json = await request.postJson('/api/v1/update/completion', {
    body: {},
  });
  return json?.message || { session: null, has_message: false };
}
