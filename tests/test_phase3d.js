const assert = require("node:assert/strict");
const {remoteHazard,resolveState,trialStats}=require("../web/static/web/js/state_priority.js");
const s={running:true,distance_cm:300,level:0,remote_level:3,last_remote_alert:{age_s:1,radio:"mesh",level:3},hold_ms:{mesh:12500}};
assert.equal(resolveState(s),"CLEAR");
assert.equal(remoteHazard(s).word,"DANGER");
s.last_remote_alert.age_s=12.5;
assert.equal(remoteHazard(s).level,0);
assert.equal(remoteHazard({...s,connection_lost:true}).word,"Unavailable");
const rows=[10,40,20,30].flatMap((ms,i)=>[{direction:"TX",provenance:"USB",test_id:i},
 {direction:"RX",outcome:"RF VERIFIED",latency_ms:ms,test_id:i}]);
assert.match(trialStats(rows,"USB"),/100.0% delivered · min \/ median \/ max ms 10 \/ 25.00 \/ 40/);
assert.match(trialStats(rows,"SIMULATED"),/^0 submitted/);

// Exercise the Studio state listener with the same controls across profile changes.
const vm = require("node:vm");
const controls = {};
function control(id) {
  return controls[id] ??= {options:[], add(o){ this.options.push(o); this.value ??= o.value; },
    addEventListener(){}};
}
control("transport").options = [{value:"mesh"}, {value:"zigbee"}];
control("demo-state").textContent = "idle";
const context = vm.createContext({localStorage:{}, clearTimeout,
  Option:class {constructor(label,value){this.value=value;}},
  document:{hidden:true,body:{classList:{toggle(){}}},getElementById:control,
    addEventListener(){},querySelector(){return {};},querySelectorAll(){return [];}},
  resolveState,rangeCm:()=>60});
for(const name of ["app","simulation"]){
  const source = require("node:fs").readFileSync(__dirname+"/../web/static/web/js/"+name+".js","utf8");
  vm.runInContext(source,context);
  context.repeat = ()=>{};
}
const studio = vm.runInContext("stateListeners[0]",context);
const real = {simulated:false,connected:true}, simulated = {simulated:true};
const hybrid = {running:true,output_source:"SIMULATED",simulation:{sensors:true},mesh:real,zigbee:real};
studio(hybrid);
for(const id of ["scenarios","dist-set","vib-set","play","demo-start","restart"])
  assert.equal(control(id).disabled,false,id);
assert.match(control("sources").textContent,/SIMULATED.*REAL/);
assert.equal(context.resetBody().scope,"local");
assert.equal(control("alert-send").disabled,true);
const disabledScene = name => control("scene").options.find(o=>o.value===name).disabled;
assert.equal(disabledScene("Remote hazard"),true);
assert.equal(disabledScene("Radio loss"),false);
studio({...hybrid,zigbee:simulated});
assert.equal(control("transport").value,"zigbee");
assert.equal(control("transport").options[0].disabled,true);
assert.equal(control("alert-send").disabled,false);
studio({...hybrid,mesh:simulated,zigbee:simulated});
assert.equal(disabledScene("Remote hazard"),false);
assert.equal(context.resetBody().scope,undefined);
studio({...hybrid,output_source:"GPIO"});
assert.equal(control("vib-set").disabled,true);
assert.equal(control("play").disabled,true);
studio({connection_lost:true});
assert.equal(control("dist-set").disabled,true);
