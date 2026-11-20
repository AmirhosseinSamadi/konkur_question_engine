"use strict";
// The unchanged legacy label helpers define data, $, now, blank(), allowed(), validate().
const SP=window.ScientificPreview;
const metaKey="quality-calibration/ui/"+data.dataset_id;
let state=blank(),active=data.cases[0].id,storageOK=true,recovery=null,revision=0,exportedRevision=0;
let zoom=100,pendingVerification=false;
const el=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;};
const messages={
 INTERNAL_REPRESENTATION_CONFLICT:["دو خوانش ناسازگار ثبت شده‌اند","متن اصلی و فیلد فرمول با هم تفاوت دارند. هر دو را با تصویر مقایسه کنید؛ هیچ‌کدام خوانش صحیح فرض نشده است."],
 CONTROL_CHARACTER_TEXT:["متن ذخیره‌شده کاراکتر خراب دارد","بخشی از فرمان‌های فرمول ممکن است هنگام ذخیرهٔ JSON به کاراکتر کنترلی تبدیل شده باشد. متن بازسازی یا اصلاح نشده است."],
 SOURCE_BOX_DISAGREEMENT:["محدوده‌های منبع با هم اختلاف دارند","دو خروجی برای این گزینه محدوده‌های متفاوتی ثبت کرده‌اند. جایگاه گزینه را از تصویر بررسی کنید."],
 REPETITIVE_MATH_SEQUENCE:["تکرار غیرعادی در فرمول","یک دنبالهٔ کوتاه بارها تکرار شده است. بررسی کنید که این تکرار واقعاً در تصویر وجود دارد یا خطای استخراج است."],
 PEER_VISUAL_COVERAGE:["پوشش تصویر بین خروجی‌ها متفاوت است","خروجی دیگری دارایی تصویری دارد که در این خروجی پیوند نخورده است. این اختلاف به‌تنهایی اثبات حذف شکل نیست."],
 OPTION_MARKER_INSIDE_MATH:["شمارهٔ گزینه داخل فرمول آمده است","علامت یا شمارهٔ گزینه همراه عبارت ریاضی ثبت شده است. ساختار و معنی را از روی تصویر بررسی کنید."],
 MATH_OUTSIDE_DELIMITERS:["فرمول بدون جداکنندهٔ نمایشی","این یک هشدار قالب‌بندی است. پیش‌نمایش، همان عبارت ثبت‌شده را نمایش می‌دهد و صحت علمی را تأیید نمی‌کند."],
 COMMAND_OUTSIDE_PROFILE:["فرمان خارج از محدودهٔ ابزار قبلی","فرمان ثبت‌شده در فهرست محدود ابزار نیست. این امر الزاماً خطای علمی نیست؛ اگر نمایش ممکن نباشد، متن خام نشان داده می‌شود."],
 EMPTY_FIELD:["فیلد متن خالی است","بررسی کنید متن لازم یا تصویر مرتبط در خروجی وجود دارد یا فقط به فیلد هدف متصل نشده است."],
 MISSING_OPTION:["برخی فیلدهای گزینه ثبت نشده‌اند","گزینه‌های موجود عیناً نمایش داده می‌شوند؛ هیچ متن یا گزینهٔ مفقودی ساخته نشده است."],
 UNMAPPED_CONTENT:["انتساب محتوا مشخص نیست","بخش‌هایی از OCR هنوز به صورت سؤال یا گزینه‌ها وصل نشده‌اند. متن بدون انتساب جدا نمایش داده می‌شود؛ ترتیب حدس زده نشده است."]
};
try{
 const saved=localStorage.getItem(storageKey);
 if(saved){state=validate(JSON.parse(saved));revision=1;}
 const meta=JSON.parse(localStorage.getItem(metaKey)||"null");
 if(meta){revision=meta.revision;exportedRevision=meta.exportedRevision;if(data.cases.some(c=>c.id===meta.active))active=meta.active;}
}catch(e){storageOK=false;try{recovery=localStorage.getItem(storageKey);}catch(_){/* unavailable */}$("message").textContent="نسخهٔ محلی قبلی قابل بارگذاری نیست؛ پاک یا جایگزین نشد. فایل قبلی را وارد کنید یا نسخهٔ محلی را دریافت کنید.";}
function current(){return data.cases.find(c=>c.id===active);}
function label(){return state.labels.find(v=>v.case_id===active);}
function dirty(){return revision>exportedRevision;}
function updateSaveStatus(){
 $("save-status").textContent=pendingVerification?"کنترل تأیید هنوز با دکمهٔ ثبت اعمال نشده است":dirty()?"تغییرات هنوز در فایل خروجی دریافت نشده‌اند":"نسخهٔ فایل با تغییرات فعلی هماهنگ است";
 $("save-status").className=dirty()||pendingVerification?"needs-backup":"backed-up";
 $("storage").textContent=storageOK?"ذخیرهٔ خودکار در همین مرورگر فعال است":"ذخیرهٔ محلی فعال نیست؛ قبل از خروج فایل را دریافت کنید";
 $("recover").hidden=!recovery;
}
function persist(){
 if(storageOK){try{localStorage.setItem(storageKey,JSON.stringify(state));localStorage.setItem(metaKey,JSON.stringify({revision,exportedRevision,active}));}catch(e){storageOK=false;}}
 updateSaveStatus();
}
function changed(){revision++;persist();}
function filtered(){const f=$("filter").value;return data.cases.filter(c=>f==="all"||(f==="pending"?!state.labels.find(v=>v.case_id===c.id).verified:c.kind===f));}
function drawList(){
 const count=state.labels.filter(v=>v.verified).length;
 $("progress").textContent=count+" / "+data.cases.length;$("completion").value=count;$("completion").max=data.cases.length;
 $("completion-state").textContent=count===data.cases.length?"بازبینی همهٔ نمونه‌ها ثبت شده است؛ این وضعیت تأیید علمی کل داده‌ها نیست.":"هنوز "+(data.cases.length-count)+" برچسب نیازمند تأیید است.";
 $("case-list").replaceChildren();
 for(const c of filtered()){
  const v=state.labels.find(x=>x.case_id===c.id),b=el("button",undefined,c.id===active?"active":"");b.type="button";b.dataset.caseId=c.id;
  b.append(el("span",c.id+" · "+c.question.replace("1405:q","سؤال "),"case-name"));b.append(el("small",v.verified?"تأییدشده":v.verdict?"پیش‌نویس":"بررسی‌نشده"));
  b.setAttribute("aria-current",String(c.id===active));b.onclick=()=>go(c.id);$("case-list").append(b);
 }
}
function go(id){if(pendingVerification)$("message").textContent="تأیید تیک‌خورده ثبت نشده بود؛ تصمیم و یادداشت به‌صورت پیش‌نویس حفظ شدند.";active=id;persist();render();}
function navigate(step){
 const list=filtered(),i=list.findIndex(c=>c.id===active);
 if(i>=0){const c=list[i+step];if(c)go(c.id);return;}
 const position=data.cases.findIndex(c=>c.id===active);
 const candidates=step>0?list:[...list].reverse();
 const c=candidates.find(x=>step>0?data.cases.indexOf(x)>position:data.cases.indexOf(x)<position);
 if(c)go(c.id);
}
function isTarget(path){const f=current().field;return f!=="/"&&(path===f||path.startsWith(f+"/")||f.startsWith(path+"/"));}
function mark(node,path){if(isTarget(path)){node.classList.add("is-target");node.append(el("span","بخش مورد بررسی","target-tag"));}}
function assetImages(field,card){
 const role=field.role==="option"?"option:"+field.slot:"statement";
 for(const asset of current().evidence.assets||[]){
  if(asset.role!==role)continue;
  const im=current().images.find(x=>x.sha256===asset.sha256);if(!im)continue;
  const fig=el("figure",undefined,"content-asset"),img=el("img");img.src=im.local_path;img.alt="تصویر ثبت‌شده برای "+(field.slot?"گزینهٔ "+field.slot:"صورت سؤال");fig.append(img,el("figcaption","تصویر منتسب به این بخش؛ جایگاه آن نیز نیازمند بررسی است."));card.append(fig);
 }
}
function fieldCard(field,title){
 const card=el("section",undefined,"content-card"),heading=el("h4",title);card.append(heading);mark(card,field.path);
 card.append(SP.render(field.text));assetImages(field,card);
 let duplicates=0;
 for(const formula of field.formulae||[]){
  if(SP.duplicate(field.text,formula.text)){duplicates++;continue;}
  const details=el("details",undefined,"alternative"),summary=el("summary","نمایش دیگرِ ثبت‌شده برای این بخش — خوانش صحیح فرض نشده است");details.append(summary);
  details.open=(current().warning?.rule==="INTERNAL_REPRESENTATION_CONFLICT"&&isTarget(field.path))||isTarget(formula.path);
  mark(details,formula.path);
  if(current().warning?.rule==="INTERNAL_REPRESENTATION_CONFLICT"&&isTarget(field.path)){details.classList.add("is-target");details.append(el("span","خوانش دیگر برای مقایسه","target-tag"));}
  details.append(SP.render(formula.text,{mathOnly:true}));card.append(details);
 }
 if(duplicates)card.dataset.duplicatesSuppressed=String(duplicates);
 return card;
}
function renderPreview(){
 const c=current(),r=c.evidence,container=$("question-preview");container.replaceChildren();
 const statements=r.fields.filter(f=>f.role==="statement");
 if(statements.length)for(const f of statements)container.append(fieldCard(f,"صورت سؤال"));
 else container.append(fieldCard({path:"/statement",text:null,role:"statement"},"صورت سؤال"));
 for(const table of r.tables||[]){
  const card=el("section",undefined,"content-card table-card");card.append(el("h4","جدول ثبت‌شده"));mark(card,table.path);
  const scroll=el("div",undefined,"table-scroll"),t=el("table"),body=el("tbody");
  for(const row of table.rows){const tr=el("tr");for(const value of row){const td=el("td");td.append(SP.render(typeof value==="string"?value:JSON.stringify(value)));tr.append(td);}body.append(tr);}t.append(body);scroll.append(t);card.append(scroll);container.append(card);
 }
 for(const math of r.unassigned_math||[]){
  const details=el("details",undefined,"content-card alternative");details.open=isTarget(math.path);details.append(el("summary","فرمول بدون انتساب قطعی به صورت سؤال یا گزینه"));mark(details,math.path);details.append(SP.render(math.text,{mathOnly:true}));container.append(details);
 }
 const opts=el("div",undefined,"options-list");
 for(let slot=1;slot<=4;slot++){
  const fields=r.fields.filter(f=>f.role==="option"&&f.slot===slot);
  const card=el("div",undefined,"option-slot");card.dataset.slot=String(slot);card.append(el("span",String(slot),"option-number"));
  if(fields.length)for(const f of fields)card.append(fieldCard(f,"گزینهٔ "+slot));
  else {card.classList.add("missing-option");card.append(el("p","گزینهٔ "+slot+": فیلدی در این خروجی ثبت نشده است."));}
  opts.append(card);
 }container.append(opts);
 const raw=r.fields.filter(f=>f.role==="unassigned");
 if(raw.length){const d=el("details",undefined,"content-card alternative");d.open=c.warning?.rule==="UNMAPPED_CONTENT";d.append(el("summary","متن OCR بدون انتساب — ترتیب و جایگاه حدس زده نشده است"));for(const f of raw){const row=el("div",undefined,"unassigned-fragment");mark(row,f.path);row.append(SP.render(f.text));d.append(row);}container.append(d);}
}
function setZoom(value){zoom=Math.max(50,Math.min(300,value));$("zoom").value=zoom;$("zoom-value").textContent=zoom+"٪";$("source-image").style.width=zoom+"%";}
function setSource(index){
 const c=current(),originals=c.images.filter(x=>!x.kind.startsWith("extracted content asset"));const im=originals[index]||originals[0];if(!im)return;
 $("source-image").src=im.local_path;$("source-image").alt="منبع اصلی "+c.question;$("original-link").href=im.local_path;
 $("image-caption").textContent="صفحهٔ "+c.source.page+" · این تصویر بدون تغییر از منبع کپی شده است. برای جابه‌جایی در بزرگ‌نمایی، تصویر را بکشید.";setZoom(100);
}
function renderSource(){
 const c=current(),originals=c.images.filter(x=>!x.kind.startsWith("extracted content asset"));$("source-choice").replaceChildren();
 originals.forEach((im,i)=>{const o=el("option",i===0?"نمای منبع اصلی":"نمای ثبت‌شدهٔ دیگر "+i);o.value=i;$("source-choice").append(o);});
 const field=c.evidence.fields.find(f=>isTarget(f.path));const index=Math.max(0,originals.findIndex(im=>im.original_path===field?.source?.image_path));$("source-choice").value=index;setSource(index);
}
function drawDecisions(){
 const v=label();$("decision-buttons").replaceChildren();$("verdict").replaceChildren();
 const empty=el("option","");empty.value="";$("verdict").append(empty);
 allowed(current()).forEach((code,i)=>{
  const o=el("option",verdictNames[code]);o.value=code;$("verdict").append(o);
  const l=el("label",undefined,"decision-choice "+code),input=el("input");input.type="radio";input.name="verdict";input.value=code;input.checked=v.verdict===code;input.onchange=()=>{$("verdict").value=code;draft();};l.append(input,el("span",verdictNames[code]),el("kbd",String(i+1)));$("decision-buttons").append(l);
 });$("verdict").value=v.verdict||"";
}
function render(){
 pendingVerification=false;
 const c=current(),v=label();drawList();
 $("case-title").textContent="نمونهٔ "+c.id+" · "+c.question.replace("1405:q","سؤال ");
 $("scope").textContent=c.kind==="warning"?"بررسی هشدار در بخش مشخص‌شده":"جست‌وجوی خطای جاافتاده در بخش مشخص‌شده؛ سایر بخش‌ها ممکن است هشدار داشته باشند.";
 const info=c.warning?messages[c.warning.rule]||["این بخش نیازمند بررسی است",c.warning.message]:["این فیلد هشدار ندارد","نبود هشدار، گواه صحت نیست. فقط بخش مشخص‌شده را با تصویر مقایسه کنید."];
 $("warning-title").textContent=info[0];$("warning-description").textContent=info[1];$("warning-card").className=c.warning?"warning-card":"control-card";
 const i=data.cases.findIndex(x=>x.id===active);$("position").textContent=(i+1)+" از "+data.cases.length;
 renderSource();renderPreview();drawDecisions();
 for(const [id,key] of [["impact","impact"],["error-id","error_id"],["notes","notes"]])$(id).value=v[key];
 for(const [id,key] of [["source-checked","source_checked"],["independent","independent_source_judgment"],["catalog-checked","catalog_checked"],["verified","verified"]])$(id).checked=v[key];
 $("catalog-check-label").hidden=c.kind!=="unflagged_field";
 $("review-state").textContent=v.verified?"تأییدشده توسط "+v.reviewer+" · "+v.reviewed_at:"پیش‌نویس؛ تأیید انسانی ثبت نشده است";
 $("raw-details").textContent=JSON.stringify(c,null,2);$("catalog").textContent=JSON.stringify(data.warning_catalog,null,2);
 updateSaveStatus();
}
function capture(verified){return {...label(),case_id:active,verdict:$("verdict").value||null,impact:$("impact").value,error_id:$("error-id").value,notes:$("notes").value,reviewer:$("reviewer").value,source_checked:$("source-checked").checked,independent_source_judgment:$("independent").checked,catalog_checked:$("catalog-checked").checked,verified,reviewed_at:verified?now():null};}
function commit(v,action){
 const i=state.labels.findIndex(x=>x.case_id===active);
 if(JSON.stringify(state.labels[i])!==JSON.stringify(v)){state.history.push({at:now(),action,case_id:active,previous:state.labels[i],next:v});state.labels[i]=v;changed();}
 state.reviewer=$("reviewer").value;persist();drawList();
}
function draft(){pendingVerification=false;commit(capture(false),"draft_edit");$("verified").checked=false;$("review-state").textContent="پیش‌نویس خودکار ذخیره شد؛ تأیید قبلی در تاریخچه باقی است.";}
function download(doc,name){const a=el("a");a.href=URL.createObjectURL(new Blob([typeof doc==="string"?doc:JSON.stringify(doc,null,2)+"\n"],{type:"application/json"}));a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),1000);}
function exportFile(){try{const doc=validate(structuredClone(state));doc.exported_at=now();download(doc,"quality-gate-labels-"+doc.exported_at.replace(/[:.]/g,"-")+".json");exportedRevision=revision;persist();$("message").textContent="فایل برچسب‌ها برای دریافت آماده شد؛ ذخیره شدن آن را در پوشهٔ دانلود بررسی کنید.";}catch(e){$("message").textContent=e.message;}}
$("reviewer").value=state.reviewer;
$("reviewer").addEventListener("input",()=>{state.reviewer=$("reviewer").value;changed();});
for(const id of ["impact","error-id","notes","source-checked","independent","catalog-checked"])$(id).addEventListener("input",draft);
$("verified").addEventListener("change",()=>{if(!$("verified").checked&&label().verified)draft();pendingVerification=$("verified").checked!==label().verified;updateSaveStatus();$("review-state").textContent="کنترل تأیید فقط با زدن دکمهٔ ثبت اعمال می‌شود.";});
$("review-form").onsubmit=e=>{e.preventDefault();try{const v=capture($("verified").checked);if(!v.verdict)throw Error("ابتدا نتیجهٔ بازبینی را انتخاب کنید.");const proposed=structuredClone(state);proposed.labels[proposed.labels.findIndex(x=>x.case_id===active)]=v;validate(proposed);commit(v,"review_save");$("message").textContent=v.verified?"بازبینی این مورد تأیید و ثبت شد.":"پیش‌نویس ثبت شد؛ این مورد هنوز تأیید نشده است.";if(e.submitter?.id==="save-next")navigate(1);else render();}catch(e){$("message").textContent=e.message;}};
$("filter").onchange=drawList;$("previous").onclick=()=>navigate(-1);$("next").onclick=()=>navigate(1);
$("source-choice").onchange=()=>setSource(Number($("source-choice").value));$("zoom").oninput=()=>setZoom(Number($("zoom").value));$("zoom-out").onclick=()=>setZoom(zoom-20);$("zoom-in").onclick=()=>setZoom(zoom+20);$("zoom-reset").onclick=()=>setZoom(100);
let drag=null;const viewport=$("image-viewport");viewport.addEventListener("pointerdown",e=>{if(zoom<=100||e.pointerType==="touch")return;drag={x:e.clientX,y:e.clientY,left:viewport.scrollLeft,top:viewport.scrollTop};viewport.setPointerCapture(e.pointerId);});viewport.addEventListener("pointermove",e=>{if(drag){viewport.scrollLeft=drag.left-(e.clientX-drag.x);viewport.scrollTop=drag.top-(e.clientY-drag.y);}});viewport.addEventListener("pointerup",()=>{drag=null;});viewport.addEventListener("pointercancel",()=>{drag=null;});
$("export").onclick=exportFile;$("recover").onclick=()=>download(recovery,"previous-local-labels-recovery.json");
$("import").onchange=async e=>{try{const f=e.target.files[0];if(!f)return;if(f.size>10000000)throw Error("فایل بیش از حد بزرگ است.");const imported=validate(JSON.parse(await f.text()));const backup={at:now(),action:"import_previous_session",previous_session:structuredClone(state)};state=imported;state.history.push(backup);$("reviewer").value=state.reviewer;changed();render();$("message").textContent="برچسب‌ها با همان قالب قبلی بارگذاری شدند؛ وضعیت قبلی در تاریخچه حفظ شد.";}catch(e){$("message").textContent=e.message;}finally{e.target.value="";}};
document.addEventListener("keydown",e=>{
 if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="s"){e.preventDefault();exportFile();return;}
 if((e.ctrlKey||e.metaKey)&&e.key==="Enter"){e.preventDefault();$("review-form").requestSubmit();return;}
 if(e.altKey&&e.key==="ArrowLeft"){e.preventDefault();navigate(1);return;}if(e.altKey&&e.key==="ArrowRight"){e.preventDefault();navigate(-1);return;}
 const typing=e.target.closest("input,textarea,select,[contenteditable=true]");if(typing)return;
 if(!e.ctrlKey&&!e.metaKey&&!e.altKey&&/^[123]$/.test(e.key)){const code=allowed(current())[Number(e.key)-1];if(code){$("verdict").value=code;draft();drawDecisions();}}
});
window.addEventListener("beforeunload",e=>{if(dirty()||pendingVerification){e.preventDefault();e.returnValue="";}});
persist();render();
