"use strict";
/* Unit tests for web/static/web/js/ui-state.js (pure functions, no DOM). Run with: node --test tests/test_ui_state.js */

const test = require("node:test");
const assert = require("node:assert");
const path = require("path");

const uiState = require(path.join(__dirname, "..", "web", "static", "web", "js", "ui-state.js"));

test("levelInfo returns correct word, class and icon for each level", () => {
  const cases = [
    [0, "CLEAR", "lvl0", "check"],
    [1, "CAUTION", "lvl1", "exclamation"],
    [2, "WARNING", "lvl2", "triangle"],
    [3, "DANGER", "lvl3", "octagon"]
  ];
  for (const [level, word, cls, icon] of cases) {
    const info = uiState.levelInfo(level);
    assert.strictEqual(info.word, word, `level ${level} word`);
    assert.strictEqual(info.cls, cls, `level ${level} class`);
    assert.strictEqual(info.icon, icon, `level ${level} icon`);
  }
});

test("bannerState returns loading when no data yet", () => {
  const now = Date.now();
  assert.strictEqual(uiState.bannerState({}, now, null), "loading");
});

test("bannerState returns live when data is fresh", () => {
  const now = Date.now();
  const lastOk = now - 1000; // 1 second ago
  assert.strictEqual(uiState.bannerState({ running: true }, now, lastOk), "live");
});

test("bannerState returns stale when no data for 2 seconds", () => {
  const now = Date.now();
  const lastOk = now - 2500; // 2.5 seconds ago
  assert.strictEqual(uiState.bannerState({ running: true }, now, lastOk), "stale");
});

test("bannerState returns offline when connection is lost", () => {
  const now = Date.now();
  const lastOk = now - 1000;
  assert.strictEqual(uiState.bannerState({ connection_lost: true }, now, lastOk), "offline");
});

test("bannerState returns stopped when runtime is not running", () => {
  const now = Date.now();
  const lastOk = now - 500;
  assert.strictEqual(uiState.bannerState({ running: false }, now, lastOk), "stopped");
});

test("linkLabel returns connected for online link", () => {
  assert.strictEqual(uiState.linkLabel({ connected: true, simulated: false }), "connected");
});

test("linkLabel returns connecting for pending link", () => {
  assert.strictEqual(uiState.linkLabel({ connected: false, connecting: true }), "connecting");
});

test("linkLabel returns offline for disconnected link", () => {
  assert.strictEqual(uiState.linkLabel({ connected: false }), "offline");
});

test("linkLabel adds simulated suffix when simulated", () => {
  const label = uiState.linkLabel({ connected: true, simulated: true });
  assert.ok(label.includes("SIMULATED"), "should mention SIMULATED");
});

test("formatAge formats seconds correctly", () => {
  assert.strictEqual(uiState.formatAge(0), "0 s");
  assert.strictEqual(uiState.formatAge(5), "5 s");
  assert.strictEqual(uiState.formatAge(65), "1 min 5 s");
  assert.strictEqual(uiState.formatAge(3661), "1 h 1 min");
});
