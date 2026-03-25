/**
 * Typeoff 内容工厂 — App JS
 * Matches the new workbench HTML structure
 */

// ── Helpers ──────────────────────────────────────────────
const $  = id  => document.getElementById(id);
const $q = sel => document.querySelector(sel);
const $a = sel => document.querySelectorAll(sel);

// ── State ─────────────────────────────────────────────────
let generating = false;
let lastContent = '';
let lastFilename = '';
let topics = [];

const PLATFORMS = ['知乎','CSDN','百家号','搜狐号','今日头条','公众号'];

// Platform open URLs (for manual open)
const PLATFORM_URLS = {
  '知乎':    'https://zhuanlan.zhihu.com/write',
  'CSDN':    'https://mp.csdn.net/mp_blog/creation/editor',
  '百家号':  'https://baijiahao.baidu.com/builder/rc/edit',
  '搜狐号':  'https://mp.sohu.com/mpfe/v3/article/new',
  '今日头条':'https://mp.toutiao.com/profile_v4/graphic/publish',
  '公众号':  'https://mp.weixin.qq.com/',
};

// ── Init ──────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  initNav();
  initPlatformItems();
  initSlider();
  loadTopics();
  loadArticleCount();
  $('gen-btn').addEventListener('click', onGenerate);
  $('refresh-btn').addEventListener('click', loadLibrary);
  $('modal-close').addEventListener('click', closeModal);
  $('modal-overlay').addEventListener('click', e => {
    if (e.target === $('modal-overlay')) closeModal();
  });
});

// ── Navigation ────────────────────────────────────────────
function initNav() {
  $a('.nav-item').forEach(el => {
    el.addEventListener('click', e => {
      e.preventDefault();
      const page = el.dataset.page;
      if (!page) return;

      $a('.nav-item').forEach(n => n.classList.remove('active'));
      el.classList.add('active');

      $a('.page').forEach(p => p.classList.remove('active'));
      const pg = $(`page-${page}`);
      if (pg) pg.classList.add('active');

      // Page-specific actions
      if (page === 'library') loadLibrary();
      if (page === 'topics')  renderTopics();
    });
  });
}

// ── Platform items ────────────────────────────────────────
function initPlatformItems() {
  $a('#platform-grid .platform-item').forEach(item => {
    item.addEventListener('click', () => {
      item.classList.toggle('selected');
      item.querySelector('.platform-dot').style.background =
        item.classList.contains('selected') ? '#3b82f6' : '#252d3d';
    });
  });
}

function getSelectedPlatforms() {
  return [...$a('#platform-grid .platform-item.selected')].map(el => el.dataset.val);
}

// ── Slider ────────────────────────────────────────────────
function initSlider() {
  const slider = $('words-slider');
  slider.addEventListener('input', () => {
    $('words-val').textContent = `${slider.value} 字`;
  });
}

// ── Topics ────────────────────────────────────────────────
async function loadTopics() {
  try {
    const res = await fetch('/api/topics');
    topics = await res.json();
    renderQuickChips();
  } catch (_) {}
}

function renderQuickChips() {
  const container = $('quick-chips');
  if (!container) return;
  container.innerHTML = topics.slice(0, 5).map((t, i) => `
    <button style="
      padding:4px 10px;background:#1e3a5f;color:#60a5fa;border:1px solid #1d4ed8;
      border-radius:20px;font-size:11px;cursor:pointer;white-space:nowrap;
      max-width:180px;overflow:hidden;text-overflow:ellipsis;
    " title="${t}" data-idx="${i}">${t}</button>
  `).join('');
  container.querySelectorAll('button').forEach(btn => {
    btn.addEventListener('click', () => {
      $('topic-input').value = topics[parseInt(btn.dataset.idx)];
      $('topic-input').focus();
    });
  });
}

function renderTopics() {
  const list = $('topics-list');
  if (!list || !topics.length) return;
  list.innerHTML = topics.map((t, i) => `
    <div class="topic-card" tabindex="0" role="button" data-idx="${i}" aria-label="${t}">
      <span class="topic-num">${String(i+1).padStart(2,'0')}</span>
      <span class="topic-text">${t}</span>
    </div>
  `).join('');
  list.querySelectorAll('.topic-card').forEach(card => {
    const go = () => {
      const t = topics[parseInt(card.dataset.idx)];
      $('topic-input').value = t;
      // Navigate to generate page
      $a('.nav-item').forEach(n => n.classList.remove('active'));
      document.querySelector('[data-page="generate"]').classList.add('active');
      $a('.page').forEach(p => p.classList.remove('active'));
      $('page-generate').classList.add('active');
      showToast('主题已填入', 'success');
    };
    card.addEventListener('click', go);
    card.addEventListener('keydown', e => { if (e.key === 'Enter') go(); });
  });
}

// ── Generate ──────────────────────────────────────────────
function onGenerate() {
  if (generating) return;
  const topic = ($('topic-input').value || '').trim();
  if (!topic) { showToast('请输入文章主题', 'error'); $('topic-input').focus(); return; }
  const words = parseInt($('words-slider').value || 1500);
  doGenerate(topic, words);
}

async function doGenerate(topic, words) {
  generating = true;
  setBtnLoading(true);
  $('progress-area').style.display = 'block';
  resetSteps();
  $('result-empty').style.display   = 'none';
  $('result-content').style.display = 'none';

  try {
    const res = await fetch('/api/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ topic, words }),
    });

    const reader  = res.body.getReader();
    const decoder = new TextDecoder();
    let buf = '';

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += decoder.decode(value, { stream: true });
      const lines = buf.split('\n');
      buf = lines.pop();
      parseSSELines(lines);
    }
    // flush remaining
    if (buf.includes('event:')) parseSSELines(buf.split('\n'));

  } catch (err) {
    showToast('网络错误：' + err.message, 'error');
  } finally {
    generating = false;
    setBtnLoading(false);
  }
}

function parseSSELines(lines) {
  for (let i = 0; i < lines.length; i++) {
    if (lines[i].startsWith('event: ')) {
      const ev   = lines[i].slice(7).trim();
      const data = lines[i+1]?.startsWith('data: ')
        ? (() => { try { return JSON.parse(lines[i+1].slice(6)); } catch { return {}; } })()
        : {};
      handleEvent(ev, data);
    }
  }
}

function handleEvent(ev, data) {
  if (ev === 'progress') {
    $('progress-msg').textContent = data.msg || '';
    const s = data.step;
    $a('#steps-list .step').forEach(el => {
      const n = parseInt(el.dataset.step);
      el.classList.remove('active','done');
      if (n < s)  el.classList.add('done');
      if (n === s) el.classList.add('active');
    });
  }
  if (ev === 'done') {
    $a('#steps-list .step').forEach(el => { el.classList.remove('active'); el.classList.add('done'); });
    $('progress-msg').textContent = '生成完成！';
    showResult(data);
    loadArticleCount();
    showToast('文章生成成功！', 'success');
  }
  if (ev === 'error') {
    showToast('错误：' + (data.msg || '未知错误'), 'error');
    $('progress-msg').textContent = '生成失败，请重试';
  }
}

// ── Render result ─────────────────────────────────────────
function showResult(data) {
  const { content, cover_url, seo, filename } = data;
  lastContent  = content  || '';
  lastFilename = filename || 'article.md';

  // SEO
  if (seo) {
    $('seo-title').textContent = seo.seo_title || '—';
    $('seo-read').textContent  = seo.reading_time || '—';
    $('seo-desc').textContent  = seo.meta_description || '—';
    $('seo-kws').innerHTML = (seo.keywords || []).map(k =>
      `<span class="kw-tag">${k}</span>`).join('');
  }

  // Cover
  if (cover_url) {
    $('cover-img').src = cover_url;
    $('cover-area').style.display = 'block';
  } else {
    $('cover-area').style.display = 'none';
  }

  // Article body
  $('article-body').innerHTML = md2html(content || '');

  // Publish buttons
  renderPublishArea();

  // Status table
  renderStatusTable();

  // Export buttons
  $('copy-btn').onclick = () => {
    navigator.clipboard.writeText(lastContent).then(() => showToast('已复制', 'success'));
  };
  $('download-btn').onclick = () => downloadFile(lastContent, lastFilename, 'text/markdown');
  $('download-txt-btn').onclick = () => {
    const txt = lastContent.replace(/[#*`_>\[\]!]/g, '').replace(/\n{3,}/g, '\n\n');
    downloadFile(txt, lastFilename.replace('.md', '.txt'), 'text/plain');
  };

  $('result-content').style.display = 'block';
}

function renderPublishArea() {
  const platforms = getSelectedPlatforms();
  $('publish-grid').innerHTML = platforms.map(p => `
    <button class="btn-platform" data-platform="${p}"
      onclick="openPlatform('${p}')" title="在浏览器中打开 ${p}，手动粘贴发布">
      ${p}
    </button>
  `).join('');
}

function renderStatusTable() {
  const platforms = getSelectedPlatforms();
  $('status-tbody').innerHTML = platforms.map(p => `
    <tr>
      <td>${p}</td>
      <td><span class="status-badge badge-ready">待发布</span></td>
      <td>
        <button class="btn btn-outline btn-sm" onclick="openPlatform('${p}')">打开平台</button>
      </td>
    </tr>
  `).join('');
}

function openPlatform(name) {
  const url = PLATFORM_URLS[name];
  if (url) {
    window.open(url, '_blank');
    showToast(`已打开 ${name}，请手动粘贴文章`, 'success');
  } else {
    showToast(`${name} 暂未配置地址`, 'error');
  }
}

// ── Library ───────────────────────────────────────────────
async function loadLibrary() {
  const grid = $('article-grid');
  if (!grid) return;
  grid.innerHTML = '<div style="color:#6b7280;font-size:13px;padding:40px 0;">加载中……</div>';
  try {
    const res  = await fetch('/api/articles');
    const list = await res.json();
    $('article-count').textContent = list.length;
    if (!list.length) {
      grid.innerHTML = '<div style="color:#6b7280;font-size:13px;padding:40px 0;">还没有文章，先生成几篇吧！</div>';
      return;
    }
    grid.innerHTML = list.map(a => `
      <div class="article-card" tabindex="0" role="button" data-file="${a.filename}">
        <div class="article-card-title">${a.title}</div>
        <div class="article-card-meta">
          <span>${a.mtime}</span>
          <span>${Math.round(a.size/1024*10)/10} KB</span>
        </div>
      </div>
    `).join('');
    grid.querySelectorAll('.article-card').forEach(card => {
      const open = () => openModal(card.dataset.file);
      card.addEventListener('click', open);
      card.addEventListener('keydown', e => { if (e.key === 'Enter') open(); });
    });
  } catch (_) {
    grid.innerHTML = '<div style="color:#ef4444;font-size:13px;padding:40px 0;">加载失败，请刷新</div>';
  }
}

async function loadArticleCount() {
  try {
    const res  = await fetch('/api/articles');
    const list = await res.json();
    $('article-count').textContent = list.length;
  } catch (_) {}
}

// ── Modal ─────────────────────────────────────────────────
async function openModal(filename) {
  $('modal-overlay').classList.add('open');
  $('modal-body').innerHTML = '<p style="color:#6b7280;">加载中……</p>';
  try {
    const res = await fetch(`/api/article/${encodeURIComponent(filename)}`);
    const d   = await res.json();
    $('modal-body').innerHTML = md2html(d.content || '');
  } catch (_) {
    $('modal-body').innerHTML = '<p style="color:#ef4444;">加载失败</p>';
  }
}

function closeModal() {
  $('modal-overlay').classList.remove('open');
}

// ── Helpers ───────────────────────────────────────────────
function downloadFile(content, filename, type) {
  const blob = new Blob([content], { type });
  const url  = URL.createObjectURL(blob);
  const a    = document.createElement('a');
  a.href = url; a.download = filename; a.click();
  URL.revokeObjectURL(url);
}

function setBtnLoading(loading) {
  const btn = $('gen-btn');
  btn.disabled = loading;
  $('gen-btn-text').textContent = loading ? '生成中…' : '开始生成';
  if (loading) {
    btn.insertAdjacentHTML('afterbegin', '<span class="spinner" id="gen-spinner"></span>');
  } else {
    const sp = $('gen-spinner');
    if (sp) sp.remove();
  }
}

function resetSteps() {
  $a('#steps-list .step').forEach(el => el.classList.remove('active', 'done'));
  $('progress-msg').textContent = '';
}

// Simple Markdown → HTML (no dependencies)
function md2html(md) {
  return md
    .replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')
    .replace(/^### (.+)$/gm, '<h3>$1</h3>')
    .replace(/^## (.+)$/gm,  '<h2>$1</h2>')
    .replace(/^# (.+)$/gm,   '<h1>$1</h1>')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/`(.+?)`/g, '<code>$1</code>')
    .replace(/^---$/gm, '<hr>')
    .replace(/!\[([^\]]*)\]\(([^)]+)\)/g, '<img src="$2" alt="$1"/>')
    .replace(/^[-*] (.+)$/gm, '<li>$1</li>')
    .replace(/(<li>.*?<\/li>\n?)+/g, m => `<ul>${m}</ul>`)
    .replace(/^(?!<[a-z]).+$/gm, '<p>$&</p>')
    .replace(/<p><\/p>/g, '')
    .replace(/\n{2,}/g, '\n');
}

// Toast
let toastTimer;
function showToast(msg, type = 'success') {
  let t = $q('.toast');
  if (!t) {
    t = document.createElement('div');
    t.className = 'toast';
    document.body.appendChild(t);
  }
  t.textContent = msg;
  t.className   = `toast ${type}`;
  void t.offsetWidth;
  t.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.remove('show'), 3000);
}
