const { defineConfig } = require('@playwright/test');
const fs = require('node:fs');
const path = require('node:path');

const executable = process.env.WORKFLOW_HEADLESS_SHELL;
if (!executable || path.basename(executable).toLowerCase() !== 'chrome-headless-shell.exe' || !fs.existsSync(executable)) {
  throw new Error('確認済みのHeadless Shellがありません。setup.ps1 -Profile Allを実行してください。Edge等には切り替えません。');
}
const origin = new URL(process.env.APP_URL);
if (origin.protocol !== 'http:' || origin.hostname !== '127.0.0.1') {
  throw new Error('画面試験の接続先は127.0.0.1のローカルサーバーに限定します。');
}

module.exports = defineConfig({
  testDir: __dirname,
  testMatch: 'browser.spec.cjs',
  workers: 1,
  retries: 0,
  timeout: 10000,
  expect: { timeout: 2000 },
  outputDir: process.env.PW_ARTIFACTS,
  reporter: [['line'], ['junit', { outputFile: process.env.JUNIT_REPORT }]],
  use: {
    headless: true,
    launchOptions: {
      executablePath: executable,
      args: [
        '--disable-crash-reporter',
        '--no-system-proxy-config-service',
        '--proxy-server=http://127.0.0.1:9',
        '--proxy-bypass-list=127.0.0.1;localhost',
        '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1, EXCLUDE localhost',
        '--force-webrtc-ip-handling-policy=disable_non_proxied_udp',
      ],
    },
    // Do not inherit a system proxy or a personal browser profile.
    proxy: { server: 'http://127.0.0.1:9', bypass: '127.0.0.1,localhost' },
    serviceWorkers: 'block',
    baseURL: origin.origin,
    screenshot: 'only-on-failure',
  },
});
