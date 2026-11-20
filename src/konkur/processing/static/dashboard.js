'use strict';
const $ = id => document.getElementById(id);
const stats = new Map();
const states = {
  queued: 'در صف', running: 'در حال پردازش', ready: 'آمادهٔ بازبینی',
  interrupted: 'متوقف‌شده · قابل ادامه', cancelled: 'لغوشده · قابل ادامه',
  failed: 'نیازمند رسیدگی', provider_paused: 'توقف سرویس تصویری'
};
const stages = {
  upload: 'دریافت فایل', document: 'تصویر و OCR صفحات', segmentation: 'جداسازی سؤال و گزینه',
  quality: 'رونویسی و کنترل کیفیت', key: 'بررسی پاسخنامه', import: 'ورود به کارگاه',
  ready: 'آمادهٔ بازبینی'
};
const errors = {
  invalid_pdf: 'PDF قابل خواندن نیست یا رمز دارد.',
  invalid_page_selection: 'بازهٔ صفحات یا هم‌پوشانی صفحات سؤال و کلید را بررسی کنید.',
  ocr_environment_missing: 'محیط OCR محلی پیدا نشد. مسیر نصب را در راهنما بررسی کنید.',
  ocr_models_missing: 'وزن‌های تشخیص یا خواندن فارسی در مسیر محلی پیدا نشد.',
  ocr_page_timeout: 'پردازش صفحه به سقف زمانی رسید. از ادامه استفاده کنید.',
  ocr_page_failed: 'OCR صفحه ناموفق بود. پس از بررسی محیط OCR، ادامه دهید.',
  no_questions_detected: 'در صفحات انتخابی مرز سؤال پیدا نشد. محدودهٔ صفحات را بررسی کنید.',
  upload_too_large: 'حجم فایل از سقف ۸۰ مگابایت بیشتر است.',
  vision_not_authorized_or_configured: 'دسترسی تصویری برای این اجرا تنظیم نشده است.',
  vision_http_429: 'سهمیه یا محدودیت سرعت سرویس. پس از زمان اعلام‌شده ادامه دهید.',
  vision_http_503: 'سرویس فعلاً در دسترس نیست. می‌توانید پردازش محلی را ادامه دهید.',
  vision_transport_or_timeout: 'پاسخ از سرویس تصویری نرسید. ادامهٔ محلی در دسترس است.',
  processing_stage_failed: 'در مرحلهٔ جاری خطای پردازش رخ داد. گزارش ایمن سرور را بررسی کنید.'
};
let selectedPdf = null, refreshing = false, tick = 0;

function node(tag, text, cls) {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (cls) element.className = cls;
  return element;
}
const fa = value => Number(value).toLocaleString('fa-IR');

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {'X-Review-Studio': '1', ...options.headers}
  });
  const body = await response.json();
  if (!response.ok) throw new Error(errors[body.error] || body.error || 'اطلاعات ورودی را بررسی کنید.');
  return body;
}
const action = (id, value) => api('/api/processing/exams/' + id + '/actions', {
  method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({action: value})
});

function metric(value, title) {
  const item = node('div', undefined, 'metric');
  item.append(node('strong', fa(value)), node('small', title));
  return item;
}

function jobCard(job) {
  const card = node('article', undefined, 'job ' + job.state);
  const top = node('div', undefined, 'job-top');
  const exam = job.exam;
  const title = {ce:'مهندسی کامپیوتر', cs:'علوم کامپیوتر', it:'فناوری اطلاعات'}[exam.field];
  top.append(node('h3', title + ' · ' + fa(exam.year) + ' · ' + exam.booklet_type),
             node('span', states[job.state] || job.state, 'pill'));
  card.append(top);
  if (job.state !== 'ready') card.append(node('p', stages[job.stage] || 'پردازش'));
  if (job.progress.total) {
    const progress = node('progress');
    progress.max = job.progress.total;
    progress.value = job.progress.done;
    progress.setAttribute('aria-label', 'پیشرفت مرحله');
    card.append(progress, node('p', fa(job.progress.done) + ' از ' + fa(job.progress.total)));
  }
  if (job.error) card.append(node('p', errors[job.error] || job.error, 'issues'));
  if (job.retry_after_seconds && job.state === 'provider_paused')
    card.append(node('p', 'زمان اعلام‌شده برای تلاش بعدی ' + fa(job.retry_after_seconds) + ' ثانیه'));
  const usage = job.metrics.vision;
  if (usage) {
    card.append(node('p', 'درخواست‌های رونویسی ' + fa(usage.generation_requests_reserved) +
      ' از ' + fa(usage.request_budget) + ' · توکن رزروشده ' + fa(usage.token_reservations) +
      ' از ' + fa(usage.token_budget) + ' · توکن گزارش‌شده ' + fa(usage.reported_tokens)));
  }
  const controls = node('div', undefined, 'job-actions');
  if (job.state === 'ready') {
    const state = stats.get(job.id);
    if (state) {
      card.append(node('p', [
        fa(state.total) + ' رکورد کارگاه', fa(state.export_eligible) + ' قابل صدور پیش‌نویس',
        fa(state.incomplete) + ' ناقص', fa(state.verified) + ' بازبینی‌شده',
        fa(state.high_risk) + ' پرخطر', fa(state.packages) + ' بستهٔ خروجی'
      ].join(' · ')));
      if (state.key) card.append(node('p', 'پاسخنامه · ' + fa(state.key.observed_numbers) +
        ' شمارهٔ خوانده‌شده · ' + fa(state.key.unparsed_pages.length) + ' صفحهٔ خوانده‌نشده'));
      const cov = state.coverage;
      if (cov) card.append(node('p', 'پوشش منبع · ' + fa(cov.expected) + ' شمارهٔ چاپی در صفحات انتخابی از ' +
        fa(cov.exam_total) + ' سؤال · ' + fa((cov.counts.merged||0)+(cov.counts.overlap||0)+(cov.counts.missing||0)) +
        ' سؤال برای رونویسی از منبع'));
    }
    const link = node('a', 'باز کردن کارگاه ↗', 'button primary');
    link.href = '/exams/' + job.id + '/';
    controls.append(link);
    if (state?.coverage) {
      const coverage = node('a', 'بررسی پوشش و شماره‌ها', 'button outline');
      coverage.href = link.href + '?coverage'; controls.append(coverage);
    }
    if (state?.high_risk) {
      const risk = node('a', 'هشدارهای پرخطر', 'button outline');
      risk.href = link.href + '?risk';
      controls.append(risk);
    }
  }
  const button = (label, key) => {
    const b = node('button', label, 'button outline');
    b.onclick = async () => {
      b.disabled = true;
      try { await action(job.id, key); await refresh(); }
      catch (error) { $('connection').textContent = error.message; }
      finally { b.disabled = false; }
    };
    controls.append(b);
  };
  if (['queued', 'running'].includes(job.state) && !job.cancel_requested) button('توقف', 'cancel');
  if (job.cancel_requested && job.state === 'running') card.append(node('p', 'توقف پس از مرحلهٔ جاری'));
  if (['failed', 'interrupted', 'cancelled', 'provider_paused'].includes(job.state)) {
    button('ادامه', 'resume');
    if (!job.local_only) button('ادامه با پردازش محلی', 'continue_local');
  }
  card.append(controls);
  return card;
}

async function refresh() {
  if (refreshing) return;
  refreshing = true;
  try {
    const {items, legacy} = await api('/api/processing/exams');
    tick++;
    const ready = items.filter(item => item.state === 'ready');
    if (tick === 1 || tick % 10 === 0 || ready.some(item => !stats.has(item.id))) {
      await Promise.allSettled(ready.map(async job => {
        stats.set(job.id, await api('/exams/' + job.id + '/api/studio/overview'));
      }));
    }
    $('stats').replaceChildren(metric(items.length, 'دفترچه'), metric(ready.length, 'آمادهٔ کارگاه'),
      metric(items.filter(item => item.state === 'running' || item.state === 'queued').length, 'در صف و پردازش'));
    const focused = document.activeElement?.closest('#jobs');
    if (!focused) $('jobs').replaceChildren(...(items.length ? items.map(jobCard) :
      [node('p', 'پس از افزودن دفترچه، وضعیت پردازش در اینجا نمایش داده می‌شود.', 'dashboard-card')]));
    $('legacy-panel').hidden = !legacy.length;
    $('legacy').replaceChildren(...legacy.map(item => {
      const link = node('a', item.id === '1404' ? 'دفترچهٔ ۱۴۰۴' : 'کاندیدهای پیشین ۱۴۰۵', 'button outline');
      link.href = item.href;
      return link;
    }));
    $('connection').textContent = 'متصل به پردازش محلی';
  } catch (error) {
    $('connection').textContent = error.message || 'اتصال برقرار نشد';
  } finally {
    refreshing = false;
  }
}

function setPdf(file) {
  selectedPdf = file || null;
  $('filename').textContent = selectedPdf?.name || 'فقط PDF';
}
$('pdf').onchange = event => setPdf(event.target.files[0]);
for (const event of ['dragover', 'dragleave', 'drop']) {
  $('drop').addEventListener(event, e => {
    e.preventDefault();
    $('drop').classList.toggle('active', event === 'dragover');
    if (event === 'drop') setPdf(e.dataTransfer.files[0]);
  });
}
async function upload(file) {
  if (!file?.name.toLowerCase().endsWith('.pdf')) throw new Error('یک فایل PDF انتخاب کنید.');
  return api('/api/processing/uploads', {
    method: 'PUT', headers: {'Content-Type': 'application/pdf'}, body: file
  });
}
$('exam-form').onsubmit = async event => {
  event.preventDefault();
  const submit = $('submit-exam');
  submit.disabled = true;
  try {
    $('form-status').textContent = 'در حال بارگذاری دفترچه…';
    const pdf = await upload(selectedPdf);
    const key = $('key').files[0];
    const answerKey = key ? await upload(key) : null;
    const data = {field: $('field').value, level: $('level').value, year: Number($('year').value),
      booklet_type: $('booklet').value.toUpperCase(), exam_pdf: pdf.sha256,
      key_pdf: answerKey?.sha256 ?? null, pages: $('pages').value, key_pages: $('key-pages').value,
      vision: $('vision').checked};
    const job = await api('/api/processing/exams', {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(data)
    });
    $('form-status').textContent = 'دفترچه ثبت شد · ' + (states[job.state] || job.state);
    await refresh();
  } catch (error) {
    $('form-status').textContent = error.message;
  } finally {
    submit.disabled = false;
  }
};
api('/api/processing/config').then(config => {
  $('vision').disabled = !config.vision_available;
  $('vision-info').textContent = config.vision_available ?
    'سقف هر دفترچه ' + fa(config.generation_budget) + ' درخواست رونویسی و ' +
      fa(config.token_budget) + ' توکن رزروشده' +
      (config.selected_vision_crops ? ' · محدود به ' + fa(config.selected_vision_crops) + ' برش انتخاب‌شده' : '') : 'پردازش محلی فعال است.';
}).catch(error => { $('vision-info').textContent = error.message; });
refresh();
setInterval(refresh, 1500);
