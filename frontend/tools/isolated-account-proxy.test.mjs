import assert from 'node:assert/strict';
import test from 'node:test';
import {
  isolatedAccountTarget,
  originFormUrl,
  usesIsolatedAccountApi,
} from './isolated-account-proxy.mjs';

test('raw network-path and absolute-form requests cannot forward local cookies off-origin', () => {
  const origin = 'http://127.0.0.1:18139';
  for (const raw of [
    '//attacker.example/api/test',
    'http://attacker.example/api/test',
    '/\\attacker.example/api/test',
    '/api/\naccount',
  ]) {
    assert.throws(() => originFormUrl(raw, origin));
  }
  assert.equal(
    originFormUrl('/api/v1/account/profile?x=1', origin).href,
    `${origin}/api/v1/account/profile?x=1`,
  );
});

test('review target cannot address production, other hosts or redirect paths', () => {
  assert.equal(isolatedAccountTarget(undefined), null);
  assert.equal(isolatedAccountTarget('http://127.0.0.1:18139').origin, 'http://127.0.0.1:18139');
  for (const value of [
    'https://omaverstas.com',
    'http://localhost:18139',
    'http://127.0.0.1:8000',
    'http://user:password@127.0.0.1:18139',
    'http://127.0.0.1:18139/api',
    'http://127.0.0.1:18139/?redirect=https://omaverstas.com',
  ])
    assert.throws(() => isolatedAccountTarget(value));
});

test('only private account review namespaces use the isolated API', () => {
  for (const path of [
    '/api/v1/auth/login',
    '/api/v1/account/password',
    '/api/v1/wishlist?page=2',
    '/api/v1/legal/configuration',
  ]) {
    assert.equal(usesIsolatedAccountApi(path), true);
  }
  for (const path of [
    '/api/v1/catalogue/items',
    '/api/v1/catalogue/manage/items',
    '/api/v1/owner-admin/users',
    '/api/v1/accounts',
    '//omaverstas.com/api/v1/account',
    '/api/v1/%61ccount/profile',
  ]) {
    assert.equal(usesIsolatedAccountApi(path), false);
  }
});
