/* Additive content tools. No automatic content approval or source-image writes. */
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const state = {qid: null, value: null, group: null, metaDirty: false, passageDirty: false, alts: new Map(), metaRecovery: false, passageRecovery: false, passageGeneration: 0};
  const crop = {image: null, rectangle: null, drag: null, insertAt: 0};
  const make = (tag, text, cls) => {const n = document.createElement(tag); if (text !== undefined) n.textContent = text; if (cls) n.className = cls; return n;};
  const notify = text => window.dispatchEvent(new CustomEvent('studio-notify', {detail: text}));
  const reviewer = () => {const name = $('reviewer').value.trim(); if (!name) throw Error('نام بازبین را وارد کنید.'); return name;};
  async function api(path, method = 'GET', data) {
    const response = await fetch(window.KonkurURL(path), {method, headers: {'Content-Type': 'application/json', 'X-Review-Studio': '1'}, body: data ? JSON.stringify(data) : undefined});
    const result = await response.json();
    if (!response.ok) {const error = Error(result.error || 'درخواست ناموفق'); error.status = response.status; error.details = result.details || result.detail; throw error;}
    return result;
  }
  function status(id, text, error = false) {$(id).textContent = text; $(id).classList.toggle('content-error', error);}
  function stash(key, value) {try {localStorage.setItem(key, JSON.stringify(value));} catch {notify('نسخه محلی ذخیره نشد؛ پیش از خروج ذخیره سرور را انجام دهید.');}}
  const metaKey = () => window.KonkurURL('') + 'konkur-content:' + state.qid;
  const passageKey = () => window.KonkurURL('') + 'konkur-passage:' + state.group.id;
  function metaBackup() {if (state.qid) stash(metaKey(), {revision: state.value.revision, course: $('content-course').value, lang: $('content-lang').value, alts: [...state.alts]});}
  function passageBackup() {if (state.group) stash(passageKey(), {revision: state.group.revision, text: $('passage-text').value, notes: $('passage-notes').value});}
  function dirty() {return state.metaDirty || state.passageDirty || state.alts.size > 0;}
  function publish(value) {
    state.value = value;
    window.dispatchEvent(new CustomEvent('studio-content-updated', {detail: {qid: state.qid, content: value}}));
  }
  function renderAssets() {
    const container = $('content-assets'); container.replaceChildren();
    state.value.assets.forEach((asset, index) => {
      const row = make('div', undefined, 'content-asset');
      const image = make('img'); image.src = window.KonkurURL('/content-images/' + asset.path); image.alt = asset.alt;
      const body = make('div'); body.append(make('code', `{{img:${index}}}`), make('small', `${asset.width} × ${asset.height} · PNG`));
      const alt = make('input'); alt.value = state.alts.get(index) ?? asset.alt; alt.dir = 'rtl'; alt.setAttribute('aria-label', `متن جایگزین تصویر ${index}`);
      alt.addEventListener('input', () => {state.alts.set(index, alt.value); metaBackup(); status('content-status', 'متن جایگزین ذخیره‌نشده');});
      const saveAlt = make('button', 'ذخیره alt', 'button outline');
      saveAlt.addEventListener('click', async () => {
        const value = alt.value;
        try {
          const saved = await api(`/api/studio/content/${state.qid}/assets/${index}`, 'PUT', {revision: state.value.revision, reviewer: reviewer(), alt: value});
          if (state.alts.get(index) === value) state.alts.delete(index);
          publish(saved); renderAssets(); if (!state.metaDirty && !state.alts.size) localStorage.removeItem(metaKey());
          status('content-status', 'متن جایگزین ذخیره شد؛ قرارداد تصاویر همچنان آرایه مسیرهاست.');
        } catch (error) {status('content-status', error.message + '؛ ورودی محلی محفوظ است.', true);}
      });
      const insert = make('button', 'درج در صورت سؤال', 'button outline');
      insert.addEventListener('click', () => insertPlaceholder(index));
      body.append(alt, saveAlt, insert); row.append(image, body); container.append(row);
    });
    if (!state.value.assets.length) container.append(make('p', 'هنوز شکل محتوایی ذخیره نشده است.', 'field-hint'));
  }
  function insertPlaceholder(index, position) {
    const input = $('text'), token = `{{img:${index}}}`;
    if (input.value.includes(token)) {notify('این تصویر قبلاً در صورت سؤال ارجاع دارد.'); return;}
    const fallback = input.value.indexOf('<img');
    const at = position ?? (state.placement?.qid === state.qid ? state.placement.start : (fallback >= 0 ? fallback : input.value.length));
    input.setRangeText('\n' + token + '\n', at, at, 'end');
    input.dispatchEvent(new Event('input', {bubbles: true}));
    notify('ارجاع شکل در صورت سؤال درج شد؛ ذخیره سؤال آن را به‌صورت پیش‌نویس ثبت می‌کند.');
  }
  function receive(detail) {
    if (!detail.content) return;
    state.qid = detail.question_id; state.value = detail.content; state.group = detail.content.passage;
    state.metaDirty = false; state.passageDirty = false; state.alts.clear();
    $('content-course').value = state.value.course || ''; $('content-lang').value = state.value.lang || '';
    $('content-identity').textContent = `نوع دفترچه: ${state.value.booklet_type} · authored: false · ${state.qid}`;
    state.metaRecovery = Boolean(localStorage.getItem(metaKey()));
    $('content-recovery').hidden = !state.metaRecovery; $('content-course').readOnly = state.metaRecovery;
    renderAssets();
    $('passage-editor').hidden = !state.group;
    if (state.group) {
      $('passage-heading').textContent = `متن مشترک · سؤال‌های ${state.group.members.join('، ')}`;
      $('passage-text').value = state.group.text || ''; $('passage-notes').value = state.group.notes || '';
      $('passage-sources').replaceChildren();
      state.group.source_images.forEach(ref => {const a = make('a', ref.split('/').at(-1) + ' ↗'); a.href = window.KonkurURL('/assets/' + ref); a.target = '_blank'; a.rel = 'noopener'; $('passage-sources').append(a);});
      state.passageRecovery = Boolean(localStorage.getItem(passageKey()));
      $('passage-recovery').hidden = !state.passageRecovery;
      $('passage-server').textContent = state.group.text || '(متن سرور خالی است)';
      $('passage-text').readOnly = state.passageRecovery;
      $('passage-notes').readOnly = state.passageRecovery;
      status('passage-status', `نسخه ${state.group.revision} · ${state.group.status === 'verified' ? 'تأیید صریح رونویسی' : 'پیش‌نویس؛ صحت رونویسی تأیید نشده'}`);
    } else {state.passageRecovery = false;}
    $('passage-local-preview').hidden = true;
    status('content-status', state.value.needs_review ? 'تأیید محتوای فعلی ثبت نشده؛ اعتبار ساختاری به معنای تأیید یا انتشار نیست.' : 'تأیید محتوای فعلی ثبت شده؛ انتشار خودکار انجام نمی‌شود.');
    if (detail.status === 'verified' && state.value.needs_review) {$('review-status').textContent = 'تأیید قبلی؛ محتوا نیازمند بازبینی'; $('review-status').className = 'badge needs_review';}
  }
  window.addEventListener('studio-question-loaded', event => receive(event.detail));
  window.addEventListener('studio-review-saved', event => {
    if (event.detail.qid !== state.qid) return;
    state.value = event.detail.content;
    status('content-status', state.value.needs_review ? 'محتوای فعلی نیازمند بازبینی است.' : 'تأیید محتوای فعلی ثبت شد؛ وضعیت انتشار همچنان جداست.');
  });
  window.addEventListener('studio-before-navigate', event => {
    if (dirty()) {event.preventDefault(); $('content-tools').open = true; notify('ابتدا تغییرات متن مشترک، اطلاعات قرارداد یا alt را ذخیره کنید. ورودی محلی محفوظ است.');}
  });
  window.addEventListener('studio-before-export', event => {if (dirty()) {event.preventDefault(); $('content-tools').open = true;}});
  $('text').addEventListener('select', () => {state.placement = {qid: state.qid, start: $('text').selectionStart};});
  $('text').addEventListener('keyup', () => {state.placement = {qid: state.qid, start: $('text').selectionStart};});
  $('text').addEventListener('pointerup', () => {state.placement = {qid: state.qid, start: $('text').selectionStart};});
  window.addEventListener('beforeunload', event => {if (dirty()) {event.preventDefault(); event.returnValue = '';}});
  for (const id of ['content-course', 'content-lang']) $(id).addEventListener('input', () => {if (state.metaRecovery) return; state.metaDirty = true; metaBackup(); status('content-status', 'اطلاعات قرارداد ذخیره‌نشده');});
  $('content-meta-save').addEventListener('click', async () => {
    try {
      if (state.metaRecovery) throw Error('ابتدا نسخه محلی را بازیابی یا حذف کنید.');
      const saved = await api('/api/studio/content/' + state.qid, 'PUT', {revision: state.value.revision, reviewer: reviewer(), course: $('content-course').value.trim() || null, lang: $('content-lang').value || null});
      publish(saved); state.metaDirty = false; if (!state.alts.size) localStorage.removeItem(metaKey()); status('content-status', 'اطلاعات ذخیره شد؛ تأیید قبلی محتوا معتبر نیست.');
    } catch (error) {metaBackup(); status('content-status', error.message + '؛ ورودی شما محفوظ است.', true);}
  });
  $('content-restore').addEventListener('click', () => {const value = JSON.parse(localStorage.getItem(metaKey())); $('content-course').value = value.course; $('content-lang').value = value.lang; state.alts = new Map(value.alts); state.metaRecovery = false; state.metaDirty = true; $('content-course').readOnly = false; $('content-recovery').hidden = true; renderAssets();});
  $('content-discard').addEventListener('click', () => {localStorage.removeItem(metaKey()); state.metaRecovery = false; $('content-course').readOnly = false; $('content-recovery').hidden = true; $('content-course').value = state.value.course || ''; $('content-lang').value = state.value.lang || '';});
  for (const id of ['passage-text', 'passage-notes']) $(id).addEventListener('input', () => {if (!state.group || state.passageRecovery) return; state.passageDirty = true; state.passageGeneration++; passageBackup(); status('passage-status', 'متن مشترک ذخیره‌نشده؛ سایر سؤال‌ها تا ذخیره تغییر نمی‌کنند.');});
  async function savePassage(decision) {
    try {
      if (state.passageRecovery) throw Error('ابتدا درباره نسخه محلی تصمیم بگیرید.');
      const generation = state.passageGeneration;
      const saved = await api('/api/studio/passages/' + state.group.id, 'PUT', {revision: state.group.revision, reviewer: reviewer(), text: $('passage-text').value || null, notes: $('passage-notes').value, status: decision});
      state.group = saved;
      state.passageDirty = generation !== state.passageGeneration;
      if (state.passageDirty) passageBackup(); else localStorage.removeItem(passageKey());
      const value = await api('/api/studio/content/' + state.qid); publish(value);
      status('passage-status', `نسخه ${saved.revision} ذخیره شد · ${decision === 'verified' ? 'تصمیم صریح بازبین' : 'پیش‌نویس، تأیید نشده'}`);
    } catch (error) {
      passageBackup(); status('passage-status', error.message + '؛ متن محلی محفوظ است.', true);
      if (error.status === 409) {
        state.group = await api('/api/studio/passages/' + state.group.id);
        $('passage-server').textContent = state.group.text || '(خالی)'; $('passage-recovery').hidden = false; state.passageRecovery = true;
      }
    }
  }
  $('passage-save').addEventListener('click', () => savePassage('draft'));
  $('passage-verify').addEventListener('click', () => savePassage('verified'));
  $('passage-restore').addEventListener('click', () => {const cached = JSON.parse(localStorage.getItem(passageKey())); $('passage-text').value = cached.text; $('passage-notes').value = cached.notes; state.passageRecovery = false; state.passageDirty = true; $('passage-text').readOnly = false; $('passage-notes').readOnly = false; $('passage-recovery').hidden = true; passageBackup(); status('passage-status', 'متن محلی بازیابی شد؛ برای ذخیره پیش‌نویس کلیک کنید.');});
  $('passage-discard').addEventListener('click', () => {localStorage.removeItem(passageKey()); state.passageRecovery = false; state.passageDirty = false; $('passage-text').value = state.group.text || ''; $('passage-notes').value = state.group.notes || ''; $('passage-text').readOnly = false; $('passage-notes').readOnly = false; $('passage-recovery').hidden = true;});
  document.querySelectorAll('[data-passage-tag]').forEach(button => button.addEventListener('click', () => {const input = $('passage-text'), tag = button.dataset.passageTag; if (input.readOnly) return; const selected = input.value.slice(input.selectionStart, input.selectionEnd); input.setRangeText(`<${tag}>${selected}</${tag}>`, input.selectionStart, input.selectionEnd, 'end'); input.dispatchEvent(new Event('input'));}));
  $('passage-paragraph').addEventListener('click', () => {const input = $('passage-text'); if (input.readOnly) return; input.setRangeText('<br><br>\n', input.selectionStart, input.selectionEnd, 'end'); input.dispatchEvent(new Event('input'));});
  $('passage-preview').addEventListener('click', async () => {const target = $('passage-local-preview'); target.hidden = false; MathJax.typesetClear([target]); target.replaceChildren(); KonkurPreview.render($('passage-text').value, target, {record: {images: []}, seenImages: new Set()}); await MathJax.typesetPromise([target]);});
  async function loadCropSource() {
    const image = new Image(); image.src = window.KonkurURL('/assets/' + $('crop-source').value); await image.decode(); crop.image = image;
    $('crop-canvas').width = image.naturalWidth; $('crop-canvas').height = image.naturalHeight;
    crop.rectangle = {x: 0, y: 0, width: image.naturalWidth, height: image.naturalHeight}; crop.fresh = true; cropFields(); drawCrop();
  }
  function cropFields() {for (const key of ['x', 'y', 'width', 'height']) $('crop-' + key).value = Math.round(crop.rectangle[key]);}
  function drawCrop() {
    if (!crop.image || !crop.rectangle) return;
    const canvas = $('crop-canvas'), context = canvas.getContext('2d'), r = crop.rectangle;
    context.clearRect(0, 0, canvas.width, canvas.height); context.drawImage(crop.image, 0, 0);
    context.fillStyle = '#18364455'; context.fillRect(0, 0, canvas.width, canvas.height);
    context.drawImage(crop.image, r.x, r.y, r.width, r.height, r.x, r.y, r.width, r.height);
    context.strokeStyle = '#087e70'; context.lineWidth = Math.max(2, canvas.width / 400); context.strokeRect(r.x, r.y, r.width, r.height);
    const handle = canvas.width / canvas.getBoundingClientRect().width * 5;
    for (const x of [r.x, r.x + r.width]) for (const y of [r.y, r.y + r.height]) {context.fillStyle = '#087e70'; context.fillRect(x - handle, y - handle, handle * 2, handle * 2);}
    const preview = $('crop-preview'), scale = Math.min(300 / r.width, 500 / r.height, 1);
    preview.width = Math.max(1, Math.round(r.width * scale)); preview.height = Math.max(1, Math.round(r.height * scale));
    preview.getContext('2d').drawImage(crop.image, r.x, r.y, r.width, r.height, 0, 0, preview.width, preview.height);
  }
  function point(event) {const rect = $('crop-canvas').getBoundingClientRect(); return {x: Math.max(0, Math.min(crop.image.naturalWidth, (event.clientX - rect.left) * crop.image.naturalWidth / rect.width)), y: Math.max(0, Math.min(crop.image.naturalHeight, (event.clientY - rect.top) * crop.image.naturalHeight / rect.height))};}
  function openCrop() {
    try {reviewer();} catch (error) {notify(error.message); return;}
    const input = $('text'), ref = input.value.indexOf('<img'); crop.insertAt = state.placement?.qid === state.qid ? state.placement.start : (ref < 0 ? input.value.length : ref);
    $('crop-source').replaceChildren(); state.value.crop_sources.forEach(source => {const option = make('option', `${source.path} · ${source.width} × ${source.height}`); option.value = source.path; $('crop-source').append(option);});
    $('crop-figure-confirm').checked = false; $('crop-alt').value = ''; status('crop-status', ''); $('crop-dialog').showModal(); loadCropSource().catch(error => status('crop-status', error.message, true));
  }
  $('crop-open').addEventListener('click', openCrop); $('crop-open-editor').addEventListener('click', openCrop);
  $('crop-source').addEventListener('change', () => loadCropSource().catch(error => status('crop-status', error.message, true)));
  $('crop-canvas').addEventListener('pointerdown', event => {if (!crop.image) return; event.preventDefault(); const p = point(event), r = crop.rectangle, threshold = crop.image.naturalWidth / $('crop-canvas').getBoundingClientRect().width * 13; let corner = null; for (const [name, x, y] of [['nw',r.x,r.y],['ne',r.x+r.width,r.y],['sw',r.x,r.y+r.height],['se',r.x+r.width,r.y+r.height]]) if (Math.hypot(p.x-x,p.y-y) < threshold) corner=name; crop.drag = {start:p, original:{...r}, corner:crop.fresh?null:corner, move:!crop.fresh&&!corner&&p.x>r.x&&p.x<r.x+r.width&&p.y>r.y&&p.y<r.y+r.height}; $('crop-canvas').setPointerCapture(event.pointerId);});
  $('crop-canvas').addEventListener('pointermove', event => {if (!crop.drag) return; const p = point(event), d = crop.drag, r = d.original; let x0=d.start.x,y0=d.start.y,x1=p.x,y1=p.y; if (d.move) {x0=Math.max(0,Math.min(crop.image.naturalWidth-r.width,r.x+p.x-d.start.x));y0=Math.max(0,Math.min(crop.image.naturalHeight-r.height,r.y+p.y-d.start.y));x1=x0+r.width;y1=y0+r.height;} else if(d.corner){x0=d.corner.endsWith('w')?r.x+r.width:r.x;y0=d.corner.startsWith('n')?r.y+r.height:r.y;} crop.rectangle={x:Math.round(Math.min(x0,x1)),y:Math.round(Math.min(y0,y1)),width:Math.max(1,Math.round(Math.abs(x1-x0))),height:Math.max(1,Math.round(Math.abs(y1-y0)))};cropFields();drawCrop();});
  $('crop-canvas').addEventListener('pointerup', () => {crop.drag=null; crop.fresh=false;});
  for (const key of ['x','y','width','height']) $('crop-'+key).addEventListener('input', () => {if(!crop.image)return; const r={}; for(const name of ['x','y','width','height'])r[name]=Number($('crop-'+name).value); if(Object.values(r).every(Number.isFinite)&&r.width>0&&r.height>0&&r.x>=0&&r.y>=0&&r.x+r.width<=crop.image.naturalWidth&&r.y+r.height<=crop.image.naturalHeight){crop.rectangle=r;drawCrop();}});
  $('crop-save').addEventListener('click', async () => {
    try {
      if (!$('crop-figure-confirm').checked) throw Error('شکل بودن ناحیه را صریحاً تأیید کنید؛ این تأیید پاسخ علمی نیست.');
      $('crop-save').disabled = true;
      const saved = await api(`/api/studio/content/${state.qid}/crops`, 'POST', {revision: state.value.revision, reviewer: reviewer(), source: $('crop-source').value, ...crop.rectangle, alt: $('crop-alt').value, purpose: 'figure'});
      publish(saved.content); renderAssets(); $('crop-dialog').close(); insertPlaceholder(saved.index, crop.insertAt); $('content-tools').open = true;
      status('content-status', 'برش ذخیره شد؛ اصل تصویر محفوظ است. صورت سؤال را به‌صورت پیش‌نویس ذخیره کنید.');
    } catch (error) {status('crop-status', error.message + '؛ اصل تصویر تغییر نکرد.', true);}
    finally {$('crop-save').disabled = false;}
  });
  window.addEventListener('studio-show-content-history', async () => {
    try {const result=await api(`/api/studio/content/${state.qid}/history`); const section=make('section');section.append(make('h3','سوابق محتوا و متن مشترک')); for(const [kind,items] of Object.entries(result))for(const item of items){const details=make('details');details.append(make('summary',`${kind} · نسخه ${item.revision} · ${item.reviewer}`));const pre=make('pre',JSON.stringify(item,null,2));pre.dir='ltr';details.append(pre);section.append(details);} $('tab-history').append(section);}catch(error){notify(error.message);}
  });
})();
