"use strict";
// Local annotation only: no fetch, SDK, model calls, corrections, or equation rendering.
const data = JSON.parse(document.getElementById("dataset").textContent);
const $ = id => document.getElementById(id);
const now = () => new Date().toISOString();
const storageKey = "quality-calibration/" + data.dataset_id;
const verdictNames = {confirmed_error:"خطای استخراج تأیید شد",false_alarm:"هشدار کاذب",uncertain:"نامطمئن",missed_error:"خطای جاافتاده از ابزار",no_error_found:"در محدودهٔ بررسی خطایی ندیدم"};
function blank() {
  return {schema_version:"quality-gate-labels/1",dataset_id:data.dataset_id,reviewer:"",exported_at:null,history:[],labels:data.cases.map(c=>({case_id:c.id,verdict:null,impact:"unassessed",error_id:"",notes:"",reviewer:"",source_checked:false,independent_source_judgment:false,catalog_checked:false,verified:false,reviewed_at:null}))};
}
function allowed(c) {return c.kind==="warning"?["confirmed_error","false_alarm","uncertain"]:["missed_error","no_error_found","uncertain"];}
function validate(doc) {
  if (!doc || doc.schema_version!=="quality-gate-labels/1" || doc.dataset_id!==data.dataset_id) throw Error("فایل متعلق به این مجموعه نیست.");
  if (!Array.isArray(doc.labels) || doc.labels.length!==data.cases.length || !Array.isArray(doc.history)) throw Error("فهرست برچسب‌ها یا تاریخچه ناقص است.");
  const ids=new Set();
  for (const v of doc.labels) {
    const c=data.cases.find(x=>x.id===v.case_id);
    if (!c || ids.has(v.case_id)) throw Error("شناسهٔ ناشناس یا تکراری.");
    ids.add(v.case_id);
    if (v.verdict!==null && !allowed(c).includes(v.verdict)) throw Error("برچسب با نوع مورد سازگار نیست.");
    if (!["unassessed","critical","major","minor_format","none"].includes(v.impact)) throw Error("اثر خطا نامعتبر است.");
    for(const k of ["verified","source_checked","independent_source_judgment","catalog_checked"]) if(typeof v[k]!=="boolean") throw Error("وضعیت تأیید نامعتبر است.");
    for(const k of ["notes","reviewer","error_id"]) if(typeof v[k]!=="string") throw Error("متن برچسب نامعتبر است.");
    if(v.verified && !(v.reviewer.trim() && v.verdict && v.notes.trim() && v.reviewed_at && v.source_checked && v.independent_source_judgment)) throw Error("تأیید نیازمند نام بازبین، شاهد، بررسی تصویر و ثبت زمان است.");
    if(v.verified && (typeof v.reviewed_at!=="string" || !Number.isFinite(Date.parse(v.reviewed_at)) || !/(Z|[+-]\d\d:\d\d)$/.test(v.reviewed_at))) throw Error("زمان بازبینی باید معتبر و دارای منطقهٔ زمانی باشد.");
    if(v.verified && ["confirmed_error","missed_error"].includes(v.verdict) && (!v.error_id.trim() || ["unassessed","none"].includes(v.impact))) throw Error("برای خطای تأییدشده، شناسهٔ خطا و اثر آن را مشخص کنید.");
    if(v.verified && v.verdict==="missed_error" && !v.catalog_checked) throw Error("برای اعلام خطای جاافتاده، پوشش همهٔ هشدارها را بررسی و تأیید کنید.");
  }
  return doc;
}
let state=blank(), active=data.cases[0].id, storageOK=true;
try {const saved=localStorage.getItem(storageKey);if(saved)state=validate(JSON.parse(saved));}catch(e){storageOK=false;$("message").textContent="ذخیرهٔ محلی در دسترس یا قابل اعتبارسنجی نیست؛ از دانلود فایل استفاده کنید.";}
function persist() {
  try {if(!storageOK)return;localStorage.setItem(storageKey,JSON.stringify(state));}catch(e){storageOK=false;}
  $("storage").textContent=storageOK?"پیش‌نویس در همین مرورگر نگهداری می‌شود؛ برای نسخهٔ مطمئن، فایل برچسب‌ها را دانلود کنید.":"ذخیرهٔ محلی فعال نیست. فایل برچسب‌ها را پیش از بستن صفحه دانلود کنید.";
}
function current(){return data.cases.find(c=>c.id===active);}
function label(){return state.labels.find(v=>v.case_id===active);}
function element(tag,text,className){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(className)n.className=className;return n;}
function textJSON(value){return JSON.stringify(value,null,2);}
function drawList(){
 const f=$("filter").value;
 $("case-list").replaceChildren();
 for(const c of data.cases){
  const v=state.labels.find(x=>x.case_id===c.id);
  if(f!=="all" && !(f==="pending"?!v.verified:c.kind===f))continue;
  const b=element("button",c.id+" · "+c.question+" · "+(v.verified?"تأییدشده":v.verdict?"پیش‌نویس":"بررسی‌نشده"));
  b.type="button";b.dataset.caseId=c.id;b.className=c.id===active?"active":"";b.onclick=()=>{active=c.id;render();};$("case-list").append(b);
 }
 $("progress").textContent=state.labels.filter(v=>v.verified).length+" از "+data.cases.length+" برچسب تأیید شده — هنوز سنجهٔ دقت محاسبه نمی‌شود.";
}
function render(){
 const c=current(),v=label();drawList();
 $("case-title").textContent=c.id+" · "+c.question+" · "+(c.kind==="warning"?"بازبینی هشدار":"جست‌وجوی خطای جاافتاده");
 $("scope").textContent="دامنهٔ قضاوت: "+c.field+" — "+c.record_id;
 $("rule").textContent=c.warning?c.warning.rule+" · "+c.warning.severity+" · "+c.warning.message:"No warning covers this field. Other fields in this record may be flagged.";
 $("rule").className=c.warning?"":"control-note";
 $("images").replaceChildren();
 for(const im of c.images){
  const fig=element("figure"),link=element("a");link.className="image-link";link.href=im.local_path;link.target="_blank";link.rel="noopener";
  const img=element("img");img.src=im.local_path;img.alt=c.question+" — "+im.kind;link.append(img);fig.append(link);
  fig.append(element("figcaption",im.kind+" — برای بزرگ‌نمایی تصویر را باز کنید. SHA256: "+im.sha256));$("images").append(fig);
 }
 $("fields").replaceChildren();
 const entries=[...c.evidence.fields,...(c.evidence.unassigned_math||[]),...(c.evidence.tables||[])];
 const focused=entries.filter(x=>x.path===c.field);
 const ordered=[...focused,...entries.filter(x=>x.path!==c.field)];
 if(!focused.length)$("fields").append(element("p","این هشدار به کل رکورد یا ساختار مربوط است؛ همهٔ فیلدها در پایین آمده‌اند."));
 for(const x of ordered){
  const box=element("div",undefined,x.path===c.field?"field-focus":"");
  box.append(element("p",x.path+(x.slot?" · option "+x.slot:""),"field-label"));
  box.append(element("pre",textJSON(x.rows!==undefined?x.rows:x.text??null)));
  for(const fm of x.formulae||[]){box.append(element("p",fm.path,"field-label"));box.append(element("pre",textJSON(fm.text)));}
  $("fields").append(box);
 }
 $("provenance").textContent=textJSON({warning:c.warning,source:c.source,affected_field:c.field,field_sources:entries.map(x=>({path:x.path,source:x.source})),other_record_warning_ids:c.other_record_warning_ids||[],images:c.images});
 $("catalog").textContent=textJSON(data.warning_catalog);
 $("verdict").replaceChildren(element("option","انتخاب کنید"));$("verdict").firstChild.value="";
 for(const code of allowed(c)){const o=element("option",verdictNames[code]);o.value=code;$("verdict").append(o);}
 $("verdict").value=v.verdict||"";$("impact").value=v.impact;$("error-id").value=v.error_id;$("notes").value=v.notes;
 $("source-checked").checked=v.source_checked;$("independent").checked=v.independent_source_judgment;$("catalog-checked").checked=v.catalog_checked;$("verified").checked=v.verified;
 $("review-state").textContent=v.verified?"تأیید شده توسط "+v.reviewer+" — "+v.reviewed_at:"پیش‌نویس؛ برای سنجه‌های دقت قابل استفاده نیست.";
}
function capture(verified){
 return {case_id:active,verdict:$("verdict").value||null,impact:$("impact").value,error_id:$("error-id").value,notes:$("notes").value,reviewer:$("reviewer").value,source_checked:$("source-checked").checked,independent_source_judgment:$("independent").checked,catalog_checked:$("catalog-checked").checked,verified,reviewed_at:verified?now():null};
}
function commit(v,action){
 const i=state.labels.findIndex(x=>x.case_id===active);
 if(JSON.stringify(state.labels[i])!==JSON.stringify(v))state.history.push({at:now(),action,case_id:active,previous:state.labels[i],next:v});
 state.labels[i]=v;state.reviewer=$("reviewer").value;persist();drawList();
}
function draft(){commit(capture(false),"draft_edit");$("verified").checked=false;$("review-state").textContent="تغییرات به‌صورت پیش‌نویس ذخیره شد؛ تأیید قبلی در تاریخچه باقی است.";}
for(const id of ["verdict","impact","error-id","notes","source-checked","independent","catalog-checked"])$(id).addEventListener("input",draft);
$("reviewer").value=state.reviewer;
$("reviewer").addEventListener("input",()=>{state.reviewer=$("reviewer").value;persist();});
$("filter").onchange=drawList;
$("review-form").onsubmit=e=>{e.preventDefault();try{const v=capture($("verified").checked),proposed=structuredClone(state);proposed.labels[proposed.labels.findIndex(x=>x.case_id===active)]=v;validate(proposed);commit(v,"review_save");$("message").textContent=v.verified?"برچسب انسانی ثبت شد. برای نگهداری، فایل را دانلود کنید.":"پیش‌نویس ثبت شد.";render();}catch(e){$("message").textContent=e.message;}};
$("export").onclick=()=>{try{const doc=validate(structuredClone(state));doc.exported_at=now();const a=element("a");a.href=URL.createObjectURL(new Blob([textJSON(doc)+"\n"],{type:"application/json"}));a.download="quality-gate-labels-"+doc.exported_at.replace(/[:.]/g,"-")+".json";document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),1000);$("message").textContent="فایل خروجی ساخته شد؛ داده‌های اصلی تغییر نکردند.";}catch(e){$("message").textContent=e.message;}};
$("import").onchange=async e=>{try{const f=e.target.files[0];if(!f)return;if(f.size>10000000)throw Error("فایل بیش از حد بزرگ است.");const imported=validate(JSON.parse(await f.text()));const backup={at:now(),action:"import_previous_session",previous_session:structuredClone(state)};state=imported;state.history.push(backup);$("reviewer").value=state.reviewer;persist();render();$("message").textContent="برچسب‌ها بارگذاری شدند؛ وضعیت قبلی در تاریخچهٔ خروجی حفظ شد.";}catch(e){$("message").textContent=e.message;}finally{e.target.value="";}};
persist();render();
