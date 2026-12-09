const { createProxyMiddleware } = require('http-proxy-middleware');

/**
 * 开发模式 /api → 共享 BFF :8888。
 * Agent UI 已改 start+progress 短轮询（心跳），单次请求应远短于本值。
 * 仍保留较长上限：兼容同步 /agent/run、setup 长步，以及偶发冷启动。
 */
const DEV_PROXY_TIMEOUT_MS = 900_000;

module.exports = function setupProxy(app) {
  app.use(
    '/api',
    createProxyMiddleware({
      target: 'http://localhost:8888',
      changeOrigin: true,
      logLevel: 'warn',
      proxyTimeout: DEV_PROXY_TIMEOUT_MS,
      timeout: DEV_PROXY_TIMEOUT_MS,
    }),
  );
};
