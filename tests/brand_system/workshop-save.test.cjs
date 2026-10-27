"use strict";
const test=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const vm=require("node:vm");

// Actual authored controller, with an in-memory DOM, clock and synthetic local API.
// Never reads a workspace/database, environment file, browser profile or provider.
const root=process.env.BRAND_SAVE_SOURCE||path.resolve(__dirname,"../..");
const clone=value=>JSON.parse(JSON.stringify(value));
const section=(id,title)=>({id,title,status:"draft",locked:false,blocks:[],rules:[],tokens:[],examples:[],patterns:[]});
function fixture(){return {revision:1,sections:[section("section.strategy","Strategy"),section("section.voice","Voice")]};}
function deferred(){let resolve;const promise=new Promise(r=>resolve=r);return {promise,resolve};}
async function settle(){for(let i=0;i<12;i++)await Promise.resolve();}
function boot(){
  const html=fs.readFileSync(path.join(root,"src/brand_maker/workshop_web.py"),"utf8");
  const nodes=new Map(),listeners=new Map(),timers=new Map(),requests=[];
  let nextTimer=1;
  function node(tag="div"){
    let id="";const events=new Map(),attrs={};
    const n={tagName:tag.toUpperCase(),textContent:"",value:"",hidden:false,disabled:false,dataset:{},style:{},children:[],
      set id(value){id=value;nodes.set(value,n);},get id(){return id;},
      setAttribute(k,v){attrs[k]=String(v);},getAttribute(k){return attrs[k]??null;},
      addEventListener(k,fn){events.set(k,fn);},dispatch(k,event={}){return events.get(k)?.(event);},
      append(...children){this.children.push(...children);},replaceChildren(...children){this.children=children;},
      after(){},remove(){if(id)nodes.delete(id);},querySelector(){return null;},querySelectorAll(){return [];},
      click(){if(this.disabled)return;return this.onclick?this.onclick():events.get("click")?.({preventDefault(){}});},
      classList:{toggle(){},add(){},remove(){}},focus(){}};
    return n;
  }
  for(const id of ["editor-status","revision-label","section-title","section-status","section-form","save-section","retry-save"]){
    if(html.includes(`id="${id}"`)){const n=node();n.id=id;if(id==="retry-save")n.hidden=true;}
  }
  const server=fixture(),control={nextStatus:null,gate:null,throwNext:false};
  const context={console,JSON,Map,Set,URLSearchParams,structuredClone:clone,location:{search:"",hash:""},
    document:{body:{dataset:{page:"fixture",brandId:"synthetic"}},getElementById:id=>nodes.get(id)||null,createElement:node,querySelectorAll:()=>[],querySelector:()=>null,addEventListener:(name,fn)=>listeners.set(name,fn)},
    setTimeout(fn){const id=nextTimer++;timers.set(id,fn);return id;},clearTimeout(id){timers.delete(id);},
    addEventListener:(name,fn)=>listeners.set(name,fn),
    fetch:async(url,options)=>{
      assert.match(url,/^\/api\/brand-systems\/synthetic\/sections\/section\./);
      assert.equal(options.method,"PATCH");
      const body=JSON.parse(options.body);requests.push(clone(body));
      if(control.gate){const gate=control.gate;control.gate=null;await gate.promise;}
      if(control.throwNext){control.throwNext=false;throw Error("synthetic offline");}
      const status=control.nextStatus||200;control.nextStatus=null;
      if(status!==200)return {ok:false,status,json:async()=>({})};
      assert.equal(body.expected_revision,server.revision);
      server.revision++;
      server.sections=server.sections.map(item=>item.id===body.section.id?clone(body.section):item);
      const response=clone(server);
      return {ok:true,status:200,json:async()=>response};
    }};
  context.window=context;vm.createContext(context);
  vm.runInContext(fs.readFileSync(path.join(root,"src/brand_maker/static/workshop.js"),"utf8"),context);
  context.fixture=clone(server);
  vm.runInContext(`
    draft=fixture;
    renderNav=()=>{};renderBlocks=()=>{};renderRules=()=>{};renderTokens=()=>{};renderExamples=()=>{};renderPatterns=()=>{};
    globalThis.saveTest={choose,markDirty,performAutosave,pendingSectionSaves,failedSectionSaves,
      get selected(){return selected},get draft(){return draft},get dirty(){return dirty}};
    choose(draft.sections[0]);
  `,context);
  return {nodes,listeners,timers,requests,server,control,api:context.saveTest,
    status:()=>nodes.get("editor-status"),retry:()=>nodes.get("retry-save"),
    edit(text){const current=context.saveTest.selected;current.blocks=[{id:`block.${current.id}.one`,type:"paragraph",text,references:[]}];context.saveTest.markDirty();},
    submit(){return nodes.get("section-form").dispatch("submit",{preventDefault(){}});},
    async timer(){const entry=timers.entries().next().value;assert.ok(entry,"a retry/autosave timer is expected");timers.delete(entry[0]);await entry[1]();},
    choose(id){context.saveTest.choose(context.saveTest.draft.sections.find(s=>s.id===id));},
    leaving(){const event={prevented:false,preventDefault(){this.prevented=true;}};listeners.get("beforeunload")(event);return event.prevented;}};
}

test("loaded section has persistent confirmed-save feedback and no retry",()=>{
  const app=boot();assert.equal(app.status().dataset.saveState,"saved");
  assert.match(app.status().textContent,/Saved locally.*revision 1/);
  assert.equal(app.nodes.get("save-section").disabled,true);assert.equal(app.retry().hidden,true);
});
test("new edits visibly become unsaved, with one debounced save",()=>{
  const app=boot();app.edit("Synthetic one");app.edit("Synthetic final");
  assert.equal(app.status().dataset.saveState,"pending");assert.match(app.status().textContent,/Unsaved/);
  assert.equal(app.timers.size,1);assert.equal(app.retry().hidden,true);assert.equal(app.leaving(),true);
});
test("successful save confirms the returned revision and clears pending state",async()=>{
  const app=boot();app.edit("Synthetic paragraph");await app.api.performAutosave();
  assert.equal(app.requests.length,1);assert.equal(app.server.revision,2);
  assert.equal(app.status().dataset.saveState,"saved");assert.match(app.status().textContent,/Saved locally.*revision 2/);
  assert.equal(app.api.pendingSectionSaves.size,0);assert.equal(app.api.failedSectionSaves.size,0);assert.equal(app.timers.size,0);
});
test("permanent failure retains a visible retry, draft and leave protection",async()=>{
  const app=boot();app.edit("Synthetic draft");app.control.nextStatus=422;await app.api.performAutosave();
  assert.equal(app.api.failedSectionSaves.get("section.strategy").blocks[0].text,"Synthetic draft");
  assert.equal(app.retry().hidden,false);assert.equal(app.status().dataset.saveState,"error");
  assert.match(app.status().textContent,/Not saved/);assert.equal(app.timers.size,0);assert.equal(app.leaving(),true);
});
test("correction after a failed save removes stale retry and failed snapshot",async()=>{
  const app=boot();app.edit("");app.control.nextStatus=422;await app.api.performAutosave();
  assert.equal(app.retry().hidden,false);
  app.edit("Synthetic corrected paragraph");await app.api.performAutosave();
  assert.equal(app.api.failedSectionSaves.size,0);assert.equal(app.retry().hidden,true);
  assert.equal(app.status().dataset.saveState,"saved");assert.equal(app.leaving(),false);
  assert.equal(app.server.sections[0].blocks.length,1);
});
test("explicit retry resends the held draft once and disappears after success",async()=>{
  const app=boot();app.edit("Synthetic held draft");app.control.nextStatus=422;await app.api.performAutosave();
  app.retry().click();await settle();
  assert.equal(app.requests.length,2);assert.deepEqual(app.requests[1].section,app.requests[0].section);
  assert.equal(app.api.failedSectionSaves.size,0);assert.equal(app.retry().hidden,true);assert.equal(app.status().dataset.saveState,"saved");
});
test("repeated manual save clicks without new edits do not create a second revision",async()=>{
  const app=boot();app.edit("Synthetic one paragraph");app.submit();app.submit();await settle();app.submit();await settle();
  assert.equal(app.requests.length,1);assert.equal(app.server.revision,2);assert.equal(app.server.sections[0].blocks.length,1);
});
test("saving is visible while in flight and newer edits remain queued",async()=>{
  const app=boot();app.edit("Synthetic first");const gate=deferred();app.control.gate=gate;
  const first=app.api.performAutosave();assert.equal(app.status().dataset.saveState,"saving");
  app.edit("Synthetic newer");gate.resolve();await first;
  assert.equal(app.api.pendingSectionSaves.get("section.strategy").blocks[0].text,"Synthetic newer");
  assert.equal(app.status().dataset.saveState,"pending");await app.timer();
  assert.equal(app.requests.length,2);assert.equal(app.server.sections[0].blocks[0].text,"Synthetic newer");assert.equal(app.server.revision,3);
});
test("navigation while a save is in flight does not requeue the same snapshot",async()=>{
  const app=boot();app.edit("Synthetic one");const gate=deferred();app.control.gate=gate;
  const first=app.api.performAutosave();app.choose("section.voice");gate.resolve();await first;
  assert.equal(app.api.pendingSectionSaves.size,0);assert.equal(app.timers.size,0);
  await app.api.performAutosave();assert.equal(app.requests.length,1);assert.equal(app.server.revision,2);
});
test("permanent in-flight failure retains newer edits without automatic retry",async()=>{
  const app=boot();app.edit("Synthetic first");const gate=deferred();app.control.gate=gate;app.control.nextStatus=409;
  const first=app.api.performAutosave();app.edit("Synthetic newest retained");gate.resolve();await first;
  assert.equal(app.api.pendingSectionSaves.size,0);
  assert.equal(app.api.failedSectionSaves.get("section.strategy").blocks[0].text,"Synthetic newest retained");
  assert.equal(app.timers.size,0);assert.equal(app.leaving(),true);assert.match(app.status().textContent,/changed elsewhere/);
});
test("a different section's success cannot hide an unresolved failed save",async()=>{
  const app=boot();app.edit("Synthetic failed strategy");app.control.nextStatus=422;await app.api.performAutosave();
  app.choose("section.voice");app.edit("Synthetic saved voice");await app.api.performAutosave();
  assert.equal(app.api.failedSectionSaves.size,1);assert.equal(app.status().dataset.saveState,"error");
  assert.match(app.status().textContent,/Not saved: Strategy/);assert.match(app.retry().textContent,/Strategy/);
  assert.equal(app.leaving(),true);app.choose("section.strategy");
  assert.equal(app.api.selected.blocks[0].text,"Synthetic failed strategy");
});
test("transient failure keeps edits queued and retries without a permanent-retry button",async()=>{
  const app=boot();app.edit("Synthetic transient");app.control.throwNext=true;await app.api.performAutosave();
  assert.equal(app.api.pendingSectionSaves.size,1);assert.equal(app.retry().hidden,true);assert.equal(app.leaving(),true);
  assert.match(app.status().textContent,/Not saved yet.*network error/);await app.timer();
  assert.equal(app.status().dataset.saveState,"saved");assert.equal(app.requests.length,2);
});
test("an input event with unchanged saved content makes no redundant request",async()=>{
  const app=boot();app.api.markDirty();await app.api.performAutosave();
  assert.equal(app.requests.length,0);assert.equal(app.server.revision,1);assert.equal(app.api.dirty,false);
});
test("reverting newer edits to an active snapshot avoids replay after success",async()=>{
  const app=boot();app.edit("Synthetic original");const gate=deferred();app.control.gate=gate;
  const first=app.api.performAutosave();app.edit("Synthetic temporary");app.edit("Synthetic original");gate.resolve();await first;
  assert.equal(app.api.pendingSectionSaves.size,0);assert.equal(app.timers.size,0);assert.equal(app.requests.length,1);
});
