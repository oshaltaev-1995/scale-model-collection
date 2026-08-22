const target = process.env['SMC_BACKEND_PROXY_TARGET'] ?? 'http://localhost:8000';

module.exports = {
  '/api': { target, secure: false, changeOrigin: true },
  '/health': { target, secure: false, changeOrigin: true },
};
