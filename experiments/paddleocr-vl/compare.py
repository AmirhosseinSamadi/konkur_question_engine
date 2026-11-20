"""Produce a read-only, offline source comparison from one measured run."""
import argparse
import json
import os
import re
from html import escape
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parents[1] / "data/benchmarks/1405-phase3d1-20261118"
parser = argparse.ArgumentParser()
parser.add_argument("run", type=Path)
args = parser.parse_args()
run = args.run.resolve()


def url(path):
    return quote(os.path.relpath(path, ROOT).replace(os.sep, "/"))


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def raw(text):
    return '<pre dir="auto">' + escape(text) + '</pre>'


def image(path):
    link = url(path)
    return f'<a href="{link}"><img loading="lazy" alt="{escape(path.stem)}" src="{link}"></a>'


def prediction(case):
    path = run / (case["id"] + ".json")
    if not path.exists():
        return '<p>خروجی ثبت نشده است.</p>'
    info = read(path)
    link = f'<a href="{url(path)}">پروندهٔ اجرا و توکن‌ها</a>'
    if info["status"] != "success":
        return raw(info["error"]) + link
    text = info["output"]
    kind = case["task"]
    preview = ""
    if kind == "formula" and text.strip():
        preview = '<div class="formula" dir="ltr">' + escape(text) + '</div>'
    elif kind == "ocr":
        preview = '<div class="mixed" dir="auto">' + escape(text) + '</div>'
    elif kind == "table" and re.fullmatch(r"(?:(?:<fcel>[^<>]+)+<nl>)+", text):
        rows = [row.split("<fcel>")[1:] for row in text.split("<nl>") if row]
        if len({len(row) for row in rows}) == 1:
            preview = '<table dir="ltr">'+"".join("<tr>"+"".join(
                '<td dir="auto">'+escape(cell)+'</td>' for cell in row)+"</tr>" for row in rows)+"</table>"
    warning = " · به سقف توکن رسید" if info["at_token_limit"] else ""
    return (preview + f'<details open><summary>رشتهٔ خام</summary>{raw(text)}</details>'
            + f'<small>{info["seconds"]:.2f} s · {info["generated_tokens"]} tokens{warning}</small> · ' + link)


blocks = []
cases = read(ROOT / "cases.json")
for sample in read(ROOT / "sources.json")["samples"]:
    num = sample["number"]
    prefix = f"q{num:03d}"
    jobs = [c for c in cases if c["id"].startswith(prefix)]
    whole = next(c for c in jobs if c["task"] == "ocr")
    old_p = BASE / "structured-v2/A_crop_control" / f"{prefix}.json"
    old_m = BASE / "mineru-basic" / f"{prefix}_300dpi/native.md"
    paddle = "\n".join(r.get("text") or "" for r in read(old_p)["regions"])
    miner = re.sub(r"!\[\]\(data:image/[^)]+\)", "[تصویر تعبیه‌شده در فایل اصلی]", old_m.read_text(encoding="utf8"))
    panel = (f'<section><h2>سؤال {num} · صفحهٔ {sample["source"]["page_number"]}</h2>'
             + image(ROOT / "inputs" / whole["source"])
             + f'<p><a href="{url(Path(sample["source"]["image_path"]))}">برش مرجع کامل ۳۰۰ DPI</a></p>'
             + '<div class="grid"><article><h3>PaddleOCR-VL-1.6</h3>' + prediction(whole)
             + '</article><article><h3>PP-OCRv5</h3>' + raw(paddle) + f'<a href="{url(old_p)}">نواحی اصلی</a>'
             + '</article><article><h3>MinerU</h3>' + raw(miner) + f'<a href="{url(old_m)}">خروجی اصلی با تصاویر</a></article></div>')
    for case in jobs:
        if case is not whole:
            panel += '<h3>آزمون مستقل ناحیه</h3>' + image(ROOT / "inputs" / case["source"]) + prediction(case)
    figures = sorted((ROOT / "inputs").glob(prefix + "-image-*.png"))
    if figures:
        panel += '<details><summary>شکل‌های اصلی محفوظ از PDF</summary>'
        if num == 76:
            # The archive enumerated the left half of the page first. The printed
            # option numbers follow rows from right to left in the original PDF.
            for slot, index in enumerate([2, 0, 3, 1], start=1):
                panel += f'<figure>{image(figures[index])}<figcaption>شکل گزینهٔ {slot} در PDF</figcaption></figure>'
        else:
            panel += "".join(map(image, figures))
        panel += '</details>'
    blocks.append(panel + '</section>')

head = '''<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>مقایسهٔ محلی OCR علمی</title>
<style>body{font:16px/1.7 Tahoma,Arial,sans-serif;margin:auto;max-width:1450px;padding:1rem;background:#f6f7fa;color:#192533}
section,article{background:white;border:1px solid #b5c2ce;padding:1rem;margin-block:1rem}img{display:block;max-width:100%;height:auto}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:.8rem}
pre,.mixed,.formula{white-space:pre-wrap;overflow-wrap:anywhere;overflow:auto}.formula,mjx-container{direction:ltr;unicode-bidi:isolate}
small{direction:ltr;display:inline-block}.warning{color:#922b16}a{color:#164f80}table{border-collapse:collapse}td{border:1px solid #788595;padding:.25em .7em}</style>
<h1>مقایسهٔ تشخیص محلی سؤال‌های علمی ۱۴۰۵</h1>
<p>خروجی خام هر موتور و تصویر مربوط به همان ناحیه در دسترس است. برش قبلی سؤال ۳۷ بخشی از سؤال ۳۸ را نیز دارد. متن فرمول‌ها بدون اصلاح به نمایشگر ارسال شده است.</p>'''
script = r'''
<script>
window.MathJax={startup:{typeset:false},tex:{packages:{'[-]':['require','autoload','html','newcommand','configmacros']},maxBuffer:12000},
svg:{fontCache:'local'},options:{enableMenu:false}};
</script><script src="../../src/konkur/review/static/vendor/tex-svg.js"></script>
<script>
(async()=>{
  if(!window.MathJax?.startup?.promise){document.body.dataset.render='unavailable';return}
  await MathJax.startup.promise;
  function math(raw,expr){
    const box=document.createElement('span');
    try {
      const node=MathJax.tex2svg(expr,{display:false});
      if(node.querySelector('[data-mml-node="merror"]'))throw Error('TeX');
      box.append(node);
    }catch{box.className='warning';box.textContent='[خطای نمایش] '+raw}
    return box;
  }
  for(const el of document.querySelectorAll('.formula,.mixed')){
    const source=el.textContent;
    const parts=/(\$\$[\s\S]*?\$\$|\\\[[\s\S]*?\\\]|\\\([\s\S]*?\\\)|(?<!\\)\$(?!\$)[^$]*?(?<!\\)\$)/g;
    const matches=[...source.matchAll(parts)];
    if(!matches.length){if(el.className==='formula')el.replaceChildren(math(source,source));continue}
    let pos=0;el.replaceChildren();
    for(const match of matches){
      el.append(document.createTextNode(source.slice(pos,match.index)));
      const raw=match[0], size=raw.startsWith('$')&&!raw.startsWith('$$')?1:2;
      el.append(math(raw,raw.slice(size,-size)));pos=match.index+raw.length;
    }
    el.append(document.createTextNode(source.slice(pos)));
  }
  document.body.dataset.render='complete';
})();
</script></html>'''
(ROOT/"comparison.html").write_text(head+"".join(blocks)+script, encoding="utf8")
