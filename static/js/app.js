/**
 * Typeoff 内容工厂 v3 — Frontend App
 */

// ── Helpers ──────────────────────────────────────────────
const $  = id  => document.getElementById(id);
const $q = sel => document.querySelector(sel);
const $a = sel => document.querySelectorAll(sel);

// ── State ─────────────────────────────────────────────────
const state = {
  generating: false,
  lastContent: '',
  lastFilename: '',
  lastCoverUrl: '',
  lastInlineImages: [],
  topics: [],
  platforms: [],      // Array from /api/platforms
  currentLibraryFile: null,
  currentLibraryContent: '',
  isEditMode: false,
};

// ── Init ──────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', async () => {
  initNav();
  initSlider();
  initReferenceImage();
  initNativePublishing();
  initLibraryActions();

  $('gen-btn').addEventListener('click', onGenerate);
  $('refresh-btn').addEventListener('click', loadLibrary);
  // Modal close via X or overlay
  const closeBtn = $('modal-close');
  if (closeBtn) closeBtn.addEventListener('click', closeModal);
  $('modal-overlay').addEventListener('click', e => { if (e.target === $('modal-overlay')) closeModal(); });

  await Promise.all([loadTopics(), loadPlatforms(), loadArticleCount()]);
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
      $(`page-${page}`)?.classList.add('active');
      if (page === 'library')  loadLibrary();
      if (page === 'topics')   renderTopics();
      if (page === 'settings') loadSettings();
    });
  });
}

function switchTab(pageSuffix) {
    const item = $q(`.nav-item[data-page="${pageSuffix}"]`);
    if (item) item.click();
}

// ── Platforms ─────────────────────────────────────────────
async function loadPlatforms() {
  try {
    const res = await fetch('/api/platforms');
    state.platforms = await res.json();
    renderPlatformGrid();
  } catch (_) {}
}

function renderPlatformGrid() {
  const grid = $('platform-grid');
  if (!grid) return;
  grid.innerHTML = state.platforms.map(p => `
    <label class="platform-item selected" data-name="${p.name}" title="${p.name}">
      <div class="platform-dot"></div>
      <span>${p.name}</span>
    </label>
  `).join('');
  grid.querySelectorAll('.platform-item').forEach(item => {
    item.addEventListener('click', () => {
      item.classList.toggle('selected');
      item.querySelector('.platform-dot').style.background =
        item.classList.contains('selected') ? '#3b82f6' : '#252d3d';
    });
  });
  grid.querySelectorAll('.platform-item.selected .platform-dot').forEach(d => {
    d.style.background = '#3b82f6';
  });
}

function getSelectedPlatforms() {
  const platforms = [...$a('#platform-grid .platform-item.selected')].map(el => el.dataset.name);
  const cbCustom  = $('custom-platform-cb');
  const customName= ($('custom-platform-name')?.value || '').trim();
  if (cbCustom?.checked && customName) {
    platforms.push(customName);
  }
  return platforms;
}

// ── Reference Image ───────────────────────────────────────
function initReferenceImage() {
    const input = $('ref-image-input');
    const preview = $('ref-image-preview');
    const removeBtn = $('ref-image-remove');
    if (!input) return;
    input.addEventListener('change', async () => {
        const file = input.files[0];
        if (file) {
            const reader = new FileReader();
            reader.onload = e => {
                preview.querySelector('img').src = e.target.result;
                preview.style.display = 'block';
            };
            reader.readAsDataURL(file);
            const formData = new FormData();
            formData.append('file', file);
            try {
                const res = await fetch('/api/upload/reference', { method: 'POST', body: formData }).then(r=>r.json());
                if (res.ok) {
                    state.refImagePath = res.path;
                    showToast('参考图已上传，风格已锁定', 'success');
                }
            } catch (e) { showToast('参考图上传失败', 'error'); }
        }
    });
    removeBtn.addEventListener('click', () => {
        input.value = '';
        preview.style.display = 'none';
        preview.querySelector('img').src = '';
        state.refImagePath = null;
    });
}

// ── Native Publishing ─────────────────────────────────────
function initNativePublishing() {
    $a('.plat-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const plat = btn.dataset.plat;
            if (plat === 'custom') {
                const name = prompt('请输入自定义平台名称 (例如: Bilibili)');
                if (name) triggerSync(name);
            } else {
                triggerSync(btn.title);
            }
        });
    });
}

async function triggerSync(platformName) {
    const title = $('seo-title').textContent !== '—' ? $('seo-title').textContent : (state.lastFilename || 'Typeoff 文章');
    const contentHtml = $('article-body').innerHTML;
    const cover_url = $('cover-img').src;
    const postData = {
        title: title,
        content: contentHtml,
        author: 'Typeoff AI',
        thumb: (cover_url && !cover_url.includes('placeholder')) ? cover_url : '',
        type: 'WECHAT_SYNC_POST'
    };
    showToast(`🚀 正在呼叫 WechatSync 发送至 ${platformName}...`, 'info');
    if (typeof window.syncPost === 'function') {
        window.syncPost(postData);
    } else {
        window.postMessage(postData, '*');
    }
    showToast(`请在插件标签页中完成 ${platformName} 的分发`, 'success');
}

window.addEventListener('message', (event) => {
    const data = event.data;
    if (data && data.type === 'WECHAT_SYNC_SUCCESS' && data.url) {
        addPublishedLink(data.platform || '已发布', data.url);
        showToast('🎉 检测到发布成功！链接已回传。', 'success');
    }
});

function addPublishedLink(platform, url) {
    const area = $('published-links-area');
    const container = $('links-container');
    if (!area || !container) return;
    area.style.display = 'block';
    const item = document.createElement('div');
    item.className = 'published-link-item';
    item.innerHTML = `
        <span>${platform}</span>
        <a href="${url}" target="_blank" class="published-link-url">${url}</a>
        <button class="copy-link-btn" onclick="navigator.clipboard.writeText('${url}').then(()=>showToast('已复制','success'))">复制</button>
    `;
    container.appendChild(item);
}

// ── Slider ────────────────────────────────────────────────
function initSlider() {
  const s = $('words-slider');
  if (!s) return;
  s.addEventListener('input', () => {
    $('words-val').textContent = `${s.value} 字`;
  });
}

// ── Topics ────────────────────────────────────────────────
async function loadTopics() {
  try {
    const res = await fetch('/api/topics');
    state.topics = await res.json();
    renderQuickChips();
  } catch (_) {}
}

function renderQuickChips() {
  const c = $('quick-chips');
  if (!c) return;
  c.innerHTML = state.topics.slice(0, 5).map((t, i) => `
    <button style="padding:4px 10px;background:#1e3a5f;color:#60a5fa;
      border:1px solid #1d4ed8;border-radius:20px;font-size:11px;cursor:pointer;
      white-space:nowrap;max-width:180px;overflow:hidden;text-overflow:ellipsis;"
      title="${t}" data-idx="${i}">${t}</button>
  `).join('');
  c.querySelectorAll('button').forEach(btn => {
    btn.addEventListener('click', () => {
      $('topic-input').value = state.topics[parseInt(btn.dataset.idx)];
    });
  });
}

function renderTopics() {
  const list = $('topics-list');
  if (!list || !state.topics.length) return;
  list.innerHTML = state.topics.map((t, i) => `
    <div class="topic-card" tabindex="0" role="button" data-idx="${i}">
      <span class="topic-num">${String(i+1).padStart(2,'0')}</span>
      <span class="topic-text">${t}</span>
    </div>
  `).join('');
  list.querySelectorAll('.topic-card').forEach(card => {
    const go = () => {
      $('topic-input').value = state.topics[parseInt(card.dataset.idx)];
      switchTab('gen');
      showToast('主题已填入', 'success');
    };
    card.addEventListener('click', go);
    card.addEventListener('keydown', e => { if (e.key === 'Enter') go(); });
  });
}

// ── Settings ──────────────────────────────────────────────
async function loadSettings() {
  try {
    const res = await fetch('/api/config');
    const cfg = await res.json();
    const pBadge = $('provider-badge');
    if (cfg.image_provider === 'relay') {
        pBadge.textContent = 'api.gpt.ge 中继';
        $('relay-model-select-wrap').style.display = 'flex';
    } else if (cfg.image_provider === 'dashscope') {
        pBadge.textContent = '阿里 DashScope';
    } else {
        pBadge.textContent = '智谱 CogView';
    }
    $('zhipu-model-info').textContent   = `模型: ${cfg.zhipu_model}`;
    $('dashscope-model-info').textContent = `模型: ${cfg.dashscope_model}`;
    $('relay-model-info').textContent = `模型: ${cfg.relay_model}`;
    const selector = $('relay-model-selector');
    if (selector && cfg.relay_models) {
        selector.innerHTML = cfg.relay_models.map(m => 
            `<option value="${m}" ${m === cfg.relay_model ? 'selected' : ''}>${m}</option>`
        ).join('');
    }
    setBadge('zhipu-key-badge',    cfg.zhipu_key_set,    '已配置', '未配置');
    setBadge('dashscope-key-badge',cfg.dashscope_key_set,'已配置', '未配置');
    setBadge('relay-key-badge',    cfg.relay_key_set,     '已配置', '未配置');
    setBadge('deepseek-badge',     cfg.deepseek_key_set, '已连接', '未配置');
    const arts = await fetch('/api/articles').then(r=>r.json()).catch(()=>[]);
    $('system-stats').textContent = `${arts.length} 篇 / ${cfg.platform_count} 平台 / ${cfg.topic_count} 主题`;
  } catch (_) {}
}

function setBadge(id, ok, yes, no) {
  const el = $(id);
  if (!el) return;
  el.textContent = ok ? yes : no;
  el.style.background = ok ? '#14532d' : '#1c1917';
  el.style.color      = ok ? '#22c55e' : '#ef4444';
}

// ── Generate ──────────────────────────────────────────────
function onGenerate() {
  if (state.generating) return;
  const topic = ($('topic-input').value || '').trim();
  if (!topic) { showToast('请输入文章主题', 'error'); $('topic-input').focus(); return; }
  const words = parseInt($('words-slider').value || 1500);
  const coverPrompt = ($('cover-prompt')?.value || '').trim();
  doGenerate(topic, words, coverPrompt);
}

async function doGenerate(topic, words, coverPrompt) {
  state.generating = true;
  state.lastContent = ''; // [Phase 28] 重置内容
  setBtnLoading(true);
  $('progress-area').style.display = 'block';
  $('img-warnings').innerHTML = '';
  resetSteps();
  $('result-empty').style.display   = 'none';
  $('result-content').style.display = 'none';
  const selectedPlatforms = getSelectedPlatforms();
  state.publishStatus = {};
  selectedPlatforms.forEach(p => { state.publishStatus[p] = 'pending'; });
  try {
    const res = await fetch('/api/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ topic, words, cover_prompt: coverPrompt }),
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
      parseSSE(lines);
    }
    if (buf.includes('event:')) parseSSE(buf.split('\n'));
  } catch (err) {
    showToast('网络错误：' + err.message, 'error');
  } finally {
    state.generating = false;
    setBtnLoading(false);
  }
}

function parseSSE(lines) {
  for (let i = 0; i < lines.length; i++) {
    if (lines[i].startsWith('event: ')) {
      const ev   = lines[i].slice(7).trim();
      const data = lines[i+1]?.startsWith('data: ')
        ? (() => { try { return JSON.parse(lines[i+1].slice(6)); } catch { return {}; } })()
        : {};
      handleSSE(ev, data);
    }
  }
}

function handleSSE(ev, data) {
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
  if (ev === 'article_chunk') {
    state.lastContent = (state.lastContent || '') + data.delta;
    $('article-body').innerHTML = md2html(state.lastContent);
    // 自动显示预览区（如果还没显示）
    $('result-content').style.display = 'block';
  }
  if (ev === 'done') {
    $a('#steps-list .step').forEach(el => { el.classList.remove('active'); el.classList.add('done'); });
    $('progress-msg').textContent = '✅ 初稿文字生成完成，正在智能提取配图提示词...';
    state.lastContent = data.content;
    state.lastFilename = data.filename;
    if (data.seo) {
      const seoTitle = data.seo.seo_title || 'Typeoff 文章';
      const seoDesc = data.seo.meta_description || '';
      $('seo-title').textContent = seoTitle;
      $('seo-read').textContent  = data.seo.reading_time || '—';
      $('seo-desc').textContent  = seoDesc;
      $('seo-kws').innerHTML = (data.seo.keywords || []).map(k => `<span class="kw-tag">${k}</span>`).join('');
      document.title = seoTitle;
      let metaDesc = document.querySelector('meta[name="description"]');
      if (!metaDesc) { metaDesc = document.createElement('meta'); metaDesc.name = "description"; document.head.appendChild(metaDesc); }
      metaDesc.content = seoDesc;
    }
    $('article-body').innerHTML = md2html(data.content || '');
    $('result-content').style.display = 'block';
    fetchImagePrompts(data.content, data.filename);
  }
  if (ev === 'error') {
    showToast('错误：' + (data.msg || '未知错误'), 'error');
    $('progress-msg').textContent = '生成失败，请重试';
  }
}

async function fetchImagePrompts(content, filename) {
  $('image-prompts-area').style.display = 'block';
  $('prompt-cover').value = '正在提取...';
  $('prompt-inline1').value = '正在提取...';
  $('prompt-inline2').value = '正在提取...';
  try {
    const res = await fetch('/api/image/prompts', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ content, cover_prompt: ($('cover-prompt')?.value || '').trim(), ref_image: state.refImagePath }),
    });
    const d = await res.json();
    $('prompt-cover').value = d.cover || '';
    $('prompt-inline1').value = d.inline1 || '';
    $('prompt-inline2').value = d.inline2 || '';
    $('progress-msg').textContent = '✅ 图文指令就绪，请核对后开始配图。';
  } catch (err) {
    showToast('提取生图词失败', 'error');
  }
}

$('btn-start-images')?.addEventListener('click', async () => {
    const pCover = $('prompt-cover').value.trim();
    if (!pCover) { showToast('封面图 Prompt 不能为空', 'error'); return; }
    const statusEl = $('image-gen-status');
    const selectedModel = $('relay-model-selector')?.value || 'nano-banana-2-2k';
    statusEl.style.display = 'block';
    statusEl.textContent = `⏳ 正在出图 (${selectedModel})...`;
    $('btn-start-images').disabled = true;
    try {
        const fetchGen = (prompt, ratio) => fetch('/api/image/generate', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ prompt, ratio, model: selectedModel })
        }).then(r => r.json());
        const tasks = [fetchGen(pCover, 'cover')];
        if ($('prompt-inline1').value.trim()) tasks.push(fetchGen($('prompt-inline1').value.trim(), 'inline'));
        if ($('prompt-inline2').value.trim()) tasks.push(fetchGen($('prompt-inline2').value.trim(), 'inline'));
        const results = await Promise.all(tasks);
        if (!results[0].ok) throw new Error(results[0].message || '封面图生成失败');
        const cover_url = results[0].path;
        const inline_images = results.slice(1).filter(r => r.ok).map(r => r.path);
        const uRes = await fetch('/api/article/update', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ filename: state.lastFilename, cover_url, inline_images })
        }).then(r => r.json());
        state.lastContent = uRes.content;
        renderFinalResult({ cover_url, inline_images });
        statusEl.textContent = '🎉 文章已补全配图！';
    } catch (e) { statusEl.textContent = '❌ ' + e.message; }
    finally { $('btn-start-images').disabled = false; }
});

function renderFinalResult({ cover_url, inline_images = [] }) {
  if (inline_images.length > 0) {
    $('inline-images-row').innerHTML = inline_images.map((url, i) => `
      <div style="position:relative;width:calc(50% - 6px);min-width:160px;background:#161b27;border-radius:7px;overflow:hidden;border:1px solid #252d3d;">
        <img src="${url}" alt="插图${i+1}" style="width:100%"/>
      </div>
    `).join('');
    $('inline-images-area').style.display = 'block';
  }
  if (cover_url) {
    $('cover-img').src = cover_url;
    $('cover-area').style.display = 'block';
  }
  $('article-body').innerHTML = md2html(state.lastContent || '');
  loadArticleCount();
}

// ── Export ────────────────────────────────────────────────
$('copy-btn').onclick = () => { navigator.clipboard.writeText(state.lastContent).then(() => showToast('Markdown 已复制')); };
$('btn-copy-html').onclick = () => { navigator.clipboard.writeText($('article-body').innerHTML).then(() => showToast('HTML 已复制')); };
$('download-md-btn').onclick = () => dlText(state.lastContent, state.lastFilename, 'text/markdown');

// ── Library ───────────────────────────────────────────────
async function loadLibrary() {
  const grid = $('article-grid');
  if (!grid) return;
  grid.innerHTML = '<div style="color:#6b7280;padding:40px 0;">加载中……</div>';
  try {
    const list = await fetch('/api/articles').then(r => r.json());
    $('article-count').textContent = list.length;
    if (!list.length) { grid.innerHTML = '<div>暂无文章</div>'; return; }
    grid.innerHTML = list.map(a => `
      <div class="article-card" role="button" data-file="${a.filename}">
        <div class="article-card-title">${a.title}</div>
        <div class="article-card-meta"><span>${a.mtime}</span></div>
      </div>
    `).join('');
    grid.querySelectorAll('.article-card').forEach(card => {
      card.onclick = () => openModal(card.dataset.file);
    });
  } catch (_) { grid.innerHTML = '<div>加载失败</div>'; }
}

async function loadArticleCount() {
  try {
    const list = await fetch('/api/articles').then(r => r.json());
    $('article-count').textContent = list.length;
  } catch (_) {}
}

// ── Modal & Actions ───────────────────────────────────────
async function openModal(filename) {
  state.currentLibraryFile = filename;
  state.isEditMode = false;
  $('modal-overlay').classList.add('open');
  $('modal-title-full').textContent = "正在加载文章...";
  $('modal-preview-content').style.display = 'block';
  $('modal-edit-area').style.display = 'none';
  $('modal-footer').style.display = 'none';
  $('modal-edit-btn').textContent = '📝 编辑';
  $('modal-edit-status').style.display = 'none';
  $('modal-preview-content').innerHTML = '<p>加载中...</p>';
  try {
    const d = await fetch(`/api/article/${encodeURIComponent(filename)}`).then(r => r.json());
    state.currentLibraryContent = d.content || '';
    
    // Phase 17: Smart Title extraction
    const realTitle = extractTitle(state.currentLibraryContent, filename);
    $('modal-title-full').textContent = realTitle;
    
    $('modal-preview-content').innerHTML = md2html(state.currentLibraryContent);
    $('modal-edit-area').value = state.currentLibraryContent;
  } catch (_) { 
    $('modal-preview-content').innerHTML = '<p>加载失败</p>'; 
    $('modal-title-full').textContent = "加载错误";
  }
}

function closeModal() {
  $('modal-overlay').classList.remove('open');
  state.currentLibraryFile = null;
}

function initLibraryActions() {
    $('modal-edit-btn').onclick = () => {
        state.isEditMode = !state.isEditMode;
        if (state.isEditMode) {
            $('modal-preview-content').style.display = 'none';
            $('modal-edit-area').style.display = 'block';
            $('modal-footer').style.display = 'flex';
            $('modal-edit-btn').textContent = '👁️ 预览';
        } else {
            $('modal-preview-content').style.display = 'block';
            $('modal-edit-area').style.display = 'none';
            $('modal-footer').style.display = 'none';
            $('modal-edit-btn').textContent = '📝 编辑';
            $('modal-preview-content').innerHTML = md2html($('modal-edit-area').value);
        }
    };

    $('modal-save-btn').onclick = async () => {
        const btn = $('modal-save-btn');
        const newContent = $('modal-edit-area').value;
        btn.disabled = true;
        try {
            const res = await fetch('/api/article/save', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ filename: state.currentLibraryFile, content: newContent })
            }).then(r => r.json());
            if (res.success) {
                state.currentLibraryContent = newContent;
                $('modal-edit-status').style.display = 'inline';
                setTimeout(() => { if($('modal-edit-status')) $('modal-edit-status').style.display = 'none'; }, 2000);
                
                // Phase 17: Update Title after save
                $('modal-title-full').textContent = extractTitle(newContent, state.currentLibraryFile);
                
                $('modal-edit-btn').click();
                loadLibrary();
            } else { alert('保存失败'); }
        } catch(e) { alert('请求出错'); }
        btn.disabled = false;
    };

    $('modal-cancel-edit-btn').onclick = () => {
        $('modal-edit-area').value = state.currentLibraryContent;
        $('modal-edit-btn').click();
    };

    $('modal-zip-btn').onclick = () => {
        if (!state.currentLibraryFile) return;
        window.open(`/api/article/images/zip/${state.currentLibraryFile}`);
    };

    $('modal-load-btn').onclick = () => {
        if (!state.currentLibraryContent) return;
        $('article-body').innerHTML = md2html(state.currentLibraryContent);
        state.lastContent = state.currentLibraryContent;
        state.lastFilename = state.currentLibraryFile;
        
        // Phase 17: Sync all title fields
        const realTitle = extractTitle(state.currentLibraryContent, state.currentLibraryFile);
        $('article-title').value = realTitle;
        if($('seo-title')) $('seo-title').textContent = realTitle;
        document.title = realTitle;

        // Force show distribution area for library items
        $('distribution-area').style.display = 'block';

        closeModal();
        switchTab('gen');
        showToast('文章已载入编辑器', 'success');
    };

    $('modal-sync-btn').onclick = () => {
        if (!state.currentLibraryContent) return;
        document.title = $('modal-title-full').textContent;
        $('modal-load-btn').click();
        setTimeout(() => {
            const distArea = $('distribution-area');
            if (distArea) window.scrollTo({ top: distArea.offsetTop - 100, behavior: 'smooth' });
            showToast('文章已就绪，请选择平台', 'success');
        }, 400);
    };

    $('modal-copy-html-btn').onclick = () => {
        navigator.clipboard.writeText(md2html(state.currentLibraryContent)).then(() => showToast('HTML 已复制'));
    };

    // [Phase 22] GitHub Sync
    $('github-sync-btn').onclick = async () => {
        const btn = $('github-sync-btn');
        const originalText = btn.innerHTML;
        btn.innerHTML = "⏳ 正在同步...";
        btn.disabled = true;

        try {
            const res = await fetch('/api/github/sync', { method: 'POST' });
            const data = await res.json();
            if (data.code === 0) {
                alert("✅ GitHub 备份同步成功！");
            } else {
                alert("❌ 同步失败：" + data.msg + "\n\n1. 请确保已创建 GitHub 仓库\n2. 请确保已完成 GITHUB_GUIDE.md 中的初始化步骤");
            }
        } catch (e) {
            alert("💥 网络错误：" + e.message);
        } finally {
            btn.innerHTML = originalText;
            btn.disabled = false;
        }
    };

    $('btn-refresh-topics').onclick = async () => {
        const btn = $('btn-refresh-topics');
        btn.disabled = true;
        btn.innerHTML = '正在刷新...';
        try {
            const res = await fetch('/api/topics/refresh', { method: 'POST' }).then(r => r.json());
            if (res.topics) {
                state.topics = res.topics;
                renderTopics();
                showToast('已刷新灵感主题！');
            }
        } catch(e) { showToast('刷新失败'); }
        btn.disabled = false;
        btn.innerHTML = '⚡ 刷新灵感';
    };
}

// ── Utilities ─────────────────────────────────────────────
function setBtnLoading(loading) {
  const btn = $('gen-btn');
  if (btn) btn.disabled = loading;
  const txt = $('gen-btn-text');
  if (txt) txt.textContent = loading ? '生成中…' : '开始生成';
}

function resetSteps() {
  $a('#steps-list .step').forEach(el => el.classList.remove('active','done'));
  $('progress-msg').textContent = '';
}

function downloadURL(url, name) {
  const a = document.createElement('a');
  a.href = url; a.download = name; a.click();
}

function dlText(content, filename, type) {
  const url = URL.createObjectURL(new Blob([content], { type }));
  downloadURL(url, filename);
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function md2html(md) {
  if(!md) return '';
  return md
    .replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')
    .replace(/^### (.+)$/gm, '<h3>$1</h3>')
    .replace(/^## (.+)$/gm,  '<h2>$1</h2>')
    .replace(/^# (.+)$/gm,   '<h1>$1</h1>')
    .replace(/\*\*(.+?)\*\*/g,'<strong>$1</strong>')
    .replace(/`(.+?)`/g,     '<code>$1</code>')
    .replace(/^---$/gm, '<hr>')
    .replace(/!\[([^\]]*)\]\(([^)]+)\)/g, '<img src="$2" alt="$1" style="max-width:100%; border-radius:8px; margin:16px 0;"/>')
    .replace(/^[-*] (.+)$/gm,'<li>$1</li>')
    .replace(/(<li>.*?<\/li>\n?)+/g, m => `<ul>${m}</ul>`)
    .replace(/^(?!<[a-z]).+$/gm,'<p>$&</p>')
    .replace(/<p><\/p>/g,'')
    .replace(/\n{2,}/g,'\n');
}

// Phase 17: Title Extraction Helper
function extractTitle(md, filename) {
    if (!md) return filename.replace('.md','').replace(/_/g,' ');
    // Try extract H1
    const match = md.match(/^#\s+(.+)/m);
    if (match) return match[1].trim();
    
    // Fallback: Skip date_time prefix in filename (YYYYMMDD_HHMM_)
    const parts = filename.split('_');
    if (parts.length >= 3) {
        return parts.slice(2).join(' ').replace('.md','').replace(/_/g,' ');
    }
    return filename.replace('.md','').replace(/_/g,' ');
}

let toastTimer;
function showToast(msg, type='success') {
  let t = $q('.toast');
  if (!t) { t = document.createElement('div'); t.className='toast'; document.body.appendChild(t); }
  t.textContent = msg;
  t.className = `toast show ${type}`;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.remove('show'), 3500);
}
