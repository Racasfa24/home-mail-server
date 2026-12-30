import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import vm from "node:vm";

let now = 0;
let redirected;
let touches = 0;
const timers = [];
const listeners = {};
const stayButton = {disabled: false, matches: selector => selector === "[data-stay-session]"};
const error = {hidden: true};
const dialog = {
  open: false,
  showModal() { this.open = true; },
  close() { this.open = false; },
  querySelector(selector) { return selector === "[data-stay-session]" ? stayButton : error; },
};
const document = {
  documentElement: {classList: {add() {}}},
  body: {dataset: {sessionIdleAge: "0", sessionCsrf: "test", sessionTouchUrl: "/perfiles/sesion/actividad", profilePickerUrl: "/perfiles"}},
  querySelector(selector) { return selector === "#session-idle-dialog" ? dialog : null; },
  querySelectorAll() { return []; },
  addEventListener(name, callback) { (listeners[name] ??= []).push(callback); },
};
const context = {
  document,
  window: {addEventListener() {}},
  location: {assign(url) { redirected = url; }},
  matchMedia: () => ({matches: false, addEventListener() {}}),
  DOMParser: class {},
  Date: class extends Date { static now() { return now; } },
  URLSearchParams,
  fetch: async () => { touches += 1; return {ok: true, status: 204}; },
  setTimeout(callback, delay) { const timer = {callback, delay, cancelled: false}; timers.push(timer); return timer; },
  clearTimeout(timer) { if (timer) timer.cancelled = true; },
};
vm.runInNewContext(readFileSync(new URL("../app/mail_archive_ui/static/archive.js", import.meta.url), "utf8"), context);

function fire(delay) {
  const timer = timers.find(item => !item.cancelled && item.delay === delay);
  assert.ok(timer, `timer ${delay} ms`);
  timer.cancelled = true;
  now += delay;
  timer.callback();
}

fire(300000);
assert.equal(dialog.open, true);
listeners.click[0]({defaultPrevented: false, button: 0, target: {closest: selector => selector === "button" ? stayButton : null}});
await new Promise(resolve => setImmediate(resolve));
assert.equal(touches, 1);
assert.equal(dialog.open, false);
fire(300000);
assert.equal(dialog.open, true);
fire(60000);
assert.equal(redirected, "/perfiles");
