"use strict";
const test=require("node:test"),assert=require("node:assert/strict");
const fs=require("node:fs"),path=require("node:path"),vm=require("node:vm");

// Run the actual controller against synthetic DOM/API only. No workspace,
// browser storage, environment file, credentials or provider is accessed.
const root=process.env.BRAND_GOVERNANCE_SOURCE||path.resolve(__dirname,"../..");
const clone=value=>JSON.parse(JSON.stringify(value));
const deferred=()=>{let resolve;const promise=new Promise(r=>resolve=r);return {promise,resolve};};
function boot(){
  const html=fs.readFileSync(path.join(root,"src/brand_maker/workshop_web.py"),"utf8");
  const nodes=new Map(),listeners=new Map(),requests=[],timers=new Map();let focused=null;
  function node(tag="div"){
    const events=new Map(),attrs={};let id="";
    const n={tagName:tag.toUpperCase(),value:"",textContent:"",checked:false,disabled:false,
      open:true,hidden:false,dataset:{},style:{},children:[],
      get id(){return id;},set id(v){id=v;nodes.set(v,n);},
      setAttribute(k,v){attrs[k]=String(v);},getAttribute(k){return attrs[k]??null;},removeAttribute(k){delete attrs[k];},
      addEventListener(k,fn){events.set(k,fn);},dispatch(k,extra={}){return events.get(k)?.({target:n,preventDefault(){},...extra});},
      click(){if(!n.disabled)return n.dispatch("click");},
      append(...items){n.children.push(...items);},replaceChildren(...items){n.children=items;},
      querySelectorAll(){return [];},querySelector(){return null;},after(){},remove(){},
      classList:{add(){},remove(){},toggle(){}},focus(){focused=n;}};
    return n;
  }
  const ids=["review-panel","confirm-approval","confirm-publication","approval-rationale",
    "publication-version","publication-summary","workspace-approve","workspace-publish",
    "approval-status","version-status","publication-downloads","cancel-review",
    "approval-revision","publication-revision","governance-status",
    "editor-status","save-section","retry-save","section-status"];
  for(const id of ids){assert.ok(html.includes(`id="${id}"`),`actual markup needs ${id}`);const n=node();n.id=id;}
  const controls=ids.filter(id=>/^(confirm-|approval-rationale|publication-(version|summary)|workspace-(approve|publish)|cancel-review)/.test(id)).map(id=>nodes.get(id));
  const control={gate:null,status:201,detail:"Synthetic refusal",throwNext:false,malformed:false};
  const context={JSON,Map,Set,URLSearchParams,console,location:{search:"",hash:""},
    document:{body:{dataset:{page:"fixture",brandId:"synthetic"}},getElementById:id=>nodes.get(id)||null,
      createElement:node,querySelectorAll:selector=>selector==="#review-controls input,#review-controls button"?controls:[],
      querySelector:()=>null,addEventListener:(k,fn)=>listeners.set(k,fn)},
    addEventListener:(k,fn)=>listeners.set(k,fn),setTimeout(fn){const id=timers.size+1;timers.set(id,fn);return id;},clearTimeout:id=>timers.delete(id),
    fetch:async(url,options)=>{
      assert.match(url,/^\/api\/brand-systems\/synthetic\/(approvals|versions)$/);
      const body=JSON.parse(options.body);requests.push({url,body});
      if(control.gate)await control.gate.promise;
      if(control.throwNext)throw Object.assign(Error("synthetic connection interrupted"),{name:"AbortError"});
      return {ok:control.status<400,status:control.status,json:async()=>control.malformed?{}:control.status>=400?{detail:control.detail}:{draft_revision:body.expected_revision,version:body.version}};
    }};
  context.window=context;vm.createContext(context);
  vm.runInContext(fs.readFileSync(path.join(root,"src/brand_maker/static/workshop.js"),"utf8"),context);
  vm.runInContext(`
    draft={revision:7,sections:[{id:"section.strategy",title:"Strategy",status:"reviewed",blocks:[]}]};
    selected=draft.sections[0];syncReviewState();
    globalThis.qa={get draft(){return draft},get busy(){return governanceBusy},
      pendingSectionSaves,failedSectionSaves,syncReviewState,updateSaveFeedback,
      pendingBrief(){briefDirty=true;syncReviewState()},savingBrief(){briefSaving=true;syncReviewState()},
      generating(){currentRun={status:"running"}},
      advance(){draft.revision++;syncReviewState()}};
  `,context);
  nodes.get("approval-rationale").value="Synthetic owner review";
  nodes.get("publication-version").value="1.0.0";
  nodes.get("publication-summary").value="Synthetic local snapshot";
  return {nodes,requests,control,api:context.qa,controls,timers,
    get focused(){return focused;},
    confirm(kind){const n=nodes.get(kind==="approval"?"confirm-approval":"confirm-publication");n.checked=true;n.dispatch("change");},
    click:kind=>nodes.get(kind==="approval"?"workspace-approve":"workspace-publish").click(),
    status:kind=>nodes.get(kind==="approval"?"approval-status":"version-status"),
    close(){nodes.get("review-panel").open=false;nodes.get("review-panel").dispatch("toggle");},
    open(){nodes.get("review-panel").open=true;nodes.get("review-panel").dispatch("toggle");},
    leaving(){const e={prevented:false,preventDefault(){this.prevented=true;}};listeners.get("beforeunload")(e);return e.prevented;}};
}

test("approval is exact-revision, consumed and reports confirmed result beside its control",async()=>{
  const app=boot();app.confirm("approval");await app.click("approval");
  assert.equal(app.requests.length,1);assert.deepEqual(app.requests[0].body,{rationale:"Synthetic owner review",expected_revision:7});
  assert.equal(app.status("approval").dataset.state,"success");assert.match(app.status("approval").textContent,/recorded for saved revision 7/);
  assert.equal(app.nodes.get("confirm-approval").checked,false);await app.click("approval");assert.equal(app.requests.length,1);
});
test("valid local version shows exact revision and downloads without claiming external publication",async()=>{
  const app=boot();app.confirm("version");await app.click("version");
  assert.equal(app.requests.length,1);assert.equal(app.requests[0].body.version,"1.0.0");
  assert.equal(app.status("version").dataset.state,"success");assert.match(app.status("version").textContent,/1.0.0.*revision 7.*Nothing was externally published/);
  assert.deepEqual(app.nodes.get("publication-downloads").children.map(n=>n.href),[
    "/api/brand-systems/synthetic/versions/1.0.0/exports/markdown","/api/brand-systems/synthetic/versions/1.0.0/exports/archive"]);
  assert.equal(app.nodes.get("confirm-publication").checked,false);
});
test("missing confirmations or required review note never submit",async()=>{
  const app=boot();await app.click("approval");await app.click("version");assert.equal(app.requests.length,0);
  app.confirm("approval");app.nodes.get("approval-rationale").value=" ";await app.click("approval");
  assert.equal(app.requests.length,0);assert.equal(app.focused.id,"approval-rationale");assert.equal(app.focused.getAttribute("aria-invalid"),"true");
});
test("invalid versions and empty summaries focus the relevant field without submitting",async()=>{
  for(const version of ["1","1.0","01.0.0","1.0.0-beta","1.0.0.0"]){
    const app=boot();app.confirm("version");app.nodes.get("publication-version").value=version;await app.click("version");
    assert.equal(app.requests.length,0);assert.equal(app.focused.id,"publication-version");
  }
  const app=boot();app.confirm("version");app.nodes.get("publication-summary").value="";await app.click("version");
  assert.equal(app.requests.length,0);assert.equal(app.focused.id,"publication-summary");
});
for(const kind of ["approval","version"]){
  test(`${kind}: repeated clicks while pending submit once and protect dismissal`,async()=>{
    const app=boot(),gate=deferred();app.control.gate=gate;app.confirm(kind);
    const first=app.click(kind);await app.click(kind);
    assert.equal(app.requests.length,1);assert.equal(app.api.busy,true);assert.ok(app.controls.every(n=>n.disabled));
    assert.equal(app.status(kind).dataset.state,"pending");assert.equal(app.leaving(),true);
    app.nodes.get("cancel-review").click();app.close();assert.match(app.nodes.get("governance-status").textContent,/does not cancel/);
    gate.resolve();await first;
    assert.equal(app.api.busy,false);assert.ok(app.controls.every(n=>!n.disabled));assert.equal(app.leaving(),false);
    assert.match(app.nodes.get("governance-status").textContent,/finished.*check its result/);
  });
  test(`${kind}: revision and unsaved edits invalidate confirmation`,async()=>{
    for(const change of [app=>app.api.advance(),app=>{app.api.pendingSectionSaves.set("section.strategy",{title:"Strategy"});app.api.updateSaveFeedback()},app=>app.api.pendingBrief()]){
      const app=boot();app.confirm(kind);change(app);await app.click(kind);
      assert.equal(app.requests.length,0);assert.equal(app.nodes.get(kind==="approval"?"confirm-approval":"confirm-publication").checked,false);
      assert.equal(app.nodes.get("approval-rationale").value,"Synthetic owner review");
    }
  });
  test(`${kind}: failed saves and active generation cannot authorize history changes`,async()=>{
    for(const block of [app=>app.api.failedSectionSaves.set("section.strategy",{title:"Strategy"}),app=>app.api.savingBrief(),app=>app.api.generating()]){
      const app=boot();block(app);app.confirm(kind);assert.match(app.status(kind).textContent,/Save or recover|Pause generation/);await app.click(kind);assert.equal(app.requests.length,0);
      assert.match(app.status(kind).textContent,/Save or recover|Pause generation/);
    }
  });
  test(`${kind}: refusal preserves notes and does not retry or offer downloads`,async()=>{
    const app=boot();app.control.status=409;app.control.detail="Draft revision conflict.";app.confirm(kind);await app.click(kind);
    assert.equal(app.requests.length,1);assert.equal(app.status(kind).dataset.state,"error");assert.match(app.status(kind).textContent,/revision conflict/);
    assert.equal(app.nodes.get("approval-rationale").value,"Synthetic owner review");assert.equal(app.nodes.get("publication-summary").value,"Synthetic local snapshot");
    assert.equal(app.nodes.get("publication-downloads").children.length,0);assert.equal(app.timers.size,0);
  });
  test(`${kind}: interrupted or malformed success is never presented as confirmed`,async()=>{
    for(const mode of ["throwNext","malformed"]){
      const app=boot();app.control[mode]=true;app.confirm(kind);await app.click(kind);
      assert.equal(app.requests.length,1);assert.equal(app.status(kind).dataset.state,"error");
      assert.match(app.status(kind).textContent,/Could not (confirm|verify)/);assert.equal(app.nodes.get("publication-downloads").children.length,0);
      assert.equal(app.timers.size,0);await app.click(kind);assert.equal(app.requests.length,1);
    }
  });
}
test("clear and close/reopen cancel only unsent confirmations while retaining notes",async()=>{
  const app=boot();app.confirm("approval");app.confirm("version");app.nodes.get("cancel-review").click();
  assert.equal(app.requests.length,0);assert.equal(app.nodes.get("confirm-approval").checked,false);assert.equal(app.nodes.get("confirm-publication").checked,false);
  assert.match(app.status("approval").textContent,/no action was submitted/);
  app.confirm("approval");app.close();app.open();await app.click("approval");
  assert.equal(app.requests.length,0);assert.equal(app.nodes.get("approval-rationale").value,"Synthetic owner review");
});
test("approval feedback uses the submitted revision if newer edits arrive in flight",async()=>{
  const app=boot(),gate=deferred();app.control.gate=gate;app.confirm("approval");const pending=app.click("approval");
  app.api.advance();gate.resolve();await pending;
  assert.equal(app.requests[0].body.expected_revision,7);assert.match(app.status("approval").textContent,/revision 7.*Newer edits need their own review/);
  assert.equal(app.nodes.get("approval-revision").textContent,"8");
});
