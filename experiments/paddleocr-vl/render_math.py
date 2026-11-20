"""Save the browser-rendered SVGs, keeping a trace to each exact unedited string."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parent
browser_root = root.parents[1] / ".cache/review-browser-binaries"
exe = next(browser_root.glob("chromium_headless_shell-*/chrome-win/headless_shell.exe"))
destination = root / "rendered-math"
destination.mkdir(exist_ok=True)
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=str(exe), args=["--disable-background-networking", "--disable-gpu"])
    page = browser.new_page(offline=True)
    page.route("http*/**", lambda route: route.abort())
    page.goto((root / "comparison.html").as_uri())
    page.wait_for_selector('body[data-render="complete"]',state="attached",timeout=30000)
    page.locator("img").evaluate_all("imgs=>Promise.all(imgs.map(i=>{i.loading='eager';return i.decode()}))")
    index = []
    for section in page.locator("section").all():
        question = section.locator("h2").inner_text()
        expressions = section.locator(".formula,.mixed")
        for group_id, expression in enumerate(expressions.all()):
            raw = expression.locator("xpath=following-sibling::details[1]/pre").inner_text()
            for i, svg in enumerate(expression.locator("svg").all()):
                name = f"{len(index)+1:03}.svg"
                (destination/name).write_text(svg.evaluate("(el)=>new XMLSerializer().serializeToString(el)"),encoding="utf8")
                index.append(dict(file=name, question=question, output_field=group_id, expression_index=i, raw_field=raw))
    summary = {"formula_svgs":index, "render_errors":page.locator(".warning").all_text_contents(),
               "sources_loaded":page.locator("section img").evaluate_all("(imgs)=>imgs.map(i=>({src:i.getAttribute('src'),loaded:i.complete&&i.naturalWidth>0}))")}
    (destination/"index.json").write_text(json.dumps(summary,indent=2,ensure_ascii=False),encoding="utf8")
    print(len(index),"rendered expressions;",len(summary["render_errors"]),"render errors")
    browser.close()
