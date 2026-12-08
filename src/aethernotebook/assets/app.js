"use strict";
const $=id=>document.getElementById(id);
let token=location.hash.slice(1)||sessionStorage.getItem("aether-capability")||"";
if(location.hash){sessionStorage.setItem("aether-capability",token);history.replaceState(null,"",location.pathname);}
let model=null, cells=[], selected=null, undoStack=[], redoStack=[], dirty=false, busy=false, searchOffset=0;
const copy=x=>JSON.parse(JSON.stringify(x));
function notice(message,error=false){$("notice").textContent=String(message);$("notice").classList.toggle("error-notice",error);}
async function api(action,payload={}){
  const r=await fetch("/api/"+action,{method:"POST",headers:{"Content-Type":"application/json","X-Aether-Token":token},body:JSON.stringify(payload)});
  const data=await r.json();if(!r.ok)throw Error(data.error||"Local request failed");return data;
}
function control(tag,text,fn){const el=document.createElement(tag);el.textContent=text;if(fn)el.addEventListener("click",fn);return el;}
function guard(fn){return async (...args)=>{try{await fn(...args);}catch(e){notice(e.message,true);}};}
function mark(){dirty=true;$("dirty").textContent="Unsaved draft";updateButtons();if(typeof autosaveSchedule==="function")autosaveSchedule();}
function remember(){undoStack.push(copy(cells));if(undoStack.length>24)undoStack.shift();while(undoStack.length>1&&JSON.stringify(undoStack).length>4*1024*1024)undoStack.shift();redoStack=[];}
function updateButtons(){for(const id of ["save","insert","insert-md","insert-raw","next-match"])$(id).disabled=!model||busy;$("undo").disabled=!model||!undoStack.length;$("redo").disabled=!model||!redoStack.length;}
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
  if(typeof refreshOutputs==="function")refreshOutputs();
}
async function refreshList(){const list=await api("list");$("documents").replaceChildren(control("option","Select…"));$("documents").firstChild.value="";for(const n of list.notebooks){const opt=control("option",n.id.slice(0,20));opt.value=n.revision;opt.selected=model&&n.id===model.notebook_id;$("documents").append(opt);}}
async function adopt(doc){model=doc;cells=copy(doc.cells);selected=cells[0]?.id||null;dirty=false;undoStack=[];redoStack=[];$("dirty").textContent="Saved";render();await refreshList();if(typeof onAdopt==="function")await onAdopt();}
function mayLeave(){return !dirty||confirm("Leave unsaved draft? Saved revision remains unchanged.");}
async function save(){if(!model)return;busy=true;updateButtons();const snapshot=copy(cells);try{const doc=await api("save",{revision:model.revision.id,cells:snapshot});if(JSON.stringify(snapshot)!==JSON.stringify(cells)){model=doc;mark();notice("Revision saved; newer draft changes remain.");}else{await adopt(doc);notice("Revision saved.");}}finally{busy=false;updateButtons();}}
function insert(kind){if(!model)return;change(()=>{const c={id:crypto.randomUUID(),kind,source:""};const i=cells.findIndex(x=>x.id===selected);cells.splice(i<0?cells.length:i+1,0,c);selected=c.id;});document.querySelector(".cell.selected textarea")?.focus();}
$("new").onclick=guard(async()=>{if(mayLeave())await adopt(await api("new"));});
$("documents").onchange=guard(async()=>{if($("documents").value&&mayLeave())await adopt(await api("open",{revision:$("documents").value}));});
$("import").onchange=guard(async()=>{const f=$("import").files[0];if(!f||!mayLeave())return;if(f.size>16*1024*1024)throw Error("Notebook exceeds import limit");const b=new Uint8Array(await f.arrayBuffer());let s="";for(let i=0;i<b.length;i+=8192)s+=String.fromCharCode(...b.subarray(i,i+8192));await adopt(await api("import",{data:btoa(s)}));$("import").value="";});
$("save").onclick=guard(save);$("insert").onclick=()=>insert("code");$("insert-md").onclick=()=>insert("markdown");$("insert-raw").onclick=()=>insert("raw");
$("undo").onclick=()=>{if(undoStack.length){redoStack.push(copy(cells));cells=undoStack.pop();mark();render();}};
$("redo").onclick=()=>{if(redoStack.length){undoStack.push(copy(cells));cells=redoStack.pop();mark();render();}};
$("next-match").onclick=()=>{const q=$("search").value;if(!q)return;const hits=[];cells.forEach(c=>{let start=0;while(start<c.source.length){const i=c.source.indexOf(q,start);if(i<0)break;hits.push([c.id,i]);start=i+q.length;}});if(!hits.length){notice("No matches");return;}const [id,i]=hits[searchOffset++%hits.length];choose(id);const a=document.querySelector('[data-id="'+id+'"] textarea');a.hidden=false;a.focus();a.setSelectionRange(i,i+q.length);notice("Match "+((searchOffset-1)%hits.length+1)+" of "+hits.length);};
$("search").oninput=()=>searchOffset=0;
document.addEventListener("keydown",e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="s"){e.preventDefault();guard(save)();}if((e.ctrlKey||e.metaKey)&&e.key==="Enter"&&typeof runSelected==="function"){e.preventDefault();guard(runSelected)();}});
window.addEventListener("beforeunload",e=>{if(dirty){e.preventDefault();e.returnValue="";}});
updateButtons();guard(refreshList)();
