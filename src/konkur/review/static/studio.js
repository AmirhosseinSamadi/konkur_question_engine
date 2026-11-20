/* Local drafts are never promoted to approved content by autosave. */
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const fa = value => value === null ? 'نامشخص' : new Intl.NumberFormat('fa-IR', {useGrouping: false}).format(value);
  const labels = {unreviewed: 'بازبینی‌نشده', draft: 'پیش‌نویس', needs_review: 'نیازمند بازبینی', verified: 'تأییدشده'};
  const contentLabels = {'content-complete': 'اجزای محتوا موجود', 'content-incomplete': 'محتوای ناقص', 'human-review-required': 'نیازمند بازبینی انسانی'};
  function showCompleteness(value) {
    const panel = $('content-completeness'); panel.replaceChildren();
    if (!value) return;
    panel.dataset.status = value.status;
    panel.className = 'notice ' + (value.status === 'content-incomplete' ? 'error' : 'warning');
    panel.append(element('strong', contentLabels[value.status] || value.status));
    panel.append(element('p', 'وجود اجزای محتوا با صحت علمی، تأیید بازبین و انتشار متفاوت است.'));
    if (/^source_images\/pages\/page_\d+\.png$/.test(value.source?.page_image || '')) {const link = element('a', `باز کردن صفحهٔ اصلی ${fa(value.source.printed_page)} ↗`, 'subtle-link'); link.href = window.KonkurURL('/assets/' + value.source.page_image); link.target = '_blank'; link.rel = 'noopener'; panel.append(link);}
    const findings = [...value.missing, ...value.human_review];
    if (findings.length) {const details = element('details'); details.append(element('summary', 'یافته‌های ممیزی و موارد بازبینی')); const list = element('ul'); findings.forEach(text => {const item = element('li', text); item.dir = 'auto'; list.append(item);}); details.append(list); panel.append(details);}
  }
  const state = {detail: null, items: [], dirty: false, generation: 0, saving: Promise.resolve(), recovering: false, conflicted: false, loading: false, tab: 'edit'};
  let autosaveTimer, searchTimer, toastTimer;
  let mathQueue = Promise.resolve();
  const fields = ['text', 'code', 'chapter', 'explanation', 'note', 'ctx', 'key_status', 'reviewer_notes', 'acknowledged_flags', 'option-1', 'option-2', 'option-3', 'option-4', 'candidate-number'];
  const isCandidate = () => Boolean(state.detail?.content?.import_draft);
  function optionRow(position, text) {
    const row = element('div', undefined, 'candidate-option-row'), label = element('label', 'جایگاه گزینه'), slot = element('select'), input = element('textarea'), remove = element('button', 'حذف گزینه', 'button quiet');
    slot.setAttribute('aria-label', 'جایگاه گزینه');
    for (const n of [1, 2, 3, 4]) {const choice = element('option', fa(n)); choice.value = String(n); slot.append(choice);}
    slot.value = String(position); input.value = text; input.dir = 'auto'; input.rows = 2; input.setAttribute('aria-label', 'متن گزینهٔ کاندید');
    label.append(slot); row.append(label, input, remove); slot.addEventListener('input', changed); input.addEventListener('input', changed);
    remove.addEventListener('click', () => {row.remove(); changed();}); $('candidate-option-rows').append(row);
  }
  function element(tag, text, className) {const node = document.createElement(tag); if (text !== undefined) node.textContent = text; if (className) node.className = className; return node;}
  function toast(text) {clearTimeout(toastTimer); $('toast').textContent = text; $('toast').hidden = false; toastTimer = setTimeout(() => {$('toast').hidden = true;}, 8000);}
  function saveIndicator(text, type = '') {$('save-status').textContent = text; $('save-status').className = type;}
  async function api(path, options = {}) {
    const response = await fetch(window.KonkurURL(path), {...options, headers: {'Content-Type': 'application/json', 'X-Review-Studio': '1', ...options.headers}});
    const body = await response.json();
    if (!response.ok) {const error = new Error(body.error || 'درخواست ناموفق بود'); error.details = body.details || body.detail; error.status = response.status; throw error;}
    return body;
  }
  function backupKey() {return `konkur-review:${state.detail.handoff_fingerprint}:${state.detail.question_id}`;}
  function capture() {
    const record = structuredClone(state.detail.record);
    for (const key of ['text', 'code', 'chapter', 'explanation', 'note', 'ctx', 'key_status']) record[key] = $(key).value;
    for (const key of ['code', 'chapter', 'explanation', 'ctx']) if (!record[key]) record[key] = null;
    if (isCandidate()) {
      record.number = $('candidate-number').value === '' ? null : Number($('candidate-number').value);
      const rows = [...$('candidate-option-rows').children];
      record.options = rows.map(row => row.querySelector('textarea').value);
      record.option_positions = rows.map(row => Number(row.querySelector('select').value));
    } else record.options = [1, 2, 3, 4].map(n => $(`option-${n}`).value);
    return {revision: state.detail.revision, record, reviewer: $('reviewer').value.trim(), reviewer_notes: $('reviewer_notes').value, acknowledged_flags: $('acknowledged_flags').checked};
  }
  function stash() {
    if (!state.detail || !state.dirty) return;
    try {localStorage.setItem(backupKey(), JSON.stringify({...capture(), saved_locally_at: new Date().toISOString()}));}
    catch {saveIndicator('نسخهٔ محلی ذخیره نشد', 'error'); toast('فضای ذخیرهٔ مرورگر در دسترس نیست. پیش از خروج، ذخیرهٔ سرور را انجام دهید.');}
  }
  function scheduleAutosave() {
    clearTimeout(autosaveTimer);
    if (!$('reviewer').value.trim() || state.recovering || state.conflicted) return;
    autosaveTimer = setTimeout(() => {save('draft').catch(() => {});}, 1500);
  }
  function changed() {
    if (state.readOnly) return;
    if (!state.detail || state.loading || state.recovering) return;
    state.dirty = true; state.generation += 1; stash();
    saveIndicator('تغییر ذخیره‌نشده', 'unsaved');
    if (state.detail.status === 'verified') { $('review-status').textContent = 'ویرایش؛ نیازمند تأیید دوباره'; $('review-status').className = 'badge needs_review'; }
    scheduleAutosave();
    if (state.tab === 'preview') showTab('preview').catch(error => toast(error.message));
  }
  function showError(error) {
    const node = $('validation'); node.replaceChildren(element('strong', error.message));
    if (error.details) node.append(element('pre', JSON.stringify(error.details, null, 2)));
    if (error.status === 409) {node.append(element('p', 'تغییرات شما در مرورگر محفوظ است. نسخهٔ جدید سرور را در بخش مقایسه بررسی کنید؛ بازنویسی خودکار انجام نمی‌شود.')); $('conflict-panel').hidden = false;}
    node.hidden = false; saveIndicator(error.status === 409 ? 'تعارض نسخه؛ تغییرات محفوظ' : 'ذخیره ناموفق', 'error');
  }
  async function doSave(status, requestedGeneration) {
    if (state.loading) throw new Error('بارگذاری سؤال در جریان است؛ پس از نمایش کامل آن ذخیره کنید.');
    if (!state.detail || state.recovering) throw new Error('ابتدا دربارهٔ نسخهٔ محلی تصمیم بگیرید.');
    if (state.conflicted) throw new Error('تعارض نسخه وجود دارد؛ تغییرات محلی محفوظ است.');
    if (status === 'verified' && requestedGeneration !== state.generation) {
      const error = new Error('پس از درخواست تأیید، متن تغییر کرد. نسخهٔ تازه را دوباره بررسی و تأیید کنید.'); showError(error); throw error;
    }
    const payload = {...capture(), status};
    if (!payload.reviewer) {const error = new Error('برای ذخیره، نام بازبین را وارد کنید.'); showError(error); throw error;}
    const generation = state.generation;
    saveIndicator('در حال ذخیره…');
    try {
      const saved = await api(`/api/studio/questions/${state.detail.question_id}`, {method: 'PUT', body: JSON.stringify(payload)});
      state.detail = {...state.detail, ...saved};
      showCompleteness(saved.content?.completeness);
      if (saved.content) window.dispatchEvent(new CustomEvent('studio-review-saved', {detail: {qid: state.detail.question_id, content: saved.content}}));
      state.dirty = state.generation !== generation;
      $('validation').hidden = true;
      if (state.dirty) {stash(); saveIndicator('تغییر تازه؛ ذخیره در انتظار', 'unsaved'); scheduleAutosave();}
      else {localStorage.removeItem(backupKey()); saveIndicator(`ذخیره شد · نسخهٔ ${fa(saved.revision)}`);}
      $('review-status').textContent = labels[state.dirty ? 'draft' : saved.status];
      $('review-status').className = `badge ${saved.status}`;
      if (!saved.structural_validation.valid) {
        $('validation').replaceChildren(element('strong', 'پیش‌نویس ذخیره شد؛ تأیید و خروجی نیازمند رفع خطاهای ساختاری است.'), element('pre', JSON.stringify(saved.structural_validation.errors, null, 2)));
        $('validation').hidden = false;
      }
      await refreshList();
      return saved;
    } catch (error) {state.conflicted = error.status === 409 || state.conflicted; stash(); showError(error); throw error;}
  }
  function save(status) {
    clearTimeout(autosaveTimer);
    const requestedGeneration = state.generation;
    const task = state.saving.catch(() => {}).then(() => doSave(status, requestedGeneration));
    state.saving = task;
    return task;
  }
  function applyPayload(payload) {
    const record = payload.record;
    for (const key of ['text', 'code', 'chapter', 'explanation', 'note', 'ctx', 'key_status']) $(key).value = record[key] || '';
    if (isCandidate()) {
      $('candidate-number').value = record.number ?? '';
      $('candidate-option-rows').replaceChildren();
      record.options.forEach((text, index) => optionRow(record.option_positions[index], text));
    } else record.options.forEach((text, index) => {$(`option-${index + 1}`).value = text;});
    $('reviewer_notes').value = payload.reviewer_notes || '';
    $('acknowledged_flags').checked = Boolean(payload.acknowledged_flags);
    if (payload.reviewer) $('reviewer').value = payload.reviewer;
  }
  function toggleEditor(disabled) {
    document.querySelectorAll('.editor-panel textarea,.editor-panel select,.editor-panel input,.editor-footer button,#candidate-options button').forEach(node => {node.disabled = disabled;});
    if (!disabled && state.detail?.original.key_status === 'conflict') $('key_status').disabled = true;
    if (isCandidate()) $('key_status').disabled = true;
  }
  async function openQuestion(id, force = false) {
    if (state.loading || state.navigating || (!force && state.detail?.question_id === id)) return;
    if (!force && !window.dispatchEvent(new CustomEvent('studio-before-navigate', {cancelable: true}))) return;
    if (!force && state.recovering) {toast('ابتدا نسخهٔ محلی را بازیابی یا صریحاً حذف کنید.'); return;}
    state.navigating = true;
    clearTimeout(autosaveTimer);
    if (!force && state.dirty) {
      try {await save('draft');} catch {toast('جابه‌جایی متوقف شد؛ ابتدا تغییرات ذخیره‌نشده را رسیدگی کنید.'); state.navigating = false; return;}
      if (state.dirty) {state.navigating = false; return;}
    }
    await state.saving.catch(() => {});
    state.loading = true; toggleEditor(true);
    try {
      const detail = await api(`/api/studio/questions/${id}`);
      state.detail = detail; state.dirty = false; state.conflicted = false; state.recovering = false; state.generation = 0;
      $('candidate-number-row').hidden = !isCandidate(); $('candidate-options').hidden = !isCandidate(); $('legacy-options').hidden = isCandidate();
      showCompleteness(detail.content?.completeness);
      applyPayload(detail); toggleEditor(false);
      $('ctx').readOnly = Boolean(detail.content?.passage);
      $('question-title').textContent = `سؤال ${fa(detail.record.number)}`;
      $('question-meta').textContent = `${detail.provenance.source_record.section} · سال ${fa(detail.record.year)} · ${detail.record.candidate_id ?? detail.question_id}`;
      $('source-page').textContent = `صفحهٔ ${fa(detail.provenance.source_record.page)} · اسکن مرجع`;
      $('answer').value = Array.isArray(detail.original.answer) ? detail.original.answer.map(fa).join('، ') : fa(detail.original.answer);
      $('source-image').src = window.KonkurURL('/assets/' + detail.source_image);
      $('image-open').href = window.KonkurURL('/assets/' + detail.source_image);
      $('zoom').value = '100'; zoom();
      $('review-status').textContent = labels[detail.status]; $('review-status').className = `badge ${detail.status}`;
      $('original-record').textContent = JSON.stringify({exchange: detail.original,
        ...(state.managed ? {provenance: detail.provenance} : {source_record: detail.provenance.source_record})}, null, 2);
      $('flags').replaceChildren(); $('flags').hidden = !detail.flags.length;
      if (detail.flags.length) {
        $('flags').append(element('strong', 'نیازمند توجه در بازبینی'));
        const ul = element('ul');
        const known = detail.flags.filter(flag => flag.kind === 'known_flag');
        for (const flag of known) ul.append(element('li', flag.detail));
        for (const flag of detail.flags.filter(x => x.kind === 'scientific_quality'))
          ul.append(element('li', scientificWarning(flag)));
        if (detail.flags.some(flag => flag.kind === 'passage_scan_fallback')) ul.append(element('li', 'متن مشترک به تصویر کامل صفحه وابسته است؛ تصویرهای زیر را هم بررسی کنید.'));
        if (!known.length && detail.flags.some(flag => flag.kind === 'content_review')) ul.append(element('li', 'در گزارش منبع، ابهام محتوایی ثبت شده است؛ اصل رکورد را بررسی کنید.'));
        $('flags').append(ul);
      }
      $('ack-row').hidden = !detail.flags.length;
      if (state.managed) focusWarnings(detail.flags);
      $('contexts').replaceChildren();
      if (isCandidate()) for (const ref of detail.provenance.references.slice(1)) {
        const block = element('details'); block.append(element('summary', `مرجع صفحهٔ ${fa(ref.page)} · ${ref.kind}`));
        const image = element('img'); image.src = window.KonkurURL('/assets/' + ref.path); image.alt = 'مرجع اصلی؛ بدون تأیید محتوا'; image.loading = 'lazy'; block.append(image); $('contexts').append(block);
      }
      for (const ref of detail.original.images.filter(ref => (detail.original.ctx || '').includes(ref))) {
        const block = element('details'); block.append(element('summary', 'تصویر صفحهٔ متن مشترک'));
        const image = element('img'); image.src = window.KonkurURL('/assets/' + ref); image.alt = 'صفحهٔ اصلی متن مشترک'; image.loading = 'lazy'; block.append(image); $('contexts').append(block);
      }
      $('validation').hidden = true; $('recovery').hidden = true; $('conflict-panel').hidden = true; $('rebase-local').hidden = true; $('conflict-details').hidden = true; state.conflictServer = null;
      saveIndicator(detail.revision ? `ذخیره‌شده · نسخهٔ ${fa(detail.revision)}` : 'هنوز بازبینی نشده');
      const backup = localStorage.getItem(backupKey());
      if (backup) {
        state.recovering = true; toggleEditor(true); $('recovery').hidden = false;
        const cached = JSON.parse(backup);
        $('recovery-message').textContent = cached.revision === detail.revision ? 'تغییرات محلی هنوز روی سرور ذخیره نشده‌اند.' : 'نسخهٔ سرور تغییر کرده است. برای مقایسه، نسخهٔ محلی را بازیابی کنید؛ ذخیره تا حل تعارض مسدود می‌ماند.';
        saveIndicator('نسخهٔ محلی در انتظار تصمیم', 'unsaved');
      }
      window.dispatchEvent(new CustomEvent('studio-question-loaded', {detail}));
      if (state.managed) {showScientific(detail); await refreshKey(detail);}
      history.replaceState(null, '', '#' + id); renderList(true); await showTab(state.tab);
      $('fatal').hidden = true;
    } catch (error) {$('fatal').textContent = 'بارگذاری ناموفق: ' + error.message; $('fatal').hidden = false;}
    finally {state.loading = false; state.navigating = false; toggleEditor(state.recovering || !state.detail);}
  }
  function renderList(ensureActive = false) {
    const container = $('question-list'); const oldTop = container.scrollTop, oldLeft = container.scrollLeft; container.replaceChildren();
    for (const item of state.items) {
      const button = element('button', undefined, `question-row${state.detail?.question_id === item.id ? ' active' : ''}`);
      button.dataset.id = item.id; button.setAttribute('aria-label', `سؤال ${fa(item.number)}، ${labels[item.status]}`);
      button.setAttribute('aria-current', state.detail?.question_id === item.id ? 'true' : 'false');
      button.append(element('span', fa(item.number), 'question-number'));
      const copy = element('div', undefined, 'question-copy'); copy.append(element('div', item.subject, 'question-subject'));
      const meta = element('div', undefined, 'question-meta'); meta.append(element('span', undefined, `status-dot ${item.status}`), document.createTextNode(`${labels[item.status]} · ${fa(item.year)}`)); copy.append(meta); button.append(copy);
      copy.append(element('small', contentLabels[item.content_status] || '', 'question-completeness'));
      if (item.source_coverage) {
        const trace = item.source_coverage, nums = trace.source_numbers.map(fa).join('، ');
        if (trace.role !== 'single' || trace.source_numbers[0] !== item.number) {
          const label = {intake:'رونویسی از منبع', merged:'برش ادغام‌شده', overlap:'هم‌پوشانی', unmatched:'برش بدون شماره', single:'شمارهٔ چاپی'}[trace.role];
          copy.append(element('small', nums ? label + ' · ' + nums : label, 'question-completeness'));
        }
      }
      if (item.candidate_id) copy.append(element('small', item.candidate_id, 'candidate-label'));
      if (item.flagged) button.append(element('span', '⚑', 'question-flag'));
      button.addEventListener('click', () => openQuestion(item.id)); container.append(button);
    }
    if (!state.items.length) container.append(element('p', 'سؤالی با این فیلتر پیدا نشد.', 'empty-state'));
    container.scrollTop = oldTop; container.scrollLeft = oldLeft;
    const active = container.querySelector('.active');
    if (ensureActive && active) {
      const box = container.getBoundingClientRect(), row = active.getBoundingClientRect();
      if (row.top < box.top) container.scrollTop += row.top - box.top;
      else if (row.bottom > box.bottom) container.scrollTop += row.bottom - box.bottom;
      if (row.left < box.left) container.scrollLeft += row.left - box.left;
      else if (row.right > box.right) container.scrollLeft += row.right - box.right;
    }
  }
  async function refreshList() {
    const requestNumber = state.listRequest = (state.listRequest || 0) + 1;
    const params = new URLSearchParams({q: $('search').value, status: $('status-filter').value, flagged: $('flag-filter').checked, subject: $('subject-filter').value, year: $('year-filter').value, content_status: $('completeness-filter').value, review_kind: $('visual-filter').value});
    if (state.managed && $('risk-filter').checked) params.set('high_risk', 'true');
    const listing = await api('/api/studio/questions?' + params);
    if (requestNumber !== state.listRequest) return listing;
    state.items = listing.items;
    const reviewTotal = listing.printed_in_scope ?? listing.source_total;
    $('total-count').textContent = fa(reviewTotal); $('progress').max = reviewTotal; $('progress').value = listing.counts.verified;
    $('progress-label').textContent = `${fa(listing.counts.verified)} / ${fa(reviewTotal)}`;
    $('list-count').textContent = fa(listing.total) + (state.managed ? ' رکورد در این فهرست' : ' سؤال در این فهرست');
    if ($('subject-filter').options.length === 1) for (const subject of listing.subjects) {const option = element('option', subject); option.value = subject; $('subject-filter').append(option);}
    renderList(); return listing;
  }
  async function navigate(delta, unreviewed = false) {
    if (!state.detail) return;
    const all = await api('/api/studio/questions');
    let items = unreviewed ? all.items.filter(item => item.status !== 'verified' && item.id !== state.detail.question_id) : all.items;
    if (unreviewed) {
      const target = items.find(item => item.number > state.detail.record.number) || items[0];
      if (target) await openQuestion(target.id); else toast('همهٔ سؤال‌ها تأیید شده‌اند.');
    } else {
      const current = items.findIndex(item => item.id === state.detail.question_id);
      const target = items[current + delta]; if (target) await openQuestion(target.id);
    }
  }
  async function showTab(tab) {
    state.tab = tab;
    document.querySelector('.editor-panel').classList.toggle('preview-active', tab === 'preview');
    document.querySelectorAll('[data-tab]').forEach(button => button.setAttribute('aria-selected', String(button.dataset.tab === tab)));
    for (const name of ['edit', 'preview', 'original', 'history']) $('tab-' + name).hidden = name !== tab;
    if (!state.detail) return;
    if (tab === 'preview') {
      const record = capture().record; const pane = $('tab-preview');
      const context = {record, imageRoles: state.detail.presentation?.images || {}, contentAssets: state.detail.content?.assets || [], seenImages: new Set()};
      mathQueue = mathQueue.catch(() => {}).then(async () => {
        if (window.MathJax?.startup?.promise) await window.MathJax.startup.promise;
        window.MathJax?.typesetClear?.([pane]); pane.replaceChildren();
        pane.dataset.questionId = `${record.field}-${record.level}-${record.year}-${record.number}`;
        pane.setAttribute('aria-busy', 'true');
        const passage = state.detail.content?.passage;
        for (const [label, text] of [['متن مشترک', passage?.text ?? record.ctx], ['صورت سؤال', record.text]]) {
          if (!text) continue; pane.append(element('h3', label)); const div = element('div'); window.KonkurPreview.render(text, div, context); pane.append(div);
          if (label === 'متن مشترک' && passage?.text) {
            // Text replaces page scans only after explicit passage verification.
            // Genuine context figures remain, independently of approval status.
            const figures = element('div');
            window.KonkurPreview.contextImages(record.ctx, figures, context, ['content']);
            if (figures.childNodes.length) pane.append(figures);
            if (passage.status !== 'verified') {
              const fallback = element('details', undefined, 'passage-source-fallback');
              fallback.append(element('summary', 'متن مشترک هنوز تأیید مستقل نشده است؛ نمایش تصاویر صفحات منبع'));
              const images = element('div');
              window.KonkurPreview.contextImages(record.ctx, images, context, ['shared_passage', 'source_reference']);
              if (images.childNodes.length) {fallback.append(images); pane.append(fallback);}
            }
          }
        }
        if (record.code) pane.append(window.KonkurPreview.code(record.code));
        const choices = record.options.map((text, index) => ({
          text, slot: record.option_positions?.[index] ?? index + 1,
        }));
        const previewChoices = state.managed ? [1, 2, 3, 4].flatMap(slot => {
          const found = choices.filter(choice => choice.slot === slot);
          return found.length ? found : [{slot, text: '', missing: true}];
        }) : choices;
        previewChoices.forEach(({text, slot, missing}) => {
          const div = element('div', undefined, 'preview-option');
          div.append(element('b', fa(slot)));
          const body = element('div');
          if (missing) body.append(element('span', 'گزینه در خروجی ثبت نشده است', 'field-hint'));
          else window.KonkurPreview.render(text, body, context);
          div.append(body); pane.append(div);
        });
        if (record.explanation) {pane.append(element('h3', 'توضیح')); const div = element('div'); window.KonkurPreview.render(record.explanation, div, context); pane.append(div);}
        if (window.MathJax?.typesetPromise) {
          await window.MathJax.typesetPromise([pane]);
          if (state.managed) mathFallback(pane);
        }
        else pane.append(element('p', 'موتور نمایش ریاضی بارگذاری نشده؛ نشانه‌گذاری خام محفوظ است.', 'field-hint'));
        pane.setAttribute('aria-busy', 'false');
      });
      try {await mathQueue;} catch (error) {pane.setAttribute('aria-busy', 'false'); toast('نمایش ریاضی ناموفق؛ متن خام محفوظ است. ' + error.message);}
    }
    if (tab === 'history') {
      const pane = $('tab-history'); pane.replaceChildren(element('p', 'بارگذاری سوابق…', 'field-hint'));
      const id = state.detail.question_id;
      const result = await api(`/api/studio/questions/${id}/history`);
      if (id !== state.detail.question_id) return;
      pane.replaceChildren();
      for (const item of result.items) {
        const div = element('article', undefined, 'history-item');
        div.append(element('strong', `نسخهٔ ${fa(item.revision)} · ${labels[item.status]}`), element('small', `${item.reviewer} · ${new Date(item.updated_at).toLocaleString('fa-IR')}`), element('p', item.reviewer_notes || 'بدون یادداشت بازبین'));
        const details = element('details'); details.append(element('summary', 'نمایش نسخهٔ ذخیره‌شده')); const pre = element('pre', JSON.stringify(item, null, 2)); pre.dir = 'ltr'; details.append(pre); div.append(details); pane.append(div);
      }
      if (!result.items.length) pane.append(element('p', 'هنوز تصمیمی ثبت نشده است.', 'empty-state'));
      window.dispatchEvent(new CustomEvent('studio-show-content-history'));
    }
  }
  function zoom() {$('source-image').style.width = $('zoom').value + '%'; $('zoom-value').textContent = fa($('zoom').value) + '٪';}
  const qualityLabels = {
    missing_statement: 'صورت سؤال خالی است',
    missing_option: 'متن گزینه کامل نیست',
    duplicate_slot: 'چند متن به یک گزینه نسبت داده شده‌اند',
    duplicate_option_text: 'متن گزینه‌ها تکرار شده است',
    invalid_control_character: 'کاراکتر کنترلی در متن ذخیره‌شده',
    invalid_or_unsafe_math: 'ساختار فرمول نیاز به بررسی دارد',
    math_delimiters_missing: 'جداکنندهٔ فرمول ثبت نشده است',
    unbalanced_math_braces: 'آکولاد فرمول متوازن نیست',
    different_readings: 'خوانش‌ها با هم تفاوت دارند',
    verify_required_figure: 'شکل پیشنهادشده را در منبع بررسی کنید',
    inspect_visual_reference: 'ارجاع به شکل یا جدول را بررسی کنید',
    incomplete_table_cells: 'سلول‌های جدول کامل نیستند',
    inspect_order_and_boundaries: 'ترتیب خواندن و مرز سؤال نیازمند بررسی است',
    provider_uncertainty: 'سرویس تصویری ابهام گزارش کرده است',
  };
  function scientificWarning(flag) {
    const slot = /option:([1-4])$/.exec(flag.field)?.[1];
    return (slot ? `گزینهٔ ${fa(slot)} — ` : '') + (qualityLabels[flag.rule] || flag.rule);
  }
  function focusWarnings(flags) {
    const fields = flags.filter(flag => flag.kind === 'scientific_quality').map(flag => flag.field);
    $('text').classList.toggle('quality-focus', fields.includes('statement'));
    for (const row of $('candidate-option-rows').children) {
      const slot = row.querySelector('select').value;
      row.querySelector('textarea').classList.toggle('quality-focus', fields.includes('option:' + slot));
    }
  }
  function mathFallback(pane) {
    for (const math of pane.querySelectorAll('.preview-math[data-source-math]')) {
      if (!math.querySelector('[data-mml-node="merror"], [data-mjx-error], [mathcolor="red"]')) continue;
      math.replaceChildren(element('span', 'نمایش این فرمول ممکن نیست. ', 'content-error'),
                           element('code', math.dataset.sourceMath));
    }
  }
  function showScientific(detail) {
    const reading = detail.provenance.candidate?.scientific_editor;
    const panel = $('scientific-fields');
    $('scientific-reading').hidden = !reading;
    $('scientific-reading').open = false;
    panel.replaceChildren();
    if (!reading) return;
    const context = {record: detail.record, imageRoles: {}, contentAssets: [], seenImages: new Set()};
    function item(title, text, apply) {
      if (!text) return;
      const section = element('section');
      const body = element('div');
      window.KonkurPreview.render(text, body, context);
      section.append(element('h3', title), body);
      if (apply) {
        const button = element('button', 'انتقال به پیش‌نویس', 'button outline');
        button.type = 'button';
        button.onclick = apply;
        section.append(button);
      }
      panel.append(section);
    }
    item('صورت سؤال', reading.statement, () => { $('text').value = reading.statement; changed(); });
    for (const choice of reading.options) {
      item(`گزینهٔ ${fa(choice.slot)}`, choice.text, () => {
        const matching = [...$('candidate-option-rows').children]
          .filter(row => Number(row.querySelector('select').value) === choice.slot);
        if (matching.length > 1) { toast('ابتدا ردیف‌های تکراری این گزینه را بررسی کنید.'); return; }
        if (matching.length) matching[0].querySelector('textarea').value = choice.text;
        else optionRow(choice.slot, choice.text);
        changed();
      });
    }
    item('متن مشترک مشاهده‌شده', reading.passage, detail.content.passage ? null : () => {
      $('ctx').value = reading.passage;
      changed();
    });
    for (const table of reading.tables) {
      item('جدول پیشنهادی', table, () => {
        $('text').setRangeText(table, $('text').selectionStart, $('text').selectionEnd, 'end');
        changed();
      });
    }
    for (const note of reading.warning_notes) panel.append(element('p', note, 'field-hint'));
  }
  $('scientific-reading').addEventListener('toggle', async () => {
    if (!$('scientific-reading').open) return;
    const panel = $('scientific-fields');
    try {
      await window.MathJax?.startup?.promise;
      await window.MathJax?.typesetPromise?.([panel]);
      mathFallback(panel);
    } catch { toast('نمایش فرمول ممکن نیست. متن ثبت‌شده را در اصل رکورد ببینید.'); }
  });
  async function refreshKey(detail) {
    const key = await api(`/api/studio/questions/${detail.question_id}/key`);
    state.key = key;
    $('managed-key').hidden = !key.available;
    $('managed-key').open = false;
    $('key_status').disabled = true;
    $('key-source-link').href = window.KonkurURL('/api/studio/key-source');
    const manual = key.manual?.number === key.number ? key.manual : null;
    $('key-page').replaceChildren(...key.pages.map(p => {
      const o = element('option', fa(p)); o.value = String(p); return o;
    }));
    $('key-page').value = String(manual?.page || key.confirmation?.page || key.pages[0]);
    $('key-page').onchange = () => {
      $('key-page-link').href = window.KonkurURL('/api/studio/key-page/' + $('key-page').value);
    };
    $('key-page').onchange();
    $('key-literal').value = manual?.literal || key.confirmation?.literal || '';
    $('key-official').checked = false;
    $('key-withdrawn').checked = key.confirmation?.disposition === 'withdrawn';
    $('key-observations').textContent = key.observations.length
      ? 'خوانش اولیهٔ فایل (تأیید نشده) ' + key.observations.map(row => row.literal).join(' / ')
      : 'برای این شماره خوانش خودکار ثبت نشده است. در صورت امکان از PDF تطبیق دهید.';
    if (key.unreadable.length) $('key-observations').textContent += ' · ردیف ناخوانا وجود دارد.';
    if (key.conflicting_observation) $('key-observations').textContent += ' · خوانش تازه با تأیید قبلی ناسازگار است؛ پاسخ رسمی تا تطبیق دوباره صادر نمی‌شود.';
    $('answer').value = key.confirmation?.answer.map(fa).join('، ') || '';
    $('key-choice').value = key.confirmation?.answer.join(', ') || '';
    $('key-notes').value = key.confirmation?.notes || '';
    $('key-confirmed').checked = false;
    $('key-state').textContent = key.confirmation ? 'تطبیق ثبت شده است.' : manual ? 'خوانش تأییدنشده ذخیره شده است.' : '';
    $('key-help').textContent = key.confirmation ? 'تطبیق کلید توسط بازبین ثبت شده است.'
      : 'کلید این سؤال هنوز با شمارهٔ چاپی تطبیق داده نشده است.';
  }
  $('key-observe').onclick = async () => {
    try {
      if (state.dirty || state.recovering || state.conflicted) throw Error('ابتدا تغییرات سؤال را ذخیره کنید.');
      await api(`/api/studio/questions/${state.detail.question_id}/key-observation`, {
        method: 'PUT', body: JSON.stringify({revision: state.key.manual.revision,
          number: state.detail.record.number, page: Number($('key-page').value),
          literal: $('key-literal').value.trim(), reviewer: $('reviewer').value.trim()})
      });
      await refreshKey(state.detail);
      $('managed-key').open = true;
      $('key-state').textContent = 'خوانش تأییدنشده ذخیره شده است.';
    } catch (error) { $('key-state').textContent = error.message; }
  };
  $('key-save').onclick = async () => {
    try {
      if (state.dirty || state.recovering || state.conflicted)
        throw Error('ابتدا تغییرات سؤال و شماره را ذخیره کنید.');
      const text = $('key-choice').value.trim().replace(/[۰-۹٠-٩]/g, ch =>
        String(ch.charCodeAt(0) - (ch.charCodeAt(0) >= 1776 ? 1776 : 1632)));
      if (text && !/^[1-4](?:\s*[,،]\s*[1-4])*$/.test(text))
        throw Error('فقط شمارهٔ گزینه‌های ۱ تا ۴ را با ویرگول جدا کنید.');
      await api(`/api/studio/questions/${state.detail.question_id}/key`, {
        method: 'PUT',
        body: JSON.stringify({
          revision: state.key.revision, question_revision: state.detail.revision,
          number: state.detail.record.number, answer: text ? text.split(/[,،]/).map(Number) : [],
          reviewer: $('reviewer').value.trim(), notes: $('key-notes').value.trim(),
          confirmed: $('key-confirmed').checked,
            official_source_checked: $('key-official').checked, page: Number($('key-page').value),
            literal: $('key-literal').value.trim(), disposition: $('key-withdrawn').checked ? 'withdrawn' : 'answer',
        }),
      });
      await openQuestion(state.detail.question_id);
      toast('تطبیق کلید در تاریخچه ثبت شد.');
    } catch (error) { $('key-state').textContent = error.message; }
  };
  fields.forEach(id => $(id).addEventListener('input', changed));
  $('candidate-option-add').addEventListener('click', () => {optionRow(1, ''); changed();});
  $('reviewer').addEventListener('input', () => {try {localStorage.setItem('konkur-reviewer', $('reviewer').value);} catch {} changed();});
  $('save-draft').addEventListener('click', () => save('draft').catch(() => {}));
  $('needs-review').addEventListener('click', () => save('needs_review').catch(() => {}));
  $('verify').addEventListener('click', () => save('verified').catch(() => {}));
  $('previous').addEventListener('click', () => navigate(-1).catch(error => toast(error.message)));
  $('next').addEventListener('click', () => navigate(1).catch(error => toast(error.message)));
  $('next-unreviewed').addEventListener('click', () => navigate(1, true).catch(error => toast(error.message)));
  $('zoom').addEventListener('input', zoom);
  $('source-image').addEventListener('error', () => toast('تصویر اصلی بارگذاری نشد؛ تأیید را تا بررسی منبع انجام ندهید.'));
  document.querySelectorAll('[data-tab]').forEach(button => button.addEventListener('click', () => showTab(button.dataset.tab).catch(error => toast(error.message))));
  $('search').addEventListener('input', () => {clearTimeout(searchTimer); searchTimer = setTimeout(() => refreshList().catch(error => toast(error.message)), 220);});
  for (const id of ['status-filter', 'flag-filter', 'subject-filter', 'year-filter', 'completeness-filter', 'visual-filter', 'risk-filter']) $(id).addEventListener('change', () => refreshList().catch(error => toast(error.message)));
  $('restore').addEventListener('click', () => {
    const cached = JSON.parse(localStorage.getItem(backupKey()));
    applyPayload(cached); state.recovering = false; toggleEditor(false); state.dirty = true; state.generation += 1;
    state.conflicted = cached.revision !== state.detail.revision;
    $('recovery').hidden = true;
    if (state.conflicted) {showError(Object.assign(new Error('نسخهٔ سرور تازه‌تر است؛ مقایسهٔ دستی لازم است.'), {status: 409})); $('recovery').hidden = false;}
    else {stash(); saveIndicator('نسخهٔ محلی بازیابی شد', 'unsaved'); scheduleAutosave();}
  });
  $('discard').addEventListener('click', async () => {localStorage.removeItem(backupKey()); state.dirty = false; state.recovering = false; state.conflicted = false; await openQuestion(state.detail.question_id, true);});
  $('compare-server').addEventListener('click', async () => {
    try {
      state.conflictServer = await api(`/api/studio/questions/${state.detail.question_id}`);
      $('conflict-server').textContent = JSON.stringify(state.conflictServer, null, 2);
      $('conflict-details').hidden = false; $('conflict-details').open = true; $('rebase-local').hidden = false;
    } catch (error) {toast(error.message);}
  });
  $('rebase-local').addEventListener('click', () => {
    if (!state.conflictServer) return;
    state.detail = state.conflictServer; state.conflictServer = null; state.conflicted = false; state.recovering = false;
    toggleEditor(false); $('acknowledged_flags').checked = false;
    $('conflict-panel').hidden = true; $('recovery').hidden = true; $('validation').hidden = true;
    changed(); toast('تغییرات محلی به‌عنوان پیش‌نویس آمادهٔ ذخیره است؛ تأیید دوباره لازم است.');
  });
  $('export-open').addEventListener('click', () => {$('export-dialog').showModal();});
  $('export-run').addEventListener('click', async () => {
    const target = $('export-result'); $('export-run').disabled = true; target.textContent = 'در حال ساخت و اعتبارسنجی…';
    try {
      if (state.dirty || state.recovering || state.conflicted) throw new Error('ابتدا تغییرات ذخیره‌نشده را رسیدگی کنید. خروجی فقط از نسخه‌های تأییدشده ساخته می‌شود.');
      await state.saving.catch(() => {});
      if (!window.dispatchEvent(new CustomEvent('studio-before-export', {cancelable: true}))) throw new Error('تغییرات متن مشترک یا اطلاعات محتوا هنوز ذخیره نشده است.');
      const result = await api('/api/studio/packages', {method: 'POST', body: JSON.stringify({mode: $('export-mode').value})});
      target.replaceChildren(element('p', `${fa(result.count)} سؤال؛ اعتبارسنجی ساختاری موفق. این نتیجه تأیید علمی محتوا نیست.`));
      if (result.excluded_count) target.append(element('p', `${fa(result.excluded_count)} کاندید ناقص یا دارای شمارهٔ تکراری وارد بسته نشد؛ در کارگاه محفوظ است. جزئیات در provenance.json بسته ثبت شده است.`));
      const link = element('a', 'دریافت بستهٔ ZIP'); link.href = window.KonkurURL(result.download_url); link.download = ''; target.append(link);
      target.append(element('p', 'بسته روی همین دستگاه نیز ذخیره شده است:'));
      const path = element('pre', result.package_path); path.dir = 'ltr'; target.append(path);
    } catch (error) {target.textContent = 'ساخت بسته متوقف شد: ' + error.message;}
    finally {$('export-run').disabled = false;}
  });
  window.addEventListener('beforeunload', event => {if (state.dirty) {stash(); event.preventDefault(); event.returnValue = '';}});
  window.addEventListener('studio-notify', event => toast(event.detail));
  window.addEventListener('studio-content-updated', event => {if (state.detail?.question_id === event.detail.qid) {state.detail.content = event.detail.content; showCompleteness(event.detail.content.completeness); if (state.detail.status === 'verified' && event.detail.content.needs_review) {$('review-status').textContent = 'تأیید قبلی؛ محتوا نیازمند بازبینی'; $('review-status').className = 'badge needs_review';} if (state.tab === 'preview') showTab('preview').catch(error => toast(error.message));}});
  document.addEventListener('visibilitychange', () => {if (document.hidden) stash();});
  window.addEventListener('hashchange', () => {
    const id = location.hash.slice(1);
    if (id && state.detail && id !== state.detail.question_id && state.items.some(item => item.id === id))
      openQuestion(id).catch(error => toast(error.message));
  });
  window.addEventListener('keydown', event => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 's') {event.preventDefault(); save('draft').catch(() => {});}
    if (event.altKey && event.key === 'ArrowLeft') {event.preventDefault(); navigate(1).catch(error => toast(error.message));}
    if (event.altKey && event.key === 'ArrowRight') {event.preventDefault(); navigate(-1).catch(error => toast(error.message));}
    if (event.altKey && event.key.toLowerCase() === 'n') {event.preventDefault(); navigate(1, true).catch(error => toast(error.message));}
  });
  async function start() {
    toggleEditor(true);
    try {
      $('reviewer').value = localStorage.getItem('konkur-reviewer') || '';
      const workspace = await api('/api/studio/workspace'), exam = workspace.exam;
      state.managed = Boolean(workspace.managed);
      if (state.managed) {
        const option = element('option', 'پوشش دفترچه و رونویسی از منبع');
        option.value = 'coverage'; $('visual-filter').append(option);
        if (new URLSearchParams(location.search).has('coverage')) $('visual-filter').value = 'coverage';
      }
      state.readOnly = Boolean(workspace.read_only);
      $('risk-row').hidden = !state.managed;
      $('risk-filter').checked = state.managed && new URLSearchParams(location.search).has('risk');
      $('workspace-meta').textContent = `${exam.field} · ${exam.level} · ${fa(exam.year)} · ${exam.booklet_type} · فضای محلی`;
      $('year-filter').replaceChildren(); const year = element('option', fa(exam.year)); year.value = String(exam.year); $('year-filter').append(year);
      if (workspace.kind === 'candidates') {
        const unresolved = element('option', 'نامشخص؛ کلید استخراج نشده'); unresolved.value = 'unresolved'; $('key_status').append(unresolved);
        $('key-help').textContent = 'کلید اختیاری فقط مرجع است؛ هیچ پاسخ رسمی استخراج یا تأیید نشده است.';
        $('export-open').textContent = 'خروجی پیش‌نویس / بازبینی ↗';
        $('export-mode').querySelector('[value=draft]').textContent = 'پیش‌نویس کاندیدهای دارای ساختار کامل؛ موارد ناقص حذف می‌شوند';
        $('export-mode').querySelector('[value=complete]').textContent = 'همهٔ کاندیدها با ساختار کامل و تأیید صریح';
        $('export-mode').value = 'draft';
      }
      if (state.readOnly) {
        for (const name of ['export-open', 'content-tools', 'crop-open']) $(name).hidden = true;
        document.querySelector('.editor-footer').hidden = true;
        document.querySelector('.reviewer-row').hidden = true;
        $('workspace-meta').textContent += ' · نسخهٔ فقط‌خواندنی سوابق';
        state.tab = 'preview';
      }
      const listing = await refreshList();
      const requested = location.hash.slice(1);
      if (listing.items.length) await openQuestion(listing.items.some(item => item.id === requested) ? requested : listing.items[0].id);
      else {$('question-title').textContent = 'هنوز کاندیدی وارد نشده است';}
    } catch (error) {$('fatal').textContent = 'راه‌اندازی ناموفق: ' + error.message; $('fatal').hidden = false;}
  }
  start();
})();
