"use strict";
const $=id=>document.getElementById(id);
let token=location.hash.slice(1)||sessionStorage.getItem("aether-capability")||"";
if(location.hash){sessionStorage.setItem("aether-capability",token);history.replaceState(null,"",location.pathname);}
let navigating=false, viewGeneration=0, model=null, cells=[], selected=null, undoStack=[], redoStack=[], dirty=false, busy=false, searchOffset=0;
const copy=x=>JSON.parse(JSON.stringify(x));
function notice(message,error=false){$("notice").textContent=String(message);$("notice").classList.toggle("error-notice",error);}
async function api(action,payload={}){
  const r=await fetch("/api/"+action,{method:"POST",headers:{"Content-Type":"application/json","X-Aether-Token":token},body:JSON.stringify(payload)});
  const data=await r.json();if(!r.ok)throw Error(data.error||"Local request failed");return data;
}
function control(tag,text,fn){const el=document.createElement(tag);el.textContent=text;if(fn)el.addEventListener("click",fn);return el;}
function guard(fn){return async (...args)=>{try{await fn(...args);}catch(e){notice(e.message,true);}};}
function mark(){dirty=true;if(typeof invalidatePlan==="function")invalidatePlan();for(const badge of document.querySelectorAll(".output-badge")){badge.textContent="stale · unsaved source";badge.classList.add("warning");}$("dirty").textContent="Unsaved draft";updateButtons();if(typeof autosaveSchedule==="function")autosaveSchedule();}
function remember(){undoStack.push(copy(cells));if(undoStack.length>24)undoStack.shift();while(undoStack.length>1&&JSON.stringify(undoStack).length>4*1024*1024)undoStack.shift();redoStack=[];}
function updateButtons(){
  for(const id of ["save","insert","insert-md","insert-raw","next-match"])$(id).disabled=!model||busy||navigating;
  $("undo").disabled=!model||!undoStack.length||navigating;
  $("redo").disabled=!model||!redoStack.length||navigating;
  for(const id of ["new","documents","import"])$(id).disabled=busy||navigating;
  for(const e of $("cells").querySelectorAll("textarea,button,select"))e.disabled=navigating;
}
function choose(id){selected=id;for(const e of document.querySelectorAll(".cell"))e.classList.toggle("selected",e.dataset.id===id);}
function change(fn){remember();fn();mark();render();}
function frame(content,cls){const f=document.createElement("iframe");f.className=cls;f.title=cls==="preview"?"Inert Markdown preview":"Inert scientific output";f.setAttribute("sandbox","allow-downloads");f.srcdoc=content;return f;}
function render(){
  $("cells").replaceChildren();updateButtons();if(!model)return;
  $("title").textContent="Notebook "+model.notebook_id.slice(0,12);$("identity").textContent="Revision "+model.revision.id+" · Source "+model.revision.source_digest;
  cells.forEach((cell,index)=>{
    const el=document.createElement("article");el.className="cell "+cell.kind;el.dataset.id=cell.id;if(selected===cell.id)el.classList.add("selected");
    const head=document.createElement("div");head.className="cell-head";head.append(control("strong",String(index+1).padStart(2,"0")+" · "+cell.kind),control("span",cell.id));head.lastChild.className="cell-id";el.append(head);
    const controls=document.createElement("div");controls.className="cell-controls";
    const type=document.createElement("select");type.setAttribute("aria-label","Cell type "+(index+1));
    for(const k of ["code","markdown","raw"]){const opt=control("option",k);opt.value=k;opt.selected=k===cell.kind;type.append(opt);}
    type.onchange=()=>change(()=>{cell.kind=type.value;});controls.append(type);
    const action=(label,fn)=>controls.append(control("button",label,fn));
    action("↑",()=>change(()=>{if(index>0)[cells[index-1],cells[index]]=[cells[index],cells[index-1]];}));controls.lastChild.setAttribute("aria-label","Move cell up");
    action("↓",()=>change(()=>{if(index+1<cells.length)[cells[index+1],cells[index]]=[cells[index],cells[index+1]];}));controls.lastChild.setAttribute("aria-label","Move cell down");
    action("Duplicate",()=>change(()=>{const c={...cell,id:crypto.randomUUID(),duplicate_of:cell.duplicate_of||cell.id};cells.splice(index+1,0,c);selected=c.id;}));
    action("Delete",()=>{if(confirm("Delete this cell from the draft? Saved revisions remain."))change(()=>cells.splice(index,1));});
    const area=document.createElement("textarea");area.value=cell.source;area.spellcheck=false;area.setAttribute("aria-label","Cell "+(index+1)+" source");area.rows=Math.min(18,Math.max(4,cell.source.split("\n").length+1));
    let typing=false;area.addEventListener("focus",()=>{choose(cell.id);typing=false;});area.addEventListener("input",()=>{if(!typing){remember();typing=true;}cell.source=area.value;mark();});
    area.addEventListener("keydown",e=>{if(e.key==="Tab"&&!e.shiftKey){e.preventDefault();area.setRangeText("    ",area.selectionStart,area.selectionEnd,"end");area.dispatchEvent(new Event("input"));}if(e.key==="Escape"){e.preventDefault();controls.querySelector("select").focus();}});
    const preview=document.createElement("div");action("Preview",guard(async()=>{if(preview.childNodes.length){preview.replaceChildren();area.hidden=false;return;}const r=await api("preview",{revision:model.revision.id,cell});preview.append(frame(r.html,"preview"));area.hidden=true;}));
    if(typeof addRuntimeControls==="function")addRuntimeControls(controls,cell,index);
    el.append(controls,area,preview);const output=document.createElement("div");output.className="cell-output";output.id="output-"+cell.id;el.append(output);$("cells").append(el);
  });
  updateButtons();
  if(typeof refreshOutputs==="function")refreshOutputs();
}
async function refreshList(){const list=await api("list");$("documents").replaceChildren(control("option","Select…"));$("documents").firstChild.value="";for(const n of list.notebooks){const opt=control("option",n.id.slice(0,20));opt.value=n.revision;opt.selected=model&&n.id===model.notebook_id;$("documents").append(opt);}}
async function adopt(doc){const generation=++viewGeneration;resetDraft();runtime=null;
  $("clean-evidence").replaceChildren();$("comparison").textContent="";$("clean-state").textContent="No clean run";
  $("kernel-state").textContent="No live kernel";$("batch-state").textContent="";
  lastCleanRun=null;model=doc;sessionStorage.setItem("aether-last-notebook",doc.notebook_id);cells=copy(doc.cells);selected=cells[0]?.id||null;dirty=false;undoStack=[];redoStack=[];$("dirty").textContent="Saved";render();await refreshList();if(generation===viewGeneration&&typeof onAdopt==="function")await onAdopt(generation);}
function mayLeave(){return !busy&&!navigating&&(!dirty||confirm("Leave unsaved draft? Saved revision remains unchanged."));}
async function navigate(action){
  if(navigating||busy)return;
  navigating=true;
  // Remove the previous view synchronously before the first network await.
  // Never allow input intended for the next document to mutate the old view.
  $("cells").replaceChildren();updateButtons();
  try{await action();}
  finally{navigating=false;render();updateButtons();}
}
async function save(){
  if(!model||busy||navigating)return;busy=true;notice("Saving revision…");updateButtons();clearTimeout(journalTimer);await journalPending;
  const snapshot=copy(cells),draft=draftId,revision=model.revision.id;
  try{const doc=await api("save",{revision,cells:snapshot,draft_id:draft});
    if(JSON.stringify(snapshot)!==JSON.stringify(cells)){resetDraft();model=doc;mark();notice("Revision saved; newer draft changes remain.");}
    else{await adopt(doc);notice("Revision saved.");}
  }finally{busy=false;updateButtons();if(dirty)autosaveSchedule();}
}
function insert(kind){if(!model)return;change(()=>{const c={id:crypto.randomUUID(),kind,source:""};const i=cells.findIndex(x=>x.id===selected);cells.splice(i<0?cells.length:i+1,0,c);selected=c.id;});document.querySelector(".cell.selected textarea")?.focus();}
$("new").onclick=guard(async()=>{if(mayLeave())await navigate(async()=>adopt(await api("new")));});
$("documents").onchange=guard(async()=>{const revision=$("documents").value;if(revision&&mayLeave())await navigate(async()=>adopt(await api("open",{revision})));});
$("import").onchange=guard(async()=>{const f=$("import").files[0];if(!f||!mayLeave())return;await navigate(async()=>{if(f.size>16*1024*1024)throw Error("Notebook exceeds import limit");const b=new Uint8Array(await f.arrayBuffer());let s="";for(let i=0;i<b.length;i+=8192)s+=String.fromCharCode(...b.subarray(i,i+8192));await adopt(await api("import",{data:btoa(s)}));$("import").value="";});});
$("save").onclick=guard(save);$("insert").onclick=()=>insert("code");$("insert-md").onclick=()=>insert("markdown");$("insert-raw").onclick=()=>insert("raw");
$("undo").onclick=()=>{if(undoStack.length){redoStack.push(copy(cells));cells=undoStack.pop();mark();render();}};
$("redo").onclick=()=>{if(redoStack.length){undoStack.push(copy(cells));cells=redoStack.pop();mark();render();}};
$("next-match").onclick=()=>{const q=$("search").value;if(!q)return;const hits=[];cells.forEach(c=>{let start=0;while(start<c.source.length){const i=c.source.indexOf(q,start);if(i<0)break;hits.push([c.id,i]);start=i+q.length;}});if(!hits.length){notice("No matches");return;}const [id,i]=hits[searchOffset++%hits.length];choose(id);const a=document.querySelector('[data-id="'+id+'"] textarea');a.hidden=false;a.focus();a.setSelectionRange(i,i+q.length);notice("Match "+((searchOffset-1)%hits.length+1)+" of "+hits.length);};
$("search").oninput=()=>searchOffset=0;
document.addEventListener("keydown",e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="s"){e.preventDefault();guard(save)();}if((e.ctrlKey||e.metaKey)&&e.key==="Enter"&&typeof runSelected==="function"){e.preventDefault();guard(runSelected)();}});
window.addEventListener("beforeunload",e=>{if(dirty){e.preventDefault();e.returnValue="";}});
updateButtons();


let runtime=null,polling=false;
function addRuntimeControls(controls,cell,index){
  if(cell.kind!=="code")return;
  controls.append(control("button","Run cell",guard(async()=>{choose(cell.id);await runSelected();})));
  controls.append(control("button","Clear display",guard(async()=>{await api("clear-output",{revision:model.revision.id,cell:cell.id});await refreshOutputs();})));
}
async function refreshOutputs(){
  if(!model||polling)return;polling=true;
  const revision=model.revision.id,generation=viewGeneration;
  try{
    const r=await api("interactive-status",{revision});
    if(!model||model.revision.id!==revision||generation!==viewGeneration)return;
    runtime=r;
    $("kernel-state").textContent=r.session?(r.session.alive?"Ready":"Kernel lost")+" · epoch "+r.session.epoch+" · "+(r.approved_revision===revision&&!dirty?"approved":"approval required"):"No live kernel";
    const b=r.batch;
    $("batch-state").textContent=b?b.state+" · "+b.completed.length+" / "+(b.completed.length+b.queued.length+(b.current?1:0))+" cells · "+b.elapsed+" s"+(b.message?" · "+b.message:""):"";
    for(const o of r.outputs.cells){
      const el=$("output-"+o.cell_id);if(!el)continue;
      const label=(dirty&&o.badge!=="not_run"?"stale":o.badge)+(o.state?" · "+o.state:"")+(o.omitted_events?" · truncated":"");
      if(el.dataset.html===o.html&&el.dataset.label===label)continue;
      el.dataset.html=o.html;el.dataset.label=label;el.replaceChildren();
      if(o.badge!=="not_run"||o.html){
        const badge=control("span",label);badge.className="badge output-badge"+(label.includes("stale")?" warning":"");el.append(badge);
        if(o.html){const f=frame(o.html.startsWith("<!doctype")?o.html:"<!doctype html><meta charset=utf-8><meta http-equiv='Content-Security-Policy' content=\"default-src 'none'; img-src data:; style-src 'unsafe-inline'\"><style>body{font-family:system-ui;color:#24354a}pre{white-space:pre-wrap;overflow-wrap:anywhere}img{max-width:100%;height:auto}table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:.4rem}figure{margin:.5rem}</style>"+o.html,"output");
          const zoom=control("button","Expand output",()=>{const expanded=f.classList.toggle("expanded");zoom.textContent=expanded?"Collapse output":"Expand output";});el.append(zoom,f);}
      }
    }
  }catch(e){if(model&&model.revision.id===revision&&generation===viewGeneration)$("kernel-state").textContent="Status unavailable: "+e.message;}finally{polling=false;}
}
async function approveInteractive(){
  if(!model||dirty||busy||navigating)throw Error("Save the draft before approving code execution.");
  if(!confirm("Approve this saved source revision and selected local interpreter? Python can read, write and execute with your user permissions. It is not sandboxed."))return false;
  const revision=model.revision.id,generation=viewGeneration;
  const r=await api("interactive-approve",{revision,environment:$("environment").value,approved:true});
  if(generation!==viewGeneration||model.revision.id!==revision||dirty)throw Error("Editor changed during approval; run not dispatched.");
  runtime={session:r.session,approved_revision:r.approved_revision};
  await refreshOutputs();return true;
}
async function runMode(mode){
  if(!model||dirty||busy||navigating)throw Error("Save the draft before running.");
  const revision=model.revision.id,generation=viewGeneration,cell=selected;
  if(!runtime||runtime.approved_revision!==model.revision.id||!runtime.session?.alive){if(!await approveInteractive())return;}
  if(generation!==viewGeneration||model.revision.id!==revision||dirty)throw Error("Editor changed; run not dispatched.");
  await api("interactive-run",{revision,cell,mode,stop_on_error:$("stop-error").checked});await refreshOutputs();
}
async function runSelected(){await runMode("selected");}
$("approve").onclick=guard(approveInteractive);$("run-selected").onclick=guard(runSelected);$("run-below").onclick=guard(()=>runMode("below"));$("run-all").onclick=guard(()=>runMode("all"));
$("interrupt").onclick=guard(async()=>{if(model){await api("interactive-interrupt",{revision:model.revision.id});await refreshOutputs();}});
$("restart").onclick=guard(async()=>{if(model&&confirm("Restart kernel? Live Python variables are lost; saved evidence remains.")){await api("interactive-restart",{revision:model.revision.id});await refreshOutputs();}});
$("shutdown").onclick=guard(async()=>{if(model&&confirm("Shut down this kernel?")){await api("interactive-shutdown",{revision:model.revision.id});await refreshOutputs();}});
async function onAdopt(generation){invalidatePlan();await refreshOutputs();if(generation!==viewGeneration)return;await refreshResearch();if(generation!==viewGeneration)return;await refreshHistory();}
async function initialize(){
  await refreshList();
  const env=await api("environments");$("environment").replaceChildren();
  for(const [name,path] of Object.entries(env.candidates)){const o=control("option",name+" — "+path);o.value=name;$("environment").append(o);}
  const last=sessionStorage.getItem("aether-last-notebook");
  if(last){const r=await api("list");const n=r.notebooks.find(x=>x.id===last);if(n)await adopt(await api("open",{revision:n.revision}));}
}



let frozenPlan=null,cleanPolling=false,lastCleanRun=null,declared=new Map();
function invalidatePlan(){frozenPlan=null;$("frozen-plan").textContent="Not frozen — review current parameters and inputs.";$("run-clean").disabled=true;}
function keyInput(a){return a.name+"\u0000"+a.sha256;}
async function refreshInputs(){
  const r=await api("input-list");const div=$("declared-inputs");div.replaceChildren();
  for(const a of r.inputs){const label=document.createElement("label");label.className="input-row";const check=document.createElement("input");check.type="checkbox";check.checked=declared.has(keyInput(a));
    check.onchange=()=>{if(check.checked)declared.set(keyInput(a),a);else declared.delete(keyInput(a));invalidatePlan();};
    label.append(check,document.createTextNode(a.name+" · "+a.size+" B · "+a.sha256.slice(0,12)));div.append(label);}
}
async function encodeFile(f){if(f.size>16*1024*1024)throw Error("Upload exceeds 16 MiB browser limit");const b=new Uint8Array(await f.arrayBuffer());let s="";for(let i=0;i<b.length;i+=8192)s+=String.fromCharCode(...b.subarray(i,i+8192));return btoa(s);}
$("input-file").onchange=guard(async()=>{const f=$("input-file").files[0];if(!f)return;const a=await api("input-upload",{name:f.name,data:await encodeFile(f)});declared.set(keyInput(a),a);invalidatePlan();await refreshInputs();$("input-file").value="";});
for(const id of ["parameters","seed","clean-policy","environment"])$(id).addEventListener("change",invalidatePlan);
$("parameters").addEventListener("input",invalidatePlan);
$("freeze-plan").onclick=guard(async()=>{
  if(!model||dirty)throw Error("Save the draft before freezing a clean plan.");
  if(!confirm("Approve the selected local interpreter and exact saved source for a clean plan? Code will run with your user permissions when explicitly started."))return;
  const r=await api("plan-freeze",{revision:model.revision.id,environment:$("environment").value,approved:true,parameters_json:$("parameters").value,
    inputs:[...declared.values()],seed:$("seed").value===""?null:Number($("seed").value),error_policy:$("clean-policy").value});
  frozenPlan=r.id;$("frozen-plan").textContent="Plan "+r.id+"\n"+r.canonical_plan+"\nEnvironment "+r.environment.executable;$("run-clean").disabled=false;notice("Frozen plan ready; run requires explicit approval.");
});
$("run-clean").onclick=guard(async()=>{if(!frozenPlan||dirty)throw Error("Freeze the current saved plan first.");if(!confirm("Execute this frozen plan in a fresh local Python process? Not sandboxed."))return;
  await api("clean-run",{revision:model.revision.id,plan_id:frozenPlan,approved:true});await refreshResearch();});
$("cancel-clean").onclick=guard(async()=>{if(model){await api("clean-interrupt",{revision:model.revision.id});await refreshResearch();}});
function fillRuns(select,runs){const old=select.value;select.replaceChildren(control("option","Select…"));select.firstChild.value="";for(const r of runs){const o=control("option",r.state+" · "+r.id.slice(0,12));o.value=r.id;select.append(o);}if([...select.options].some(o=>o.value===old))select.value=old;}
async function refreshResearch(){
  if(!model||cleanPolling)return;cleanPolling=true;const revision=model.revision.id,generation=viewGeneration;
  try{const r=await api("clean-status",{revision});if(!model||model.revision.id!==revision||generation!==viewGeneration)return;
    const job=r.job;$("clean-state").textContent=job?job.state+" · "+job.elapsed+" s · "+job.events+" events"+(job.diagnostic?" · "+job.diagnostic:""):"No clean run";
    const ids=r.runs.map(x=>x.id+":"+x.state).join(",");
    if($("run-evidence").dataset.ids!==ids){fillRuns($("run-evidence"),r.runs);fillRuns($("reference-run"),r.runs);$("run-evidence").dataset.ids=ids;}
    if(job?.run_id&&job.state!=="running"&&lastCleanRun!==job.run_id){lastCleanRun=job.run_id;$("run-evidence").value=job.run_id;await showRun();if(generation===viewGeneration&&job.comparison)$("comparison").textContent=JSON.stringify(job.comparison,null,2);}
  }catch(e){if(generation===viewGeneration)$("clean-state").textContent="Status unavailable: "+e.message;}finally{cleanPolling=false;}
}
async function showRun(){const generation=viewGeneration,id=$("run-evidence").value;if(!id)throw Error("Select run evidence.");const r=await api("run-detail",{run_id:id});
  if(generation!==viewGeneration||$("run-evidence").value!==id)return;
  const el=$("clean-evidence");el.replaceChildren();el.append(control("h3","Clean run "+r.id.slice(0,12)+" · "+r.state));
  const d=document.createElement("details");d.append(control("summary","Immutable run manifest"),control("pre",r.manifest));el.append(d);
  for(const c of r.cells){el.append(control("p","Cell "+c.cell_id+" · "+c.state+" · "+c.output_digest));if(c.html)el.append(frame("<!doctype html><meta charset=utf-8><meta http-equiv='Content-Security-Policy' content=\"default-src 'none'; img-src data:; style-src 'unsafe-inline'\"><style>body{font-family:system-ui}pre{white-space:pre-wrap}img{max-width:100%}td,th{padding:.3rem;border:1px solid #ccc}</style>"+c.html,"output"));}
}
$("show-run").onclick=guard(showRun);
function tolerance(){return {atol:Number($("atol").value),rtol:Number($("rtol").value)};}
$("replay-run").onclick=guard(async()=>{if(!model||dirty||!$("run-evidence").value)throw Error("Select run evidence and save the exact source first.");if(!confirm("Approve a fresh replay of the selected frozen run? Python executes with local user permissions."))return;
  await api("clean-replay",{revision:model.revision.id,run_id:$("run-evidence").value,environment:$("environment").value,approved:true,...tolerance()});await refreshResearch();});
$("compare-runs").onclick=guard(async()=>{const r=await api("run-compare",{reference:$("reference-run").value,candidate:$("run-evidence").value,...tolerance()});$("comparison").textContent=JSON.stringify(r,null,2);});
async function download(format){if(!model)throw Error("Open a notebook first.");const payload={revision:model.revision.id,format,run_id:$("run-evidence").value||null};
  if(format==="bundle"&&!payload.run_id)throw Error("Select run evidence for the bundle.");
  const r=await fetch("/api/download",{method:"POST",headers:{"Content-Type":"application/json","X-Aether-Token":token},body:JSON.stringify(payload)});
  if(!r.ok)throw Error((await r.json()).error);const url=URL.createObjectURL(await r.blob());const a=document.createElement("a");a.href=url;a.download={"ipynb":"notebook.ipynb","py":"notebook.py","html":"aether-report.html","bundle":"aether-evidence.zip"}[format];a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);
}
for(const button of document.querySelectorAll("[data-download]"))button.onclick=guard(()=>download(button.dataset.download));



let draftId=crypto.randomUUID(),journalTimer=null,journalPending=Promise.resolve();
function resetDraft(){clearTimeout(journalTimer);draftId=crypto.randomUUID();$("journal-status").textContent="No unsaved journal";}
function autosaveSchedule(){
  clearTimeout(journalTimer);if(!model||busy)return;
  const payload={revision:model.revision.id,cells:copy(cells),draft_id:draftId};
  journalTimer=setTimeout(()=>{
    journalPending=journalPending.catch(()=>{}).then(async()=>{
      if(draftId!==payload.draft_id||busy)return;
      try{const r=await api("draft-save",payload);$("journal-status").textContent=r.conflict?"Draft journal saved · head conflict":"Draft journal saved";}
      catch(e){$("journal-status").textContent="Draft journal failed: "+e.message;notice(e.message,true);}
    });
  },400);
}
async function refreshHistory(){
  if(!model)return;const notebook=model.notebook_id;
  const [history,drafts]=await Promise.all([api("history",{notebook}),api("draft-list",{notebook})]);
  if(!model||model.notebook_id!==notebook)return;
  const select=$("historical-revision");select.replaceChildren(control("option","Select…"));select.firstChild.value="";
  for(const r of history.revisions.slice().reverse()){const o=control("option",r.created_at+" · "+r.id.slice(0,12));o.value=r.id;select.append(o);}
  const panel=$("drafts");panel.replaceChildren();
  for(const d of drafts.drafts.filter(x=>x.id!==draftId)){
    const row=document.createElement("div");row.className="draft-row";row.append(control("span","Recoverable draft "+d.id.slice(0,8)+" · base "+d.base_revision.slice(0,12)));
    row.append(control("button","Recover draft",guard(async()=>{
      if(!confirm("Recover this journal as a new unsaved editor draft? The saved head remains unchanged."))return;
      clearTimeout(journalTimer);await journalPending;resetDraft();
      const doc=await api("draft-recover",{notebook,draft_id:d.id,new_draft_id:draftId});
      model=doc;cells=copy(doc.cells);selected=cells[0]?.id||null;undoStack=[];redoStack=[];dirty=true;$("dirty").textContent="Recovered unsaved draft";invalidatePlan();render();
      $("journal-status").textContent="Recovered draft · explicit save required";await refreshHistory();
    })));
    row.append(control("button","Discard journal",guard(async()=>{if(confirm("Discard this specific recovery journal? Saved revisions remain.")){await api("draft-discard",{draft_id:d.id,confirmed:true});await refreshHistory();}})));panel.append(row);
  }
}
$("compare-revision").onclick=guard(async()=>{
  const before=$("historical-revision").value;if(!model||!before)throw Error("Select historical revision.");
  const r=await api("revision-diff",{before,after:model.revision.id});const div=$("revision-comparison");div.replaceChildren(control("p",JSON.stringify(r.summary)));
  for(const c of r.cells){const section=document.createElement("section");section.className="diff-row";section.append(control("h3",c.id+" · "+c.changes.join(", ")));
    const columns=document.createElement("div");columns.className="diff-columns";
    for(const [name,value] of [["Before",c.left],["After",c.right]]){const col=document.createElement("div");col.append(control("strong",name),control("pre",value?.source||"(absent)"));if(value?.attempts?.length)col.append(control("pre","Historical attempts: "+JSON.stringify(value.attempts.map(x=>({state:x.state,output_digest:x.output_digest,badge:x.badge})),null,2)));columns.append(col);}
    section.append(columns,control("pre",c.source_diff.truncated?c.source_diff.reason:c.source_diff.unified.join("\n")));div.append(section);}
});
$("restore-revision").onclick=guard(async()=>{
  const rev=$("historical-revision").value;if(!model||!rev)throw Error("Select historical revision.");if(dirty)throw Error("Save or preserve the unsaved draft before restoring.");
  if(!confirm("Restore this historical document as a new descendant? Existing revisions remain."))return;
  await navigate(async()=>{await adopt(await api("revision-restore",{revision:rev,expected_head:model.revision.id,confirmed:true}));notice("Historical content restored as a new revision.");});
});
$("diagnostics").onclick=guard(async()=>{const r=await api("project-diagnostics");$("diagnostic-result").textContent=JSON.stringify(r,null,2);});
$("artifacts").onclick=guard(async()=>{
  const r=await api("artifact-list");const panel=$("artifact-list");panel.replaceChildren(control("p",r.total+" referenced artifacts; showing "+r.artifacts.length));
  for(const a of r.artifacts){const row=document.createElement("div");row.className="draft-row";row.append(control("span",a.sha256+" · "+a.size+" B"),control("button","Download",guard(async()=>{
    const r=await fetch("/api/artifact-download",{method:"POST",headers:{"Content-Type":"application/json","X-Aether-Token":token},body:JSON.stringify({sha256:a.sha256})});
    if(!r.ok)throw Error((await r.json()).error);const url=URL.createObjectURL(await r.blob());const link=document.createElement("a");link.href=url;link.download="artifact-"+a.sha256+".bin";link.click();setTimeout(()=>URL.revokeObjectURL(url),2000);
  })));panel.append(row);}
});



let gallery=[];
function drawGallery(){
  const q=$("gallery-search").value.toLowerCase();const panel=$("gallery-list");panel.replaceChildren();
  const groups=new Map();
  for(const e of gallery){if(q&&!(e.id+" "+e.title+" "+e.domain+" "+e.description).toLowerCase().includes(q))continue;if(!groups.has(e.domain))groups.set(e.domain,[]);groups.get(e.domain).push(e);}
  for(const [domain,items] of groups){const group=document.createElement("details");group.open=!!q||domain==="Foundations";group.append(control("summary",domain+" ("+items.length+")"));
    for(const e of items){const b=control("button",e.id+" · "+e.title,guard(async()=>{
      if(!mayLeave())return;await navigate(async()=>{const r=await api("gallery-open",{id:e.id});await adopt(r.document);
      $("parameters").value=r.parameters_json;$("seed").value=r.seed===null?"":String(r.seed);declared=new Map(r.inputs.map(a=>[keyInput(a),a]));await refreshInputs();invalidatePlan();notice(e.title+" opened inertly. Edit or explicitly approve a run.");});
    }));b.title=e.description;group.append(b);}
    panel.append(group);}
}
$("gallery-search").oninput=drawGallery;
async function initializeGallery(){gallery=(await api("gallery-list")).examples;drawGallery();}
invalidatePlan();guard(initialize)();guard(refreshInputs)();guard(initializeGallery)();setInterval(refreshOutputs,750);setInterval(refreshResearch,1000);
