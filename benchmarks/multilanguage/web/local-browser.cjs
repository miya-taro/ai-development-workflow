// Local application tests fail if the page attempts an external request.
const { test: base, expect } = require('@playwright/test');

const test = base.extend({
  _localNetwork: [async ({ context, baseURL }, use) => {
    const origin = new URL(baseURL).origin;
    const blocked = [];
    const permitted = (target) => {
      const url = new URL(target);
      const protocol = url.protocol.replace('ws', 'http');
      return `${protocol}//${url.host}` === origin;
    };
    await context.route('**/*', async route => {
      if (permitted(route.request().url())) return route.continue();
      blocked.push(new URL(route.request().url()).origin);
      return route.abort('blockedbyclient');
    });
    await context.routeWebSocket('**/*', socket => {
      if (permitted(socket.url())) return socket.connectToServer();
      blocked.push(new URL(socket.url()).origin);
      socket.close();
    });
    await use();
    expect(blocked, '外部通信が要求されました。試験対象のURL・外部依存を確認してください。').toEqual([]);
  }, { auto: true }],
});

module.exports = { test, expect };
