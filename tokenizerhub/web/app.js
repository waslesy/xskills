const input = document.querySelector('#text-input');
const results = document.querySelector('#results');
const status = document.querySelector('#status');
const charCount = document.querySelector('#char-count');
const clearButton = document.querySelector('#clear-button');
const filter = document.querySelector('#tokenizer-filter');
const selectAllButton = document.querySelector('#select-all');
const clearSelectionButton = document.querySelector('#clear-selection');
const visibleCount = document.querySelector('#visible-count');
const emptySelection = document.querySelector('#empty-selection');

const escapeHtml = value => String(value ?? '').replace(/[&<>'"]/g, char => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;'
}[char]));

const pendingVendors = [
  {id: 'xai', name: 'xAI', family: 'Grok 4.7', logo: 'grok.svg'}
];

let families = [];
let selectedIds = new Set();
let timer = null;
let requestNumber = 0;

function createCards() {
  results.innerHTML = families.map(item => `<article class="result-card" data-card-id="${escapeHtml(item.id)}">
      <div class="card-head">
        <img src="/logo/${encodeURIComponent(item.logo)}" alt="" width="44" height="44">
        <div><p>${escapeHtml(item.vendor)}</p><h3>${escapeHtml(item.family_name)}</h3></div>
      </div>
      <span class="count-kind ${item.count_type === 'approximate' ? 'approximate' : ''}">${item.count_type === 'approximate' ? '社区近似' : '本地分词'}</span>
      <div class="token-count"><strong data-count>—</strong><span>tokens</span></div>
      <details class="card-details"><summary>分词器详情${item.count_type === 'approximate' ? '与误差' : ''}</summary>
      <div class="model-labels">${item.model_labels.map(label => `<span>${escapeHtml(label)}</span>`).join('')}</div>
      <div class="tokenizer-name"><span>Tokenizer</span><strong>${escapeHtml(item.tokenizer_name)}</strong></div>
      <p class="version-label">版本：${escapeHtml(item.version)}</p>
      ${item.count_type === 'approximate' ? `<p class="accuracy-note"><a href="${escapeHtml(item.implementation_source)}" target="_blank" rel="noopener noreferrer">GitHub 实现与来源</a><br>（社区近似版本；${escapeHtml(item.accuracy_note)}）</p>` : ''}
      </details>
    </article>`).join('');
}

function createFilter() {
  filter.innerHTML = families.map(item => `<label class="filter-chip">
    <input type="checkbox" value="${escapeHtml(item.id)}" checked>
    <span>${escapeHtml(item.vendor)} · ${escapeHtml(item.family_name)}</span>
  </label>`).join('');
  selectedIds = new Set(families.map(item => item.id));
  filter.onchange = event => {
    if (!event.target.matches('input[type="checkbox"]')) return;
    if (event.target.checked) selectedIds.add(event.target.value);
    else selectedIds.delete(event.target.value);
    applyFilter();
  };
  applyFilter();
}

function applyFilter() {
  families.forEach(item => {
    const card = results.querySelector(`[data-card-id="${CSS.escape(item.id)}"]`);
    card.hidden = !selectedIds.has(item.id);
  });
  visibleCount.textContent = `${selectedIds.size} / ${families.length} 项`;
  emptySelection.hidden = selectedIds.size !== 0;
}

function updateCounts(items = []) {
  const byTokenizer = Object.fromEntries(items.map(item => [item.tokenizer_id, item]));
  families.forEach(family => {
    const item = byTokenizer[family.id];
    const card = results.querySelector(`[data-card-id="${CSS.escape(family.id)}"]`);
    const count = card.querySelector('[data-count]');
    card.classList.toggle('error', item?.status === 'error');
    if (!input.value && !item) count.textContent = '—';
    else if (!item) count.textContent = '…';
    else if (item.status === 'error') count.textContent = '!';
    else count.textContent = item.token_count.toLocaleString('zh-CN');
    card.title = item?.error || '';
  });
}

async function loadRegistry() {
  const response = await fetch('/api/registry');
  if (!response.ok) throw new Error('无法读取 tokenizer 注册表');
  const registry = await response.json();
  const tokenizers = Object.fromEntries(registry.tokenizers.map(item => [item.id, item]));
  const groupedModels = registry.models.reduce((groups, model) => {
    (groups[model.tokenizer_id] ??= []).push(model);
    return groups;
  }, {});
  families = registry.tokenizers.map(tokenizer => {
    const mapped = groupedModels[tokenizer.id] || [];
    return {
      id: tokenizer.id,
      vendor: mapped[0]?.family || tokenizer.source,
      family_name: mapped[0]?.name || tokenizer.name,
      model_labels: mapped.slice(1).map(model => model.name),
      tokenizer_name: tokenizers[tokenizer.id].name,
      logo: mapped[0]?.logo || '',
      version: tokenizer.version,
      count_type: tokenizer.count_type,
      implementation_source: tokenizer.implementation_source,
      accuracy_note: tokenizer.accuracy_note?.split(' 来源：')[0]
    };
  });
  createCards();
  createFilter();
  document.querySelector('#pending-list').innerHTML = pendingVendors.map(vendor => `<article class="pending-item">
    <img src="/logo/${encodeURIComponent(vendor.logo)}" alt="" width="32" height="32">
    <div><strong>${escapeHtml(vendor.family)}</strong><span>${escapeHtml(vendor.name)}</span></div>
    <small>待完成：尚无经 Grok 4.7 实测支持的本地实现</small>
  </article>`).join('');
}

let completedSnapshot = null;
const pendingCounts = new Map();

async function performCount(text) {
  const current = ++requestNumber;
  if (input.value === text) {
    charCount.textContent = Array.from(text).length.toLocaleString('zh-CN');
    status.textContent = '正在使用本地 tokenizer 计算…';
  }
  try {
    const response = await fetch('/api/count', {
      method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({text})
    });
    const body = await response.json();
    if (!response.ok) throw new Error(body.error || '计数请求失败');
    const snapshot = {text, text_length:Array.from(text).length, results:body.results};
    if (current === requestNumber && input.value === text) {
      completedSnapshot = snapshot;
      updateCounts(body.results);
      const errors = body.results.filter(item => item.status === 'error').length;
      status.textContent = errors ? errors+' 个 tokenizer 尚未就绪' : text ? '已支持 tokenizer 均已完成计算' : '输入后自动计算';
    }
    return snapshot;
  } catch (error) {
    if (current === requestNumber) status.textContent = error.message;
    return null;
  }
}

function countTokens() {
  const text = input.value;
  if (pendingCounts.has(text)) return pendingCounts.get(text);
  const pending = performCount(text);
  pendingCounts.set(text, pending);
  pending.finally(()=>{if(pendingCounts.get(text)===pending)pendingCounts.delete(text);});
  return pending;
}

async function exportResults(format) {
  const message = document.querySelector('#export-status');
  const buttons = [...document.querySelectorAll('[data-export]')];
  const text = input.value, selection = new Set(selectedIds);
  buttons.forEach(button=>button.disabled=true);
  message.textContent = '正在等待本次计算并准备下载…';
  clearTimeout(timer);
  try {
    const snapshot = completedSnapshot?.text === text ? completedSnapshot : await countTokens();
    if (!snapshot || snapshot.text !== text) throw new Error('本次计数失败，请重试导出');
    const exported = {...snapshot, exported_at:new Date().toISOString(),
      results:snapshot.results.filter(row=>selection.has(row.tokenizer_id))};
    await TokenizerHubExport.save(exported, format);
    message.textContent = '已下载 '+(format==='md'?'Markdown':'PDF')+'（'+exported.results.length+' 个展示项）';
  } catch(error) { message.textContent = '导出失败：'+error.message; }
  finally { buttons.forEach(button=>button.disabled=false); }
}
document.querySelectorAll('[data-export]').forEach(button=>{
  button.addEventListener('click',()=>exportResults(button.dataset.export));
});

input.addEventListener('input', () => {
  ++requestNumber;
  charCount.textContent = Array.from(input.value).length.toLocaleString('zh-CN');
  clearTimeout(timer);
  timer = setTimeout(countTokens, 220);
});

clearButton.addEventListener('click', () => {
  input.value = '';
  input.focus();
  countTokens();
});

selectAllButton.addEventListener('click', () => {
  selectedIds = new Set(families.map(item => item.id));
  filter.querySelectorAll('input').forEach(checkbox => { checkbox.checked = true; });
  applyFilter();
});

clearSelectionButton.addEventListener('click', () => {
  selectedIds.clear();
  filter.querySelectorAll('input').forEach(checkbox => { checkbox.checked = false; });
  applyFilter();
});

loadRegistry().catch(error => { status.textContent = error.message; });
