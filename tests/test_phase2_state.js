"use strict";
const assert = require("node:assert/strict");
const {resolveState, rangeCm} = require("../web/static/web/js/state_priority.js");
const valid = {running:true, distance_cm:300, sensor_status:"VALID", sample_age_ms:20};
for (const invalid of [{distance_cm:65535},{distance_cm:1},{distance_cm:"300"},{sample_age_ms:500},
                       {sensor_status:"DISABLED"},{sensor_status:"STALE"},{distance_cm:null}]) {
  const state = {...valid,...invalid};
  assert.equal(resolveState(state), "NO DATA");
  assert.equal(rangeCm(state), null);
  assert.equal(resolveState({...state,level:2}), "WARNING");
}
for (const flag of ["connection_lost","sensor_fault","no_target"]) {
  assert.equal(rangeCm({...valid,[flag]:true}), null);
}
assert.equal(rangeCm({...valid,running:false}), null);
assert.equal(rangeCm(valid), 300);
const remote = {...valid, remote_level:3};
assert.equal(resolveState(remote), "CLEAR");
assert.equal(resolveState({...remote, distance_cm:null}), "NO DATA");
assert.equal(resolveState({...remote, output_source:"DISABLED"}), "NO DATA");
assert.equal(rangeCm({...remote, output_source:"DISABLED"}), null);
