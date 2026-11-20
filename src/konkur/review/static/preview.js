/* Pure presentation: source strings and exchange records are never modified. */
(() => {
  'use strict';
  const workspace = location.pathname.match(/^\/exams\/(?:[a-f0-9]{32}|1404|1405-candidates)(?=\/)/)?.[0] || '';
  window.KonkurURL = path => workspace + path;
  const MATH = /(\\\([\s\S]*?\\\)|\\\[[\s\S]*?\\\])/g;
  const PERSIAN = /[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff]/;
  const SAFE_TAGS = new Set(['P', 'BR', 'B', 'STRONG', 'I', 'EM', 'U', 'SPAN', 'SUB', 'SUP', 'PRE', 'CODE', 'TABLE', 'TR', 'TD']);
  const BLOCKED = new Set(['SCRIPT', 'STYLE', 'IFRAME', 'OBJECT', 'EMBED', 'SVG', 'MATH', 'LINK', 'META', 'TEMPLATE']);
  const node = (tag, className, text) => {
    const result = document.createElement(tag);
    if (className) result.className = className;
    if (text !== undefined) result.textContent = text;
    return result;
  };
  function direction(value) {
    // Math content cannot determine the surrounding prose's base direction.
    const prose = value.replace(MATH, '');
    return PERSIAN.test(prose) ? 'rtl' : 'ltr';
  }
  function appendProse(value, parent, context) {
    const imageParts = value.split(/(\{\{img:\d+\}\})/g);
    if (imageParts.length > 1) {
      imageParts.forEach((part, index) => {
        if (!(index % 2)) {appendProse(part, parent, context); return;}
        const assetIndex = Number(/\d+/.exec(part)[0]), asset = context?.contentAssets?.[assetIndex];
        if (!asset || !/^\d{4}\/[A-Za-z0-9_-]+\.png$/.test(asset.path)) {parent.append(node('span', 'content-error', `تصویر ${assetIndex} موجود نیست`)); return;}
        const key = 'content:' + asset.path;
        if (context.seenImages.has(key)) {parent.append(node('span', 'content-error', 'ارجاع تکراری تصویر')); return;}
        context.seenImages.add(key);
        const image = node('img', 'preview-content-image');
        image.addEventListener('error', () => {
          image.replaceWith(node('span', 'content-error', `تصویر ${assetIndex} بارگذاری نشد؛ منبع و فایل را بررسی کنید.`));
        }, {once: true});
        image.alt = asset.alt || ''; image.dataset.placeholder = String(assetIndex);
        image.src = window.KonkurURL('/content-images/' + asset.path); parent.append(image);
      });
      return;
    }
    // Only isolate visible Latin runs; do not infer equations from raw prose.
    const runs = value.split(/([A-Za-z][A-Za-z0-9]*(?:[ \t]+[A-Za-z][A-Za-z0-9]*)*(?:\([A-Za-z0-9, \t]+\))?)/g);
    for (let i = 0; i < runs.length; i++) {
      if (!runs[i]) continue;
      if (i % 2) {const latin = node('bdi', 'preview-latin', runs[i]); latin.dir = 'ltr'; parent.append(latin);}
      else parent.append(document.createTextNode(runs[i]));
    }
  }
  function mathNode(source) {
    const display = source.startsWith('\\[');
    const result = node(display ? 'div' : 'span', display ? 'preview-math display-math' : 'preview-math inline-math', source);
    result.dir = 'ltr';
    result.dataset.sourceMath = source;
    return result;
  }
  function dependency(expression) {
    // A complete, narrow FD grammar. Never split nested/complex TeX or prose at an arrow.
    const match = /^\\\(\s*([A-Za-z][A-Za-z0-9, \t]*)\s*(\\(?:to|rightarrow)|→|->)\s*([A-Za-z][A-Za-z0-9, \t]*)\s*\\\)$/.exec(expression);
    return match ? {source: expression, left: match[1].trim(), arrow: match[2], right: match[3].trim()} : null;
  }
  function dependencyBlock(lines) {
    const block = node('div', 'preview-dependencies'); block.dir = 'ltr';
    block.setAttribute('aria-label', 'Functional dependencies, in source order');
    block.dataset.sourceLines = JSON.stringify(lines.map(line => line.source));
    // Only presentation adds alignment markers. No token/arrow or line is sorted or inferred.
    const rows = lines.map(line => `${line.left} &${line.arrow} ${line.right}`).join(' \\\\ ');
    const tex = `\\[\\begin{aligned}${rows}\\end{aligned}\\]`;
    block.append(mathNode(tex));
    return block;
  }
  function appendText(value, parent, context) {
    // Lex math first, so a display expression spanning newlines remains one unit.
    const lines = [[]];
    value.split(MATH).forEach((piece, index) => {
      if (index % 2) {lines.at(-1).push({math: piece}); return;}
      piece.split(/\r?\n/).forEach((text, line) => {
        if (line) lines.push([]);
        lines.at(-1).push({text});
      });
    });
    const fd = line => {
      const meaningful = line.filter(token => token.math || token.text.trim());
      return meaningful.length === 1 && meaningful[0].math ? dependency(meaningful[0].math) : null;
    };
    for (let index = 0; index < lines.length;) {
      const group = [];
      let end = index;
      while (end < lines.length) {
        const expression = fd(lines[end]);
        if (!expression) break;
        group.push(expression); end++;
      }
      if (group.length > 1) {parent.append(dependencyBlock(group)); index = end;}
      else {
        lines[index].forEach(token => {
          if (token.math) parent.append(mathNode(token.math));
          else appendProse(token.text, parent, context);
        });
        index++;
      }
      if (index < lines.length) parent.append(document.createElement('br'));
    }
  }
  function render(value, container, context) {
    const record = context.record;
    const math = [];
    // TeX is extracted before HTML parsing, so <, &, > are not treated as HTML.
    const prefix = 'KONKURMATH' + crypto.randomUUID().replaceAll('-', '') + 'TOKEN';
    const masked = (value || '').replace(MATH, source => {math.push(source); return `${prefix}${math.length - 1}END`;});
    // Template fragments are inert, including image loading; never attach this raw tree.
    const parsed = document.createElement('template'); parsed.innerHTML = masked;
    const marker = new RegExp(`${prefix}(\\d+)END`, 'g');
    function unmask(text) {return text.replace(marker, (_, index) => math[Number(index)]);}
    container.dir = direction(unmask(parsed.content.textContent));
    container.classList.add('preview-content');
    function append(current, parent, literal = false) {
      if (current.nodeType === Node.TEXT_NODE) {
        const text = unmask(current.textContent);
        if (literal) parent.append(document.createTextNode(text)); else appendText(text, parent, context);
        return;
      }
      if (current.nodeType === Node.ELEMENT_NODE && current.namespaceURI === 'http://www.w3.org/2000/svg') {
        appendSVG(current, parent); return;
      }
      if (current.nodeType !== Node.ELEMENT_NODE || BLOCKED.has(current.tagName)) return;
      if (current.tagName === 'IMG') {
        const ref = current.getAttribute('src');
        if (!record.images.includes(ref) || !/^books\/\d{4}\/(?:[A-Za-z0-9_-]+\/)*[A-Za-z0-9_-]+\.png$/.test(ref)) return;
        if (context.seenImages.has(ref)) return;
        context.seenImages.add(ref);
        const role = context.imageRoles?.[ref]?.role || 'content';
        if (role === 'source_reference') {
          const link = node('a', 'preview-source-link', 'تصویر مرجع سؤال / شکل را در پنل تصویر اصلی ببینید ↗');
          link.href = window.KonkurURL('/assets/' + ref); link.target = '_blank'; link.rel = 'noopener';
          link.dataset.imageRole = role;
          parent.append(link); return;
        }
        const image = node('img', 'preview-content-image');
        image.src = window.KonkurURL('/assets/' + ref); image.alt = current.getAttribute('alt') || 'تصویر محتوای سؤال';
        image.dataset.imageRole = role; parent.append(image); return;
      }
      const keep = SAFE_TAGS.has(current.tagName);
      const target = keep ? node(current.tagName.toLowerCase()) : parent;
      const code = literal || current.tagName === 'PRE' || current.tagName === 'CODE';
      if (current.tagName === 'P') target.dir = direction(unmask(current.textContent));
      // Source-table rows are recorded in physical left-to-right column order.
      // Cell prose keeps its own direction; attributes remain presentation-only.
      if (current.tagName === 'TABLE') target.dir = 'ltr';
      if (current.tagName === 'TD') target.dir = direction(unmask(current.textContent));
      if (code && target !== parent) {target.dir = 'ltr'; target.classList.add('preview-code', 'mathjax_ignore');}
      for (const child of current.childNodes) append(child, target, code);
      if (target !== parent) {
        if (current.tagName === 'TABLE') {const scroll = node('div', 'preview-table-scroll'); scroll.dir = 'ltr'; scroll.append(target); parent.append(scroll);}
        else parent.append(target);
      }
    }
    for (const child of parsed.content.childNodes) append(child, container);
  }
  const svgAttrs = {
    svg: new Set(['width','height','viewbox','xmlns']),
    rect: new Set(['x','y','width','height','rx','ry','fill','stroke','stroke-width']),
    line: new Set(['x1','y1','x2','y2','stroke','stroke-width']),
    text: new Set(['x','y','fill','font-size','text-anchor'])
  };
  function appendSVG(source, parent) {
    if (source.nodeType === Node.TEXT_NODE) {parent.append(document.createTextNode(source.textContent)); return;}
    if (source.nodeType !== Node.ELEMENT_NODE) return;
    const tag = source.localName.toLowerCase();
    if (!svgAttrs[tag]) return;
    const target = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (const attribute of source.attributes) {
      const name = attribute.name.toLowerCase(), value = attribute.value;
      if (!svgAttrs[tag].has(name)) continue;
      let safe;
      if (name === 'xmlns') safe = value === 'http://www.w3.org/2000/svg';
      else if (name === 'fill' || name === 'stroke') safe = /^(#[0-9a-fA-F]{3,8}|black|white|red|green|blue|gray|grey|none)$/.test(value);
      else if (name === 'text-anchor') safe = ['start','middle','end'].includes(value);
      else if (name === 'viewbox') {const parts = value.trim().split(/[ ,]+/); safe = parts.length === 4 && parts.every(n => /^-?\d+(\.\d+)?$/.test(n));}
      else safe = /^-?\d+(\.\d+)?$/.test(value);
      if (safe) target.setAttribute(name === 'viewbox' ? 'viewBox' : name, value);
    }
    if (tag === 'svg') target.classList.add('preview-inline-svg');
    for (const child of source.childNodes) appendSVG(child, target);
    parent.append(target);
  }
  function code(value) {
    const result = node('pre', 'preview-code mathjax_ignore', value); result.dir = 'ltr'; return result;
  }
  function contextImages(value, container, context, roles) {
    // Select only source-context figures; never repeat adjacent prose/questions.
    // Raw fragments stay inert; render applies the same asset and SVG allowlists.
    const parsed = document.createElement('template'); parsed.innerHTML = (value || '').replace(MATH, '');
    for (const image of parsed.content.querySelectorAll('img, svg')) {
      if (image.parentElement?.closest('svg, script, style, iframe, object, embed, template, math, pre, code')) continue;
      const role = image.localName === 'svg' ? 'content' : context.imageRoles?.[image.getAttribute('src')]?.role || 'content';
      if (roles.includes(role)) render(image.outerHTML, container, context);
    }
  }
  window.KonkurPreview = Object.freeze({render, code, contextImages});
})();
