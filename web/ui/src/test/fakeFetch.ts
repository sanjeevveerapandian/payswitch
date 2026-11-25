// A stand-in for the network in component tests: each test says what each URL answers, and can
// check afterwards what was sent. No real server is needed.
import { vi } from 'vitest';

export interface Call { method: string; url: string; body: unknown }
type Answer = { status?: number; body?: unknown } | ((call: Call) => { status?: number; body?: unknown });

export function fakeFetch(routes: Record<string, Answer>) {
  const calls: Call[] = [];
  const fn = vi.fn(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? 'GET';
    const call = { method, url, body: init?.body ? JSON.parse(String(init.body)) : undefined };
    calls.push(call);
    const key = Object.keys(routes).find(k => k === `${method} ${url}` || (k.endsWith('*') && `${method} ${url}`.startsWith(k.slice(0, -1))));
    if (!key) return new Response(JSON.stringify({ title: 'Not Found' }), { status: 404 });
    const route = routes[key];
    const answer = typeof route === 'function' ? route(call) : route;
    return new Response(answer.body === undefined ? '' : JSON.stringify(answer.body), { status: answer.status ?? 200 });
  });
  vi.stubGlobal('fetch', fn);
  return calls;
}
