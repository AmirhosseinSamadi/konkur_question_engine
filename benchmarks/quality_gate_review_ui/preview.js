"use strict";
window.ScientificPreview = (() => {
  const FA = /[\u0600-\u06ff]/;
  const LETTER = /[\u0621-\u063a\u0641-\u064a\u067e\u0686\u0698\u06af\u06a9\u06cc]/;
  const CONTROLS = /[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]|\r(?!\n)/;
  const UNSAFE = /\\(?:require|href|url|html\w*|class|style|cssId|input|include|def|gdef|edef|newcommand|renewcommand|let)\b/;
  const el = (tag, text, cls) => {const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;};
  const unwrap = s => {s=s.trim();for(const [a,b] of [["\\[","\\]"],["\\(","\\)"],["$$","$$"],["$","$"]])if(s.startsWith(a)&&s.endsWith(b))return s.slice(a.length,-b.length);return s;};
  const mathSignal = s => /\\[A-Za-z]+|[_^=<>∫∑∞≤≥]/.test(s);

  function plainParts(text) {
    const parts=[];let plain="";
    const flush=()=>{if(plain){parts.push({kind:"text",text:plain});plain="";}};
    for(let i=0;i<text.length;){
      if(!/[A-Za-z0-9\u0660-\u0669\u06f0-\u06f9\\[({∫∑∞]/.test(text[i])){plain+=text[i++];continue;}
      let j=i,depth=0;
      while(j<text.length){
        const ch=text[j];
        if(ch==="{")depth++;
        else if(ch==="}")depth=Math.max(0,depth-1);
        if(depth>0 || /[A-Za-z0-9\u0660-\u0669\u06f0-\u06f9\s\\{}()[\]+\-−=<>^_*/|.,:!%;πρλ∞∫∑→×≤≥]/.test(ch)){j++;}else break;
      }
      const run=text.slice(i,j);
      if(run && mathSignal(run)) {flush();parts.push({kind:"math",text:run,display:false,explicit:false});i=j;}
      else if(run && /[A-Za-z]/.test(run)){flush();parts.push({kind:"latin",text:run});i=j;}
      else {plain+=text[i++];}
    }
    flush();return parts;
  }
  function parts(text, mathOnly=false) {
    if(typeof text!=="string")return [];
    if(mathOnly)return [{kind:"math",text:unwrap(text),raw:text,display:true,explicit:true}];
    if(CONTROLS.test(text))return [{kind:"invalid",text,reason:"متن ذخیره‌شده کاراکتر کنترلی دارد؛ فرمان یا نماد آن بازسازی نشد."}];
    const result=[];const re=/\\\(|\\\[|\$\$|\$/g;let start=0,m;
    while((m=re.exec(text))){
      result.push(...plainParts(text.slice(start,m.index)));
      const close={"\\(":"\\)","\\[":"\\]","$$":"$$","$":"$"}[m[0]];
      const end=text.indexOf(close,re.lastIndex);
      if(end<0){result.push({kind:"invalid",text:text.slice(m.index),reason:"جداکنندهٔ فرمول بسته نشده است؛ متن خام حفظ شد."});return result;}
      const raw=text.slice(m.index,end+close.length);
      result.push({kind:"math",text:text.slice(re.lastIndex,end),raw,display:m[0]==="\\["||m[0]==="$$",explicit:true});
      start=end+close.length;re.lastIndex=start;
    }
    result.push(...plainParts(text.slice(start)));return result;
  }
  function fallback(node, raw, reason) {
    node.classList.add("render-fallback");node.replaceChildren(el("span","نمایش فرمول ممکن نیست: "+reason,"render-warning"));
    const pre=el("pre",JSON.stringify(raw),"raw-expression");pre.dir="ltr";node.append(pre);node.dataset.renderError=reason;
  }
  let serial=Promise.resolve();
  function math(node, source, display) {
    node.className="math-expression"+(display?" display-math":"");node.dir="ltr";node.dataset.originalLatex=source;
    node.textContent=source;
    serial=serial.then(async()=>{
      if(!node.isConnected)return;
      if(CONTROLS.test(source)){fallback(node,source,"کاراکتر کنترلی در دادهٔ اصلی");return;}
      if(UNSAFE.test(source)){fallback(node,source,"دستور خارج از محدودهٔ نمایش ایمن");return;}
      if(source.length>8000){fallback(node,source,"فرمول برای پیش‌نمایش بسیار طولانی است");return;}
      try{
        if(!window.MathJax?.startup?.promise)throw Error("بارگذاری نشدن نمایشگر محلی");
        await MathJax.startup.promise;
        if(!document.getElementById("MJX-SVG-styles")&&MathJax.svgStylesheet){document.head.append(MathJax.svgStylesheet());}
        // A fresh TeX conversion, never normalization, symbol substitution or global typesetting.
        const svg=await MathJax.tex2svgPromise(source,{display});
        if(svg.querySelector('[data-mml-node="merror"],mjx-merror'))throw Error("دستور یا ساختار LaTeX نامعتبر");
        // Native SVG text shapes Persian labels; only direction/anchor changes, never text.
        for(const text of svg.querySelectorAll('[data-mml-node="mtext"] text')){
          if(LETTER.test(text.textContent)){text.setAttribute("direction","rtl");text.setAttribute("unicode-bidi","plaintext");text.setAttribute("text-anchor","end");}
        }
        if(node.isConnected)node.replaceChildren(svg);
      }catch(e){if(node.isConnected)fallback(node,source,"LaTeX قابل پردازش نیست؛ متن اصلی را ببینید.");}
    });
  }
  function render(text, {mathOnly=false}={}) {
    const node=el("div",undefined,"readable-text");node.dir=LETTER.test(text||"")?"rtl":"ltr";
    if(text===null || text===undefined || text===""){node.append(el("span","در خروجی، متنی برای این بخش ثبت نشده است.","missing-content"));return node;}
    for(const p of parts(text,mathOnly)){
      if(p.kind==="invalid"){const n=el("div");fallback(n,p.text,p.reason);node.append(n);}
      else if(p.kind==="math"){const n=el(p.display?"div":"span");node.append(n);math(n,p.text,p.display);}
      else if(p.kind==="latin"){const n=el("bdi",p.text,"latin-run");n.dir="ltr";node.append(n);}
      else node.append(document.createTextNode(p.text));
    }
    return node;
  }
  function duplicate(primary, alternative) {
    if(typeof primary!=="string"||typeof alternative!=="string")return false;
    const alt=unwrap(alternative);
    return primary.trim()===alt || parts(primary).some(p=>p.kind==="math"&&p.text.trim()===alt.trim());
  }
  return {render,parts,duplicate,unwrap,ready:()=>serial};
})();
