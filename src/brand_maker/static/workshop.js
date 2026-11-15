"use strict";
const page=document.body.dataset.page,brandId=document.body.dataset.brandId,sourceBrandId=new URLSearchParams(location.search).get("sourceBrandId");let draft=null,selected=null,currentRun=null,generationStream=null,generationPollTimer=null,saveTimer=null,briefSaveTimer=null,dirty=false,briefDirty=false,saving=false,briefSaving=false;const pendingSectionSaves=new Map(),failedSectionSaves=new Map(),savedSectionSignatures=new Map(),sectionSaveErrors=new Map();let activeSectionSave=null;let governanceBusy=false,reviewRevision=null;const reviewConsent={approval:null,version:null};
const el=(tag,text)=>{const node=document.createElement(tag);if(text!==undefined)node.textContent=text;return node};
function message(id,text){document.getElementById(id).textContent=text}
const BRIEF_SCALARS={"brief-objective":"objective","brief-audience":"audience","brief-category":"category","brief-existing-equity":"existing_equity"},BRIEF_LISTS={"brief-competitors":"competitors","brief-differentiators":"differentiators","brief-constraints":"constraints","brief-stakeholders":"stakeholders","brief-locales":"locales","brief-success-measures":"success_measures","brief-unresolved":"unresolved_questions"};
const briefLines=value=>value.split("\n").map(item=>item.trim()).filter(Boolean);
function renderBrief(){if(!document.getElementById("brief-form")||!draft)return;message("brief-entry-path",`${draft.brief.entry_path.replaceAll("_"," ")} · ${draft.maturity} stage`);for(const[id,key]of Object.entries(BRIEF_SCALARS))document.getElementById(id).value=draft.brief[key]||"";for(const[id,key]of Object.entries(BRIEF_LISTS))document.getElementById(id).value=draft.brief[key].join("\n");document.getElementById("brief-assistance").value=draft.brief.assistance_mode;document.getElementById("brief-research").value=draft.brief.research_mode}
function scheduleBriefSave(){if(briefSaveTimer)clearTimeout(briefSaveTimer);briefDirty=true;syncReviewState();message("brief-status","Unsaved brief changes…");briefSaveTimer=setTimeout(saveBrief,800)}
async function saveBrief(){if(!draft||briefSaving)return;if(saving||pendingSectionSaves.size){briefSaveTimer=setTimeout(saveBrief,1000);return}briefSaving=true;briefSaveTimer=null;const brief={...draft.brief,assistance_mode:document.getElementById("brief-assistance").value,research_mode:document.getElementById("brief-research").value};for(const[id,key]of Object.entries(BRIEF_SCALARS)){const value=document.getElementById(id).value.trim();brief[key]=value||null}for(const[id,key]of Object.entries(BRIEF_LISTS))brief[key]=briefLines(document.getElementById(id).value);message("brief-status","Saving brief…");try{const response=await fetch(`/api/brand-systems/${encodeURIComponent(brandId)}/brief`,{method:"PATCH",headers:{"Content-Type":"application/json"},body:JSON.stringify({expected_revision:draft.revision,brief})});if(response.ok){draft=await response.json();if(selected)selected=draft.sections.find(item=>item.id===selected.id);briefDirty=false;document.getElementById("revision-label").textContent=`Draft revision ${draft.revision}`;message("brief-status",`Brief saved in revision ${draft.revision}. Use “Generate or refresh complete draft” to rebuild unlocked sections from it.`)}else message("brief-status",response.status===409?"This draft changed. Reload before saving the brief.":"Could not save the brief — check the field limits.")}catch{message("brief-status","Network error saving the brief.")}finally{briefSaving=false;syncReviewState()}}
function renderEvidence(){const list=document.getElementById("evidence-list");if(!list||!draft)return;list.replaceChildren();if(!draft.evidence.length)list.append(el("li","No evidence added yet."));for(const source of draft.evidence)list.append(el("li",`${source.title} — ${source.kind.replaceAll("-"," ")} · ${source.privacy_state.replaceAll("-"," ")}`))}
// Save feedback describes confirmed server state, never just a click or a queued edit.
function showSaveRecovery(targetId){
  const retry=document.getElementById("retry-save");
  if(!retry)return;
  const failedId=failedSectionSaves.has(targetId)?targetId:failedSectionSaves.keys().next().value;
  retry.hidden=!failedId;
  retry.disabled=saving;
  if(!failedId){retry.onclick=null;return}
  const held=failedSectionSaves.get(failedId);
  retry.textContent=failedId===selected?.id?"Retry save":`Retry ${held.title} save`;
  retry.onclick=()=>{
    // A newer queued snapshot always takes priority over an older failed request.
    if(!pendingSectionSaves.has(failedId))pendingSectionSaves.set(failedId,held);
    failedSectionSaves.delete(failedId);sectionSaveErrors.delete(failedId);
    updateSaveFeedback();performAutosave();
  };
}
function updateSaveFeedback(){
  const status=document.getElementById("editor-status");
  if(!status||!draft||!selected)return;
  dirty=pendingSectionSaves.size>0||failedSectionSaves.size>0;
  const button=document.getElementById("save-section");
  if(button){button.disabled=saving||pendingSectionSaves.size===0;button.textContent=saving?"Saving…":"Save section"}
  showSaveRecovery(selected.id);
  let state,text;
  if(failedSectionSaves.size){
    const failedId=failedSectionSaves.has(selected.id)?selected.id:failedSectionSaves.keys().next().value;
    const failed=failedSectionSaves.get(failedId);
    state="error";text=`Not saved: ${failed.title}. ${sectionSaveErrors.get(failedId)||"Your edits are kept in this tab. Use Retry save."}`;
  }else if(saving){
    state="saving";text=`Saving ${activeSectionSave?.section.title||"section edits"}…${pendingSectionSaves.size?" Newer edits are waiting to save.":""}`;
  }else if(pendingSectionSaves.size){
    state="pending";text=sectionSaveErrors.get(pendingSectionSaves.keys().next().value)||"Unsaved changes — saving shortly. Save section saves them now.";
  }else{
    state="saved";text=`Saved locally — revision ${draft.revision}. No unsaved section changes.`;
  }
  status.dataset.saveState=state;
  status.setAttribute("aria-busy",state==="saving"?"true":"false");
  status.textContent=text;
  syncReviewState();
}
function scheduleSectionSave(delay){
  if(saveTimer)clearTimeout(saveTimer);
  saveTimer=pendingSectionSaves.size?setTimeout(performAutosave,delay):null;
}
function markDirty(){
  if(!selected)return;
  selected.status=document.getElementById("section-status").value;
  const snapshot=JSON.parse(JSON.stringify(selected)),signature=JSON.stringify(snapshot);
  const matchesActive=activeSectionSave?.id===selected.id&&activeSectionSave.signature===signature;
  const matchesSaved=activeSectionSave?.id!==selected.id&&savedSectionSignatures.get(selected.id)===signature;
  if(matchesActive||matchesSaved)pendingSectionSaves.delete(selected.id);
  else pendingSectionSaves.set(selected.id,snapshot);
  failedSectionSaves.delete(selected.id);sectionSaveErrors.delete(selected.id);
  updateSaveFeedback();scheduleSectionSave(800);
}
async function performAutosave(){
  if(pendingSectionSaves.size===0){updateSaveFeedback();return}
  if(saving||briefSaving){scheduleSectionSave(1000);updateSaveFeedback();return}
  if(saveTimer){clearTimeout(saveTimer);saveTimer=null}
  const[targetId,sectionToSave]=pendingSectionSaves.entries().next().value;
  pendingSectionSaves.delete(targetId);
  activeSectionSave={id:targetId,section:sectionToSave,signature:JSON.stringify(sectionToSave)};
  saving=true;updateSaveFeedback();
  try{
    const response=await fetch(`/api/brand-systems/${encodeURIComponent(brandId)}/sections/${encodeURIComponent(targetId)}`,{method:"PATCH",headers:{"Content-Type":"application/json"},body:JSON.stringify({expected_revision:draft.revision,section:sectionToSave})});
    if(response.ok){
      draft=await response.json();renderNav();
      document.getElementById("revision-label").textContent=`Draft revision ${draft.revision}`;
      savedSectionSignatures.set(targetId,activeSectionSave.signature);
      failedSectionSaves.delete(targetId);sectionSaveErrors.delete(targetId);
      if(JSON.stringify(pendingSectionSaves.get(targetId))===activeSectionSave.signature)pendingSectionSaves.delete(targetId);
    }else if(response.status===409||response.status===422){
      failedSectionSaves.set(targetId,pendingSectionSaves.get(targetId)||sectionToSave);
      pendingSectionSaves.delete(targetId);
      sectionSaveErrors.set(targetId,response.status===409
        ?"This draft changed elsewhere. Your edits are kept here — copy anything you need, then reload. Automatic saving stopped for this section."
        :"Your edits are kept here. Check the fields, then edit them or use Retry save. Automatic saving stopped for this section.");
    }else{
      if(!pendingSectionSaves.has(targetId))pendingSectionSaves.set(targetId,sectionToSave);
      sectionSaveErrors.set(targetId,"Not saved yet — the local server could not save this section. Retrying shortly.");
    }
  }catch{
    if(!pendingSectionSaves.has(targetId))pendingSectionSaves.set(targetId,sectionToSave);
    sectionSaveErrors.set(targetId,"Not saved yet — network error. Your edits are kept here; retrying shortly.");
  }finally{
    saving=false;activeSectionSave=null;updateSaveFeedback();scheduleSectionSave(1000);
  }
}
window.addEventListener("beforeunload",event=>{if(dirty||briefDirty||saving||briefSaving||briefSaveTimer||pendingSectionSaves.size>0||governanceBusy){event.preventDefault();event.returnValue=""}});
async function index(){const root=document.getElementById("workspace-list");try{const data=await(await fetch("/api/brand-systems?page=1&pageSize=100")).json();root.replaceChildren();const grid=el("div");grid.className="workspace-grid";for(const item of data.items){const card=el("article");card.className="workspace-card";const link=el("a",item.brand_name);link.href=`/brand-systems/${encodeURIComponent(item.brand_id)}`;const bible=el("a","Brand bible →");bible.className="card-bible";bible.href=`/brand-systems/${encodeURIComponent(item.brand_id)}/bible`;card.append(link,el("p",`${item.complete_section_count} of ${item.section_count} sections reviewed`),bible);grid.append(card)}root.append(grid);root.setAttribute("aria-busy","false")}catch{root.replaceChildren(el("p","Could not load workspaces."))}}
async function prepareSourceWorkspace(){if(!sourceBrandId)return;const input=document.getElementById("workspace-name"),label=document.querySelector('label[for="workspace-name"]');input.required=false;input.disabled=true;label.textContent="Source brand kit";input.value="Loading saved kit…";try{const response=await fetch(`/api/brands/${encodeURIComponent(sourceBrandId)}`);if(!response.ok)throw new Error();const saved=await response.json();input.value=saved.kit.brand_name;message("workspace-status","This workspace will preserve the saved kit as its source.")}catch{input.value="Saved kit unavailable";message("workspace-status","Could not load the source brand kit.")}}
document.getElementById("workspace-form")?.addEventListener("submit",async event=>{event.preventDefault();message("workspace-status","Creating…");const context=document.getElementById("brand-context").value.trim(),entryPath=document.querySelector('input[name="entry-path"]:checked').value,assistanceMode=document.querySelector('input[name="assistance-mode"]:checked').value,researchMode=document.querySelector('input[name="research-mode"]:checked').value;const response=await fetch("/api/brand-systems",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({brand_name:sourceBrandId?null:document.getElementById("workspace-name").value,brand_context:context||null,owner_name:document.getElementById("owner-name").value,source_brand_id:sourceBrandId||null,entry_path:sourceBrandId?"quick_start":entryPath,assistance_mode:assistanceMode,research_mode:researchMode})});if(response.ok){const data=await response.json();location.href=`/brand-systems/${encodeURIComponent(data.brand_id)}`}else message("workspace-status","Could not create workspace.")});
const PATTERN_KINDS=["positioning_framework","audience_profile","message_hierarchy","content_template","say_never_say","voice_scale","logo_lockup","logo_clear_space","color_application","type_scale","layout_template","image_art_direction","icon_system","motion_behavior","sound_direction","web_component","interaction_pattern","channel_playbook","accessibility_checklist","governance_workflow"];
const TOKEN_TYPES=["color","string","number","dimension","duration","font","boolean"];
function slug(){return selected.id.split(".").at(-1)}
const NARRATIVE_LIMIT=50000;
function fieldCounter(control,limit){const out=el("span");out.className="counter";out.setAttribute("aria-hidden","true");const paint=()=>{const text=control.value.trim(),chars=control.value.length;out.textContent=`${text?text.split(/\s+/).length:0} words · ${chars.toLocaleString()} of ${limit.toLocaleString()} characters`;out.classList.toggle("near-limit",chars>limit*0.9)};control.addEventListener("input",paint);paint();return out}
function labeledField(labelText,tag,value,onInput,options,placeholder){const label=el("label");label.append(document.createTextNode(labelText));let control;if(tag==="select"){control=el("select");for(const opt of options){const o=el("option",opt.replaceAll("_"," "));o.value=opt;if(opt===value)o.selected=true;control.append(o)}control.addEventListener("change",()=>{onInput(control.value);markDirty()})}else{control=el(tag);control.value=value;if(placeholder)control.placeholder=placeholder;control.addEventListener("input",()=>{onInput(control.value);markDirty()})}label.append(control);if(tag==="textarea"){control.maxLength=NARRATIVE_LIMIT;label.append(fieldCounter(control,NARRATIVE_LIMIT))}return label}
function removeButton(text,onClick){const b=el("button",text);b.type="button";b.className="remove";b.addEventListener("click",()=>{onClick();markDirty()});return b}
function stringList(title,arr,rerender,placeholder){const box=el("div");box.className="subgroup";box.append(el("p",title));arr.forEach((val,i)=>{const row=el("div");row.className="spec-row";const input=el("input");input.value=val;if(placeholder)input.placeholder=placeholder;input.addEventListener("input",()=>{arr[i]=input.value;markDirty()});row.append(input);if(arr.length>1)row.append(removeButton("Remove",()=>{arr.splice(i,1);rerender();markDirty()}));box.append(row)});const add=el("button",`Add ${title.toLowerCase()} item`);add.type="button";add.addEventListener("click",()=>{arr.push("");rerender();markDirty()});box.append(add);return box}
let dragArr=null,dragFrom=null;
function move(arr,from,to,rerender){if(to<0||to>=arr.length||from===to)return;arr.splice(to,0,arr.splice(from,1)[0]);rerender();markDirty()}
function toolButton(text,onClick){const b=el("button",text);b.type="button";b.className="tool";b.addEventListener("click",onClick);return b}
// Drag lives on a handle, not the card: a draggable card breaks text selection inside its inputs.
function cardTools(card,arr,i,kind,rerender,removeLabel){card.addEventListener("dragover",event=>{if(dragArr===arr)event.preventDefault()});card.addEventListener("drop",event=>{if(dragArr!==arr||dragFrom===null)return;event.preventDefault();move(arr,dragFrom,i,rerender);dragArr=null;dragFrom=null});const tools=el("div");tools.className="item-tools";const handle=el("span","⠿");handle.className="drag-handle";handle.draggable=true;handle.title="Drag to reorder";handle.setAttribute("aria-hidden","true");handle.addEventListener("dragstart",event=>{dragArr=arr;dragFrom=i;event.dataTransfer.effectAllowed="move";event.dataTransfer.setData("text/plain","")});handle.addEventListener("dragend",()=>{dragArr=null;dragFrom=null});const up=toolButton("Move up",()=>move(arr,i,i-1,rerender));up.disabled=i===0;const down=toolButton("Move down",()=>move(arr,i,i+1,rerender));down.disabled=i===arr.length-1;const copy=toolButton("Duplicate",()=>{const clone=structuredClone(arr[i]);clone.id=newId(kind);arr.splice(i+1,0,clone);rerender();markDirty()});tools.append(handle,up,down,copy,removeButton(removeLabel,()=>{arr.splice(i,1);rerender()}));return tools}
function updateCompleteness(){const meter=document.getElementById("section-completeness");if(!meter||!selected)return;const filled=[selected.blocks,selected.rules,selected.tokens,selected.examples,selected.patterns].filter(group=>group.length).length;meter.value=filled;message("completeness-label",`${filled} of 5 content types filled.`)}
function renderInto(id,items,build){const root=document.getElementById(id);if(!root)return;root.replaceChildren();items.forEach((item,i)=>root.append(build(item,i)));const count=document.getElementById(`count-${id}`);if(count)count.textContent=items.length?`(${items.length})`:"(empty)";updateCompleteness()}
function renderBlocks(){renderInto("block-editors",selected.blocks,(block,i)=>{const wrap=el("div");wrap.className="block-editor";wrap.append(labeledField(`${block.type.replaceAll("_"," ")} content`,"textarea",block.text,v=>block.text=v,undefined,"e.g. Our voice is plain-spoken and specific. We earn trust by naming trade-offs, not hiding them."),cardTools(wrap,selected.blocks,i,"block",renderBlocks,"Remove paragraph"));return wrap})}
function renderRules(){renderInto("rule-editors",selected.rules,(rule,i)=>{const card=el("div");card.className="item-editor";card.append(labeledField("Name","input",rule.name,v=>rule.name=v,undefined,"e.g. Never fake urgency"),labeledField("Description","textarea",rule.description,v=>rule.description=v,undefined,"e.g. Countdown timers must reflect a real deadline. No 'ends tonight' that resets daily."),labeledField("Enforcement","select",rule.enforcement,v=>rule.enforcement=v,["advisory","warning","blocking"]),cardTools(card,selected.rules,i,"rule",renderRules,"Remove rule"));return card})}
function renderTokens(){renderInto("token-editors",selected.tokens,(token,i)=>{const card=el("div");card.className="item-editor";card.append(labeledField("Name","input",token.name,v=>token.name=v,undefined,"e.g. Primary color, Body font"),labeledField("Type","select",token.value_type,v=>token.value_type=v,TOKEN_TYPES),labeledField("Value","input",String(token.value),v=>token.value=v,undefined,"e.g. #1a1a1a for color, or Inter for font"),cardTools(card,selected.tokens,i,"token",renderTokens,"Remove token"));return card})}
function renderExamples(){renderInto("example-editors",selected.examples,(ex,i)=>{const card=el("div");card.className="item-editor";card.append(labeledField("Kind","select",ex.kind,v=>ex.kind=v,["do","dont","context"]),labeledField("Text","textarea",ex.text,v=>ex.text=v,undefined,"e.g. Don't: 'Leverage synergies to unlock value.' Do: 'Help your team share what works.'"),cardTools(card,selected.examples,i,"example",renderExamples,"Remove example"));return card})}
function renderPatterns(){renderInto("pattern-editors",selected.patterns,(p,i)=>{const card=el("div");card.className="item-editor";card.append(labeledField("Name","input",p.name,v=>p.name=v,undefined,"e.g. Say / never say"),labeledField("Kind","select",p.kind,v=>p.kind=v,PATTERN_KINDS),labeledField("Summary","textarea",p.summary,v=>p.summary=v,undefined,"e.g. Turns the voice into concrete word choices anyone can apply."));const specs=el("div");specs.className="subgroup";specs.append(el("p","Specifications"));p.specifications.forEach((s,si)=>{const row=el("div");row.className="spec-row";row.append(labeledField("Label","input",s.label,v=>s.label=v,undefined,"e.g. Say"),labeledField("Value","textarea",s.value,v=>s.value=v,undefined,"e.g. Plain, direct, human words"));if(p.specifications.length>1)row.append(removeButton("Remove",()=>{p.specifications.splice(si,1);renderPatterns();markDirty()}));specs.append(row)});const addSpec=el("button","Add specification");addSpec.type="button";addSpec.addEventListener("click",()=>{p.specifications.push({label:"",value:""});renderPatterns();markDirty()});specs.append(addSpec);card.append(specs,stringList("Do",p.do_guidance,renderPatterns,"e.g. Use verbs people say out loud"),stringList("Do not",p.dont_guidance,renderPatterns,"e.g. Reach for corporate abstractions"),cardTools(card,selected.patterns,i,"pattern",renderPatterns,"Remove pattern"));return card})}
function renderNav(){const nav=document.getElementById("section-navigation");nav.replaceChildren();for(const section of draft.sections){const button=el("button",`${section.title} — ${section.status}`);button.type="button";if(selected&&section.id===selected.id)button.setAttribute("aria-current","true");button.addEventListener("click",()=>choose(draft.sections.find(s=>s.id===section.id)));nav.append(button)}}
function choose(section){
  if(selected&&pendingSectionSaves.has(selected.id))performAutosave();
  const local=pendingSectionSaves.get(section.id)||failedSectionSaves.get(section.id)||(activeSectionSave?.id===section.id?activeSectionSave.section:null);
  selected=local?JSON.parse(JSON.stringify(local)):section;
  if(!local)savedSectionSignatures.set(section.id,JSON.stringify(section));
  document.getElementById("section-title").textContent=selected.title;
  document.getElementById("section-status").value=selected.status;
  renderBlocks();renderRules();renderTokens();renderExamples();renderPatterns();renderNav();updateSaveFeedback();
}
async function workshop(){try{draft=await(await fetch(`/api/brand-systems/${encodeURIComponent(brandId)}`)).json();document.getElementById("brand-title").textContent=draft.brand_name;document.getElementById("revision-label").textContent=`Draft revision ${draft.revision}`;renderBrief();renderEvidence();const bible=el("a","View complete brand bible");bible.href=`/brand-systems/${encodeURIComponent(brandId)}/bible`;document.querySelector(".workshop-head").append(bible);const wanted=decodeURIComponent(location.hash.slice(1));choose(draft.sections.find(s=>s.id===wanted)||draft.sections[0]);renderAssets();reattachGeneration()}catch{message("editor-status","Could not load this workspace.")}}
const IMAGE_MEDIA_TYPES=["image/gif","image/jpeg","image/png","image/svg+xml","image/webp"];
function renderAssets(){const list=document.getElementById("asset-list");if(!list)return;list.replaceChildren();if(!draft.assets.length)list.append(el("li","No production assets uploaded yet."));for(const asset of draft.assets){const kb=Math.max(1,Math.round(asset.size_bytes/1024));const item=el("li");item.className="asset-item";const href=`/api/brand-systems/${encodeURIComponent(brandId)}/assets/${encodeURIComponent(asset.id)}/content`;if(IMAGE_MEDIA_TYPES.includes(asset.media_type)){const thumb=el("img");thumb.className="asset-thumb";thumb.src=href;thumb.alt=`Preview of ${asset.name}`;thumb.loading="lazy";item.append(thumb)}const words=el("div");words.className="asset-words";const link=el("a",asset.name);link.href=href;words.append(link,el("span",`${asset.media_type}, ${kb} KB${asset.required?"":" (optional)"}`));item.append(words);list.append(item)}const source=document.getElementById("derivative-source");if(!source)return;const prior=source.value;source.replaceChildren();const empty=el("option","Choose a raster logo");empty.value="";source.append(empty);for(const asset of draft.assets.filter(item=>["image/gif","image/jpeg","image/png","image/webp"].includes(item.media_type))){const option=el("option",asset.name);option.value=asset.id;source.append(option)}if([...source.options].some(option=>option.value===prior))source.value=prior}
document.getElementById("logo-form")?.addEventListener("submit",async event=>{event.preventDefault();message("logo-status","Generating… this can take up to a minute.");const response=await fetch(`/api/brand-systems/${encodeURIComponent(brandId)}/logo-generations`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({expected_revision:draft.revision,instructions:document.getElementById("logo-instructions").value})});if(response.ok){draft=await response.json();document.getElementById("revision-label").textContent=`Draft revision ${draft.revision}`;renderAssets();message("logo-status","Logo added to your assets.")}else message("logo-status",response.status===409?"This draft changed elsewhere. Reload before generating again.":response.status===503?"Image generation isn't configured on the server.":response.status===422?"The image model declined that request. Try different instructions.":"Could not generate a logo right now.")});
document.getElementById("asset-form")?.addEventListener("submit",async event=>{event.preventDefault();const fileInput=document.getElementById("asset-file");if(!fileInput.files.length){message("asset-status","Choose a file first.");return}const body=new FormData();body.append("expected_revision",draft.revision);body.append("name",document.getElementById("asset-name").value);body.append("required",document.getElementById("asset-required").checked);body.append("file",fileInput.files[0]);message("asset-status","Uploading…");const response=await fetch(`/api/brand-systems/${encodeURIComponent(brandId)}/asset-uploads`,{method:"POST",body});if(response.ok){draft=await response.json();document.getElementById("revision-label").textContent=`Draft revision ${draft.revision}`;event.target.reset();renderAssets();message("asset-status","Uploaded.")}else message("asset-status",response.status===409?"This draft changed elsewhere. Reload before uploading again.":response.status===413?"That file is too large.":response.status===422?"That file type is not accepted.":"Could not upload that file.")});
async function createDerivatives(resource,label,body={}){const source=document.getElementById("derivative-source").value;if(!source){message("derivative-status","Choose a raster logo first.");return}const buttons=document.querySelectorAll(".derivative-tools button");buttons.forEach(button=>button.disabled=true);message("derivative-status",`${label}…`);try{const response=await fetch(`/api/brand-systems/${encodeURIComponent(brandId)}/assets/${encodeURIComponent(source)}/${resource}`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({expected_revision:draft.revision,...body})});if(response.ok){draft=await response.json();document.getElementById("revision-label").textContent=`Draft revision ${draft.revision}`;renderAssets();message("derivative-status",`${label} complete. New assets are ready.`)}else message("derivative-status",response.status===409?"This draft changed elsewhere. Reload before creating derivatives.":response.status===404?"That source asset no longer exists.":response.status===422?"That logo could not be processed. Choose a valid raster logo.":response.status===503?"AI image editing is unavailable right now.":"Could not create those derivatives.")}finally{buttons.forEach(button=>button.disabled=false)}}
document.getElementById("create-favicon-set")?.addEventListener("click",()=>createDerivatives("favicon-sets","Creating favicon and app icons"));
document.getElementById("create-vector")?.addEventListener("click",()=>createDerivatives("vectorizations","Vectorizing logo"));
document.getElementById("create-logo-variants")?.addEventListener("click",()=>{const variants=[...document.querySelectorAll('input[name="logo-variant"]:checked')].map(input=>input.value);if(!variants.length){message("derivative-status","Select at least one AI variant.");return}createDerivatives("logo-variant-sets","Creating AI logo variants",{variants})});
document.querySelectorAll("#brief-form textarea,#brief-form select").forEach(control=>control.addEventListener(control.tagName==="SELECT"?"change":"input",scheduleBriefSave));
document.querySelectorAll("[data-brief-suggestion]").forEach(button=>button.addEventListener("click",()=>{const field=document.getElementById(`brief-${button.dataset.briefSuggestion}`);field.value=button.dataset.value;field.dispatchEvent(new Event("input",{bubbles:true}));field.focus()}));
document.getElementById("evidence-form")?.addEventListener("submit",async event=>{event.preventDefault();if(dirty||briefDirty||saving||briefSaving||briefSaveTimer||pendingSectionSaves.size){message("evidence-status","Wait for pending saves, then add this evidence.");return}message("evidence-status","Adding evidence…");const locator=document.getElementById("evidence-locator").value.trim();const response=await fetch(`/api/brand-systems/${encodeURIComponent(brandId)}/evidence`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({expected_revision:draft.revision,kind:document.getElementById("evidence-kind").value,privacy_state:document.getElementById("evidence-privacy").value,title:document.getElementById("evidence-title").value,summary:document.getElementById("evidence-summary").value,locator:locator||null})});if(response.ok){draft=await response.json();if(selected)selected=draft.sections.find(item=>item.id===selected.id);document.getElementById("revision-label").textContent=`Draft revision ${draft.revision}`;event.target.reset();renderEvidence();message("evidence-status","Evidence added with its source and privacy state.")}else message("evidence-status",response.status===409?"This draft changed. Reload before adding evidence.":"Could not add that evidence — check required fields.")});
function showRun(run){currentRun=run;message("generation-status",`Generation ${run.status}: ${run.cursor} of ${run.sections.length} sections accepted.`);const list=document.getElementById("generation-progress");list.replaceChildren();for(const section of run.sections)list.append(el("li",`${section.section_id.replace("section.","")} — ${section.status}`));const active=!["completed","cancelled","failed"].includes(run.status);const resumable=run.status==="paused"||run.status==="failed";document.getElementById("pause-generation").disabled=!active||run.status==="paused";document.getElementById("cancel-generation").disabled=!active;const resume=document.getElementById("resume-generation");if(resume)resume.disabled=!resumable}
async function refreshDraftAfterGeneration(){draft=await(await fetch(`/api/brand-systems/${encodeURIComponent(brandId)}`)).json();if(selected)selected=draft.sections.find(item=>item.id===selected.id);if(selected)choose(selected);else renderNav();document.getElementById("revision-label").textContent=`Draft revision ${draft.revision}`}
function stopGenerationPolling(){if(generationPollTimer){clearTimeout(generationPollTimer);generationPollTimer=null}}
async function pollGeneration(runId){stopGenerationPolling();try{const response=await fetch(`/api/generation-runs/${encodeURIComponent(runId)}`);if(!response.ok)throw new Error();const run=await response.json();showRun(run);if(["completed","cancelled","failed"].includes(run.status)){await refreshDraftAfterGeneration();return}generationPollTimer=setTimeout(()=>pollGeneration(runId),1500)}catch{message("generation-status","Could not check generation status. Retrying…");generationPollTimer=setTimeout(()=>pollGeneration(runId),3000)}}
function watchGeneration(run){stopGenerationPolling();if(generationStream)generationStream.close();generationStream=new EventSource(`/api/generation-runs/${encodeURIComponent(run.id)}/stream`);generationStream.onmessage=async event=>{const update=JSON.parse(event.data);showRun({id:update.run_id,status:update.status,cursor:update.cursor,sections:update.sections});if(["completed","cancelled","failed"].includes(update.status)){generationStream.close();generationStream=null;stopGenerationPolling();await refreshDraftAfterGeneration()}};generationStream.onerror=()=>{generationStream.close();generationStream=null;message("generation-status","Live progress disconnected. Checking run status…");pollGeneration(run.id)}}
async function startGeneration(target){message("generation-status","Starting generation…");const response=await fetch(`/api/brand-systems/${encodeURIComponent(brandId)}/generation-runs`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({target_section_id:target})});if(!response.ok){message("generation-status","Could not start generation.");return}showRun(await response.json());watchGeneration(currentRun);const resumed=await fetch(`/api/generation-runs/${encodeURIComponent(currentRun.id)}/resume`,{method:"POST"});if(!resumed.ok){generationStream?.close();generationStream=null;message("generation-status","Generation could not continue. Retry when ready.")}}
document.getElementById("generate-complete")?.addEventListener("click",()=>startGeneration(null));
document.getElementById("generate-section")?.addEventListener("click",()=>startGeneration(selected.id));
async function control(command){if(!currentRun)return;const response=await fetch(`/api/generation-runs/${encodeURIComponent(currentRun.id)}/${command}`,{method:"POST"});if(response.ok)showRun(await response.json())}
document.getElementById("pause-generation")?.addEventListener("click",()=>control("pause"));
document.getElementById("resume-generation")?.addEventListener("click",async()=>{if(!currentRun)return;watchGeneration(currentRun);const resumed=await fetch(`/api/generation-runs/${encodeURIComponent(currentRun.id)}/resume`,{method:"POST"});if(!resumed.ok){generationStream?.close();generationStream=null;message("generation-status","Generation could not continue. Retry when ready.")}});
async function reattachGeneration(){const response=await fetch(`/api/brand-systems/${encodeURIComponent(brandId)}/generation-runs/latest`);if(!response.ok)return;const run=await response.json();showRun(run);if(["running","pending"].includes(run.status))watchGeneration(run);else if(run.status==="paused")message("generation-status",`Generation paused: ${run.cursor} of ${run.sections.length} sections accepted. Resume to continue.`)}
document.getElementById("cancel-generation")?.addEventListener("click",()=>control("cancel"));
function newId(kind){return `${kind}.${slug()}.${crypto.randomUUID()}`}
document.getElementById("add-paragraph")?.addEventListener("click",()=>{selected.blocks.push({id:newId("block"),type:"paragraph",text:"",references:[]});renderBlocks();markDirty()});
document.getElementById("add-rule")?.addEventListener("click",()=>{selected.rules.push({id:newId("rule"),name:"",description:"",enforcement:"advisory",references:[]});renderRules();markDirty()});
document.getElementById("add-token")?.addEventListener("click",()=>{selected.tokens.push({id:newId("token"),name:"",value_type:"color",value:"",references:[]});renderTokens();markDirty()});
document.getElementById("add-example")?.addEventListener("click",()=>{selected.examples.push({id:newId("example"),kind:"do",text:"",references:[]});renderExamples();markDirty()});
document.getElementById("add-pattern")?.addEventListener("click",()=>{selected.patterns.push({id:newId("pattern"),name:"",kind:"content_template",summary:"",specifications:[{label:"",value:""}],do_guidance:[""],dont_guidance:[""],references:[]});renderPatterns();markDirty()});
document.getElementById("section-status")?.addEventListener("change",markDirty);
document.getElementById("section-form")?.addEventListener("submit",async event=>{event.preventDefault();performAutosave()});
document.addEventListener("keydown",event=>{if(!(event.metaKey||event.ctrlKey)||event.altKey)return;if(event.key==="s"||event.key==="S"){if(page!=="workshop")return;event.preventDefault();performAutosave()}else if(event.key==="Enter"){const group=event.target.closest&&event.target.closest("[data-add]");if(!group)return;event.preventDefault();group.open=true;document.getElementById(group.dataset.add).click();const cards=group.querySelector("div[id$='-editors']").children,last=cards[cards.length-1],field=last&&last.querySelector("input,textarea,select");if(field)field.focus()}});
for(const[id,limit]of[["brand-context",50000],["logo-instructions",2000]]){const field=document.getElementById(id);if(field)field.after(fieldCounter(field,limit))}
document.getElementById("print-bible")?.addEventListener("click",()=>window.print());
let editing=false;
function setEditable(on){document.querySelectorAll('.bible-section[data-locked="0"] [data-block-id]').forEach(node=>{node.contentEditable=on?"true":"false";node.classList.toggle("editable",on)})}
async function bible(){const button=document.getElementById("edit-bible");button.disabled=true;try{draft=await(await fetch(`/api/brand-systems/${encodeURIComponent(brandId)}`)).json();button.disabled=false}catch{message("edit-status","In-place editing is unavailable right now.");return}
const exportBtn=document.getElementById("export-menu-btn"),exportMenu=document.getElementById("export-menu");if(exportBtn&&exportMenu){exportBtn.addEventListener("click",e=>{e.stopPropagation();exportMenu.hidden=!exportMenu.hidden});document.addEventListener("click",e=>{if(!exportMenu.contains(e.target)&&e.target!==exportBtn)exportMenu.hidden=true})}
const picker=document.getElementById("font-picker");
const themeButton=document.getElementById("toggle-bible-theme"),rootStyle=getComputedStyle(document.documentElement),originalTheme={paper:rootStyle.getPropertyValue("--paper"),ink:rootStyle.getPropertyValue("--ink")};themeButton?.addEventListener("click",()=>{const dark=document.documentElement.dataset.previewTheme!=="dark";themeButton.setAttribute("aria-pressed",String(dark));themeButton.textContent=dark?"Use light preview":"Preview dark mode";if(dark){document.documentElement.dataset.previewTheme="dark";document.documentElement.style.setProperty("--paper",originalTheme.ink);document.documentElement.style.setProperty("--ink",originalTheme.paper);document.documentElement.style.setProperty("--surface",`color-mix(in srgb, ${originalTheme.ink} 88%, ${originalTheme.paper})`);document.documentElement.style.setProperty("--line",`color-mix(in srgb, ${originalTheme.paper} 35%, ${originalTheme.ink})`);document.documentElement.style.setProperty("--muted",`color-mix(in srgb, ${originalTheme.paper} 72%, ${originalTheme.ink})`)}else{delete document.documentElement.dataset.previewTheme;for(const name of["--paper","--ink","--surface","--line","--muted"])document.documentElement.style.removeProperty(name)}});
const contentsLinks=[...document.querySelectorAll('.bible-nav a[href^="#"]')],visibleSections=new Map();function markCurrentSection(){const current=[...visibleSections].filter(([,visible])=>visible).map(([section])=>section).sort((a,b)=>Math.abs(a.getBoundingClientRect().top)-Math.abs(b.getBoundingClientRect().top))[0];if(!current)return;for(const link of contentsLinks){if(link.getAttribute("href")===`#${current.id}`)link.setAttribute("aria-current","true");else link.removeAttribute("aria-current")}}if("IntersectionObserver"in window){const observer=new IntersectionObserver(entries=>{for(const entry of entries)visibleSections.set(entry.target,entry.isIntersecting);markCurrentSection()},{rootMargin:"-15% 0px -70% 0px",threshold:[0,.1]});for(const link of contentsLinks){const section=document.getElementById(decodeURIComponent(link.getAttribute("href").slice(1)));if(section)observer.observe(section)}}
button.addEventListener("click",()=>{editing=!editing;button.setAttribute("aria-pressed",String(editing));button.textContent=editing?"Done editing":"Edit in place";setEditable(editing);if(picker)picker.hidden=!editing;message("edit-status",editing?"Editing prose. Changes save when you click out of a block. Locked sections and non-prose content stay in the workshop.":"")});
function ensureFontLink(family){const id="gf-"+family.replace(/[^a-z0-9]+/gi,"-");if(document.getElementById(id))return;const link=el("link");link.id=id;link.rel="stylesheet";link.href="https://fonts.googleapis.com/css2?family="+family.replace(/ /g,"+")+"&display=swap";document.head.append(link)}
document.querySelectorAll("#font-picker select").forEach(select=>select.addEventListener("change",async()=>{const value=select.value,varName=select.dataset.var;if(value){ensureFontLink(value.split("'")[1]);document.documentElement.style.setProperty(varName,value)}else document.documentElement.style.removeProperty(varName);const typo=draft.sections.find(s=>s.id==="section.typography");if(!typo){message("edit-status","No typography section to store fonts in.");return}const tokenId=select.dataset.tokenId;typo.tokens=typo.tokens.filter(t=>t.id!==tokenId);if(value)typo.tokens.push({id:tokenId,name:select.dataset.tokenName,value_type:"font",value,references:[]});message("edit-status","Saving font…");const response=await fetch(`/api/brand-systems/${encodeURIComponent(brandId)}/sections/${encodeURIComponent(typo.id)}`,{method:"PATCH",headers:{"Content-Type":"application/json"},body:JSON.stringify({expected_revision:draft.revision,section:typo})});if(response.ok){draft=await response.json();message("edit-status",`Saved revision ${draft.revision}.`)}else message("edit-status",response.status===409?"This brand changed elsewhere. Reload before editing again.":"Could not save the font.")}));
document.addEventListener("focusout",async event=>{const node=event.target;if(!editing||!node.dataset||!node.dataset.blockId)return;const sectionEl=node.closest("[data-section-id]");const section=draft.sections.find(s=>s.id===sectionEl.dataset.sectionId);const block=section&&section.blocks.find(b=>b.id===node.dataset.blockId);if(!block)return;const text=node.innerText.replace(/\n$/,"");if(text===block.text)return;block.text=text;message("edit-status","Saving…");const response=await fetch(`/api/brand-systems/${encodeURIComponent(brandId)}/sections/${encodeURIComponent(section.id)}`,{method:"PATCH",headers:{"Content-Type":"application/json"},body:JSON.stringify({expected_revision:draft.revision,section})});if(response.ok){draft=await response.json();message("edit-status",`Saved revision ${draft.revision}.`)}else{message("edit-status",response.status===409?"This brand changed elsewhere. Reload before editing again.":"Could not save — copy your text before reloading.")}})}
if(page==="index"){index();prepareSourceWorkspace()}if(page==="workshop")workshop();if(page==="bible")bible();

// Local governance always uses the exact saved revision; no automatic approval.
function reviewMessage(id,text,state="error"){
  const node=document.getElementById(id);if(!node)return;
  node.dataset.state=state;node.textContent=text;
}
function clearReviewConsent(kind){
  reviewConsent[kind]=null;
  const checkbox=document.getElementById(kind==="approval"?"confirm-approval":"confirm-publication");
  if(checkbox)checkbox.checked=false;
}
function clearReviewConfirmations(text=""){
  clearReviewConsent("approval");clearReviewConsent("version");
  if(text){reviewMessage("approval-status",text,"notice");reviewMessage("version-status",text,"notice")}
}
function syncReviewState(){
  if(!draft||!document.getElementById("confirm-approval"))return;
  const pending=dirty||briefDirty||saving||briefSaving||briefSaveTimer||pendingSectionSaves.size||failedSectionSaves.size;
  const changed=reviewRevision!==null&&reviewRevision!==draft.revision;
  if(changed||pending){
    const confirmed=reviewConsent.approval!==null||reviewConsent.version!==null;
    if(confirmed){
      const text=changed
        ?"The draft changed. Review the saved revision and confirm again. Your notes are kept."
        :"Save or recover pending edits before changing saved history. Review and confirm again. Your notes are kept.";
      clearReviewConfirmations(text);
    }else if(changed){
      clearReviewConfirmations();
    }
  }
  reviewRevision=draft.revision;
  for(const id of ["approval-revision","publication-revision"]){const node=document.getElementById(id);if(node)node.textContent=String(draft.revision)}
}
function governanceReady(statusId="governance-status"){
  if(governanceBusy){reviewMessage(statusId,"A local action is in progress. Wait for its result.","pending");return false}
  if(!draft||dirty||briefDirty||saving||briefSaving||briefSaveTimer||pendingSectionSaves.size||failedSectionSaves.size){reviewMessage(statusId,"Save or recover pending edits before changing saved history.");return false}
  if(currentRun&&["running","pending"].includes(currentRun.status)){reviewMessage(statusId,"Pause generation before changing saved history.");return false}
  return true;
}
async function localCommand(resource,body,method="POST",options={}){
  const statusId=options.statusId||"governance-status";
  if(!governanceReady(statusId))return null;
  const revision=options.revision??draft.revision;
  if(revision!==draft.revision){reviewMessage(statusId,"The saved revision changed. Review it and confirm again.");return null}
  governanceBusy=true;
  const controls=[...document.querySelectorAll("#review-controls input,#review-controls button")];
  const disabled=controls.map(node=>node.disabled);controls.forEach(node=>node.disabled=true);
  reviewMessage(statusId,options.pending||"Saving locally…","pending");
  try{
    const response=await fetch(`/api/brand-systems/${encodeURIComponent(brandId)}${resource}`,{method,headers:{"Content-Type":"application/json"},body:JSON.stringify({...body,expected_revision:revision})});
    const data=await response.json();
    if(!response.ok){reviewMessage(statusId,typeof data.detail==="string"?data.detail:"Request refused. Check the fields and the saved revision; your notes are kept.");return null}
    reviewMessage(statusId,"Saved locally.","success");return data;
  }catch{
    reviewMessage(statusId,"Could not confirm the local action finished. Nothing was retried. Check the saved state before trying again; your notes are kept.");return null;
  }finally{
    governanceBusy=false;controls.forEach((node,i)=>node.disabled=disabled[i]);syncReviewState();
    const panel=document.getElementById("review-panel");
    if(panel&&!panel.open&&statusId!=="governance-status")message("governance-status","The local review request finished. Open the approval/version panel to check its result.");
  }
}
for(const[kind,id]of [["approval","confirm-approval"],["version","confirm-publication"]]){
  document.getElementById(id)?.addEventListener("change",event=>{
    const statusId=kind==="approval"?"approval-status":"version-status";
    const requested=event.target.checked;
    syncReviewState();
    if(!requested){reviewConsent[kind]=null;return}
    // syncReviewState invalidates confirmations when the draft is unsaved or has changed revision.
    if(!event.target.checked)return;
    if(!governanceReady(statusId)){clearReviewConsent(kind);return}
    reviewConsent[kind]=draft.revision;
    reviewMessage(statusId,`Confirmed for saved revision ${draft.revision}. Choose the action button to continue.`,"notice");
  });
}
document.getElementById("cancel-review")?.addEventListener("click",()=>{
  if(governanceBusy)return;
  clearReviewConfirmations("Review confirmations cleared. The draft and your notes are kept; no action was submitted.");
});
document.getElementById("review-panel")?.addEventListener("toggle",event=>{
  if(event.target.open){syncReviewState();return}
  if(governanceBusy){message("governance-status","A local review action is still running. Closing the panel does not cancel that request.");return}
  clearReviewConfirmations();
});
for(const command of ["undo","redo"]){document.getElementById(`workspace-${command}`)?.addEventListener("click",async()=>{if(await localCommand(`/${command}`,{}))location.reload()})}
document.getElementById("workspace-backup")?.addEventListener("click",()=>{if(governanceReady())location.href=`/api/brand-systems/${encodeURIComponent(brandId)}/backup`});
document.getElementById("workspace-approve")?.addEventListener("click",async()=>{
  if(governanceBusy)return;
  syncReviewState();
  if(!governanceReady("approval-status"))return;
  const revision=reviewConsent.approval;
  if(!document.getElementById("confirm-approval").checked||revision!==draft.revision){clearReviewConsent("approval");reviewMessage("approval-status","Review this saved revision and confirm your approval first.");return}
  const note=document.getElementById("approval-rationale"),rationale=note.value.trim();
  if(!rationale){note.setAttribute("aria-invalid","true");note.focus();reviewMessage("approval-status","Add a short review note.");return}
  note.removeAttribute("aria-invalid");
  try{
    const data=await localCommand("/approvals",{rationale},"POST",{statusId:"approval-status",revision,pending:`Recording your approval for saved revision ${revision}…`});
    if(data){
      if(data.draft_revision!==revision){reviewMessage("approval-status","Could not verify the approval revision. Check the saved state before trying again.");return}
      reviewMessage("approval-status",`Your approval was recorded for saved revision ${revision}.${draft.revision!==revision?" Newer edits need their own review.":""}`,"success");
    }
  }finally{clearReviewConsent("approval")}
});
document.getElementById("workspace-publish")?.addEventListener("click",async()=>{
  if(governanceBusy)return;
  syncReviewState();
  if(!governanceReady("version-status"))return;
  const revision=reviewConsent.version;
  if(!document.getElementById("confirm-publication").checked||revision!==draft.revision){clearReviewConsent("version");reviewMessage("version-status","Confirm saving this exact revision as a local version first.");return}
  const versionInput=document.getElementById("publication-version"),summaryInput=document.getElementById("publication-summary");
  const version=versionInput.value.trim(),change_summary=summaryInput.value.trim();
  if(!/^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$/.test(version)||!change_summary){
    const invalid=!/^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$/.test(version)?versionInput:summaryInput;
    invalid.setAttribute("aria-invalid","true");invalid.focus();reviewMessage("version-status","Enter a version such as 1.0.0 and a short change summary.");return;
  }
  versionInput.removeAttribute("aria-invalid");summaryInput.removeAttribute("aria-invalid");
  try{
    const data=await localCommand("/versions",{version,change_summary},"POST",{statusId:"version-status",revision,pending:`Saving local version ${version} from revision ${revision}…`});
    if(data){
      if(data.draft_revision!==revision||data.version!==version){reviewMessage("version-status","Could not verify the saved version. Check the saved state before trying again.");return}
      const downloads=document.getElementById("publication-downloads");downloads.replaceChildren();
      for(const format of ["markdown","archive"]){const link=el("a",`Download local ${version} ${format}`);link.href=`/api/brand-systems/${encodeURIComponent(brandId)}/versions/${encodeURIComponent(version)}/exports/${format}`;downloads.append(link)}
      reviewMessage("version-status",`Local version ${version} was saved from revision ${revision}. Nothing was externally published.` ,"success");
    }
  }finally{clearReviewConsent("version")}
});
document.getElementById("workspace-trash")?.addEventListener("click",async()=>{
  if(!document.getElementById("confirm-trash").checked){message("governance-status","Confirm moving this brand to recoverable trash.");return}
  if(await localCommand("",{reason:"Owner selected recoverable trash in the local workshop."},"DELETE"))location.href="/brand-systems";
});
document.getElementById("workspace-restore")?.addEventListener("click",async()=>{
  if(!governanceReady())return;
  const file=document.getElementById("workspace-backup-file").files[0];
  if(!file||!document.getElementById("confirm-restore").checked){message("governance-status","Choose a workspace backup and confirm restoring it into this same brand.");return}
  try{
    const response=await fetch(`/api/brand-system-backups?expectedRevision=${draft.revision}&expectedBrandId=${encodeURIComponent(brandId)}`,{method:"POST",headers:{"Content-Type":"application/zip"},body:file});
    if(response.ok){location.reload();return}
    const data=await response.json();message("governance-status",typeof data.detail==="string"?data.detail:"Backup was refused; current work was preserved.");
  }catch{message("governance-status","Restore could not complete. Check the saved revision before retrying.")}
});
document.getElementById("load-trash")?.addEventListener("click",async()=>{
  const list=document.getElementById("trash-list");message("trash-status","Loading recoverable brands…");
  try{
    const response=await fetch("/api/brand-system-trash?page=1&pageSize=100");if(!response.ok)throw new Error();const data=await response.json();list.replaceChildren();
    for(const item of data.items){const row=el("p",`${item.brand_name} — `),button=el("button","Restore brand");button.type="button";button.addEventListener("click",async()=>{button.disabled=true;try{const restored=await fetch(`/api/brand-system-trash/${encodeURIComponent(item.brand_id)}/restore`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({expected_revision:item.revision})});if(restored.ok)location.href=`/brand-systems/${encodeURIComponent(item.brand_id)}`;else message("trash-status","That brand changed. Reload the trash list before restoring.")}catch{message("trash-status","Could not restore this brand. Nothing was retried.")}finally{button.disabled=false}});row.append(button);list.append(row)}
    message("trash-status",data.items.length?"Choose a brand to restore.":"No recoverable brands.");
  }catch{message("trash-status","Could not read recoverable trash.")}
});
