import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import vm from "node:vm";

let focused;
let onKeydown;
let selected = false;
const cards = Array.from({length: 3}, () => ({
  open: false,
  inert: false,
  onToggle: null,
  addEventListener(name, callback) { if (name === "toggle") this.onToggle = callback; },
  querySelector(selector) {
    return {focus() { focused = selector === "summary" ? "summary" : "password"; }};
  },
}));
const list = {
  querySelectorAll() { return cards; },
  classList: {toggle(name, value) { if (name === "is-selected") selected = value; }},
};
const document = {
  querySelector() { return list; },
  addEventListener(name, callback) { if (name === "keydown") onKeydown = callback; },
};
vm.runInNewContext(readFileSync(new URL("../app/mail_archive_ui/static/profiles.js", import.meta.url), "utf8"), {document});

cards[1].open = true;
cards[1].onToggle();
assert.equal(selected, true);
assert.deepEqual(cards.map(card => card.inert), [true, false, true]);
assert.equal(focused, "password");

onKeydown({key: "Escape"});
cards[1].onToggle();
assert.equal(selected, false);
assert.deepEqual(cards.map(card => card.inert), [false, false, false]);
assert.equal(focused, "summary");
