"use strict";
/* Pure UI state helpers: no DOM access, testable with node --test. */

/**
 * Return the word, CSS class and icon name for an alert level (0-3).
 * @param {number} level - Alert level 0 (clear) to 3 (danger)
 * @returns {{word: string, cls: string, icon: string}}
 */
function levelInfo(level) {
  const map = {
    0: { word: "CLEAR", cls: "lvl0", icon: "check" },
    1: { word: "CAUTION", cls: "lvl1", icon: "exclamation" },
    2: { word: "WARNING", cls: "lvl2", icon: "triangle" },
    3: { word: "DANGER", cls: "lvl3", icon: "octagon" }
  };
  return map[level] || map[0];
}

/**
 * Determine the banner state from the current state and timing.
 * @param {Object} state - The state object from /api/state/
 * @param {number} nowMs - Current time in milliseconds (Date.now())
 * @param {number|null} lastOkMs - Timestamp of last successful poll, or null if never
 * @returns {"loading"|"live"|"stale"|"offline"|"stopped"}
 */
function bannerState(state, nowMs, lastOkMs) {
  if (state.connection_lost) return "offline";
  if (lastOkMs === null) return "loading";
  if (!state.running) return "stopped";
  const age = nowMs - lastOkMs;
  if (age > 2000) return "stale";
  return "live";
}

/**
 * Return a short label for a link (mesh or zigbee).
 * @param {Object} link - The link object with connected, connecting, simulated fields
 * @returns {string} "connected", "connecting", "offline", possibly with " (SIMULATED)"
 */
function linkLabel(link) {
  let label;
  if (link.connected) {
    label = "connected";
  } else if (link.connecting) {
    label = "connecting";
  } else {
    label = "offline";
  }
  if (link.simulated) {
    label += " (SIMULATED)";
  }
  return label;
}

/**
 * Format an age in seconds as a human-readable string.
 * @param {number} s - Age in seconds
 * @returns {string} e.g. "5 s", "1 min 5 s", "1 h 1 min"
 */
function formatAge(s) {
  if (s < 60) return s + " s";
  if (s < 3600) {
    const min = Math.floor(s / 60);
    const sec = s % 60;
    return sec > 0 ? `${min} min ${sec} s` : `${min} min`;
  }
  const h = Math.floor(s / 3600);
  const min = Math.floor((s % 3600) / 60);
  return min > 0 ? `${h} h ${min} min` : `${h} h`;
}

/* Export for Node.js tests; in the browser these are global. */
if (typeof module !== "undefined" && module.exports) {
  module.exports = { levelInfo, bannerState, linkLabel, formatAge };
}
