// AI Background Remover Studio Frontend Logic

document.addEventListener('DOMContentLoaded', () => {
  // State
  let currentRawFile = null;
  let currentOrigBlobUrl = null;
  let currentResultBase64 = null;
  let currentMaskBase64 = null;
  let currentZoom = 1.0;
  let activeTab = 'studio';
  let activeCodeLang = 'nodejs';
  let isDraggingSlider = false;

  // DOM Elements
  const navTabs = document.querySelectorAll('.nav-tab');
  const tabContents = document.querySelectorAll('.tab-content');
  const gpuStatusText = document.getElementById('gpuStatusText');
  const queueValue = document.getElementById('queueValue');

  // Studio Elements
  const studioDropzone = document.getElementById('studioDropzone');
  const fileInput = document.getElementById('fileInput');
  const emptyViewport = document.getElementById('emptyViewport');
  const comparisonContainer = document.getElementById('comparisonContainer');
  const canvasBgLayer = document.getElementById('canvasBgLayer');
  const origImg = document.getElementById('origImg');
  const resultImg = document.getElementById('resultImg');
  const resultLayer = document.getElementById('resultLayer');
  const splitSlider = document.getElementById('splitSlider');
  const canvasWrapper = document.getElementById('canvasWrapper');

  // Sidebar Controls
  const modelSelect = document.getElementById('modelSelect');
  const modelHint = document.getElementById('modelHint');
  const refineEdgesToggle = document.getElementById('refineEdgesToggle');
  const cleanArtifactsToggle = document.getElementById('cleanArtifactsToggle');
  const defringeSlider = document.getElementById('defringeSlider');
  const defringeVal = document.getElementById('defringeVal');
  const defringeGroup = document.getElementById('defringeGroup');
  const bgOptBtns = document.querySelectorAll('.bg-opt-btn');
  const customColorPicker = document.getElementById('customColorPicker');
  const downloadBtn = document.getElementById('downloadBtn');
  const copyClipboardBtn = document.getElementById('copyClipboardBtn');
  const resetBtn = document.getElementById('resetBtn');

  // Overlays & Stats
  const processingOverlay = document.getElementById('processingOverlay');
  const processingStatusText = document.getElementById('processingStatusText');
  const latencyStat = document.getElementById('latencyStat');
  const dimStat = document.getElementById('dimStat');
  const modelStat = document.getElementById('modelStat');
  const zoomInBtn = document.getElementById('zoomInBtn');
  const zoomOutBtn = document.getElementById('zoomOutBtn');
  const zoomResetBtn = document.getElementById('zoomResetBtn');
  const zoomLevelText = document.getElementById('zoomLevelText');

  // Batch Elements
  const batchFileInput = document.getElementById('batchFileInput');
  const batchGrid = document.getElementById('batchGrid');
  const batchEmpty = document.getElementById('batchEmpty');
  const downloadBatchZipBtn = document.getElementById('downloadBatchZipBtn');
  const clearBatchBtn = document.getElementById('clearBatchBtn');
  let batchItems = [];

  // Monitor Elements
  const logsTableBody = document.getElementById('logsTableBody');
  const codeSnippetContent = document.getElementById('codeSnippetContent');
  const codeTabs = document.querySelectorAll('.code-tab');
  const copyCodeBtn = document.getElementById('copyCodeBtn');

  // --- 1. Tab Navigation ---
  navTabs.forEach(tab => {
    tab.addEventListener('click', () => {
      navTabs.forEach(t => t.classList.remove('active'));
      tabContents.forEach(c => c.classList.remove('active'));

      tab.classList.add('active');
      const tabId = `tab-${tab.dataset.tab}`;
      document.getElementById(tabId)?.classList.add('active');
      activeTab = tab.dataset.tab;

      if (activeTab === 'monitor') {
        updateCodeSnippet();
        fetchLogs();
      }
    });
  });

  // --- 2. Model Hints ---
  const modelHints = {
    'isnet-anime': 'Gold-standard model trained specifically for 2D illustrations, anime art, and characters with props (~60ms).',
    'birefnet-lite': 'High-speed bilateral reference model optimized for general photos and products (~90ms).',
    'rmbg-1.4': 'Ultra-fast production model matching Kreeatif app engine (~50ms).'
  };

  modelSelect.addEventListener('change', () => {
    if (modelHint) {
      modelHint.textContent = modelHints[modelSelect.value] || '';
    }
    if (currentRawFile) {
      processCurrentFile();
    }
  });

  // --- 3. Edge Refinement Toggles ---
  refineEdgesToggle.addEventListener('change', () => {
    defringeGroup.style.opacity = refineEdgesToggle.checked ? '1' : '0.4';
    defringeSlider.disabled = !refineEdgesToggle.checked;
    if (currentRawFile) processCurrentFile();
  });

  cleanArtifactsToggle?.addEventListener('change', () => {
    if (currentRawFile) processCurrentFile();
  });

  defringeSlider.addEventListener('input', () => {
    defringeVal.textContent = defringeSlider.value;
  });

  defringeSlider.addEventListener('change', () => {
    if (currentRawFile) processCurrentFile();
  });

  // --- 4. Background Preview Switcher ---
  bgOptBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      bgOptBtns.forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      const bg = btn.dataset.bg;
      if (bg === 'transparent') {
        canvasBgLayer.style.background = 'repeating-conic-gradient(#273142 0% 25%, #18202f 0% 50%) 50% / 18px 18px';
      } else {
        canvasBgLayer.style.background = bg;
      }
    });
  });

  customColorPicker.addEventListener('input', (e) => {
    bgOptBtns.forEach(b => b.classList.remove('active'));
    canvasBgLayer.style.background = e.target.value;
  });

  // --- 5. Drag & Drop and Clipboard Listeners ---
  ['dragenter', 'dragover'].forEach(eventName => {
    studioDropzone.addEventListener(eventName, (e) => {
      e.preventDefault();
      e.stopPropagation();
      studioDropzone.classList.add('dragover');
    });
  });

  ['dragleave', 'drop'].forEach(eventName => {
    studioDropzone.addEventListener(eventName, (e) => {
      e.preventDefault();
      e.stopPropagation();
      studioDropzone.classList.remove('dragover');
    });
  });

  studioDropzone.addEventListener('drop', (e) => {
    const dt = e.dataTransfer;
    const files = dt.files;
    if (files && files.length > 0) {
      handleFileSelected(files[0]);
    }
  });

  fileInput.addEventListener('change', (e) => {
    if (e.target.files && e.target.files.length > 0) {
      handleFileSelected(e.target.files[0]);
    }
  });

  // Clipboard Paste (Ctrl+V anywhere in window)
  window.addEventListener('paste', (e) => {
    const items = (e.clipboardData || e.originalEvent.clipboardData).items;
    for (const item of items) {
      if (item.type.indexOf('image') !== -1) {
        const blob = item.getAsFile();
        if (blob) {
          handleFileSelected(blob);
          break;
        }
      }
    }
  });

  const sizerImg = document.getElementById('sizerImg');
  const origLayer = document.getElementById('origLayer');

  function handleFileSelected(file) {
    if (!file.type.startsWith('image/')) {
      alert('Please select a valid image file (PNG, JPG, WebP, etc.)');
      return;
    }

    currentRawFile = file;
    if (currentOrigBlobUrl) URL.revokeObjectURL(currentOrigBlobUrl);
    currentOrigBlobUrl = URL.createObjectURL(file);

    sizerImg.src = currentOrigBlobUrl;
    origImg.src = currentOrigBlobUrl;
    emptyViewport.style.display = 'none';
    comparisonContainer.style.display = 'flex';

    downloadBtn.disabled = false;
    copyClipboardBtn.disabled = false;
    resetBtn.disabled = false;

    processCurrentFile();
  }

  const dlProgressWrap = document.getElementById('dlProgressWrap');
  const dlProgressBar = document.getElementById('dlProgressBar');
  const processingSubText = document.getElementById('processingSubText');
  let isProcessing = false;

  // --- 6. Process Background Removal API Call ---
  async function processCurrentFile() {
    if (!currentRawFile || isProcessing) return;
    isProcessing = true;

    processingOverlay.style.display = 'flex';
    dlProgressWrap.style.display = 'none';
    dlProgressBar.style.width = '0%';
    processingStatusText.textContent = `Preparing ${modelSelect.options[modelSelect.selectedIndex].text}...`;
    processingSubText.textContent = 'Initializing GPU neural session...';

    // Poll download progress if model is downloading for the first time
    const pollInterval = setInterval(async () => {
      try {
        const resp = await fetch('/api/models');
        if (!resp.ok) return;
        const data = await resp.json();
        const activeModel = data.models.find(m => m.id === modelSelect.value);
        if (activeModel && activeModel.progress && activeModel.progress.percent < 100) {
          dlProgressWrap.style.display = 'block';
          dlProgressBar.style.width = `${activeModel.progress.percent}%`;
          processingStatusText.textContent = `Downloading ${activeModel.name}`;
          processingSubText.textContent = activeModel.progress.status;
        } else if (activeModel && activeModel.downloaded) {
          dlProgressWrap.style.display = 'none';
          processingStatusText.textContent = `Processing on GPU with ${activeModel.name}...`;
          processingSubText.textContent = 'Applying neural segmentation & Hermite edge smoothing...';
        }
      } catch(e) {}
    }, 400);

    const formData = new FormData();
    formData.append('file', currentRawFile);
    formData.append('model', modelSelect.value);
    formData.append('refine_edges', refineEdgesToggle.checked);
    formData.append('clean_artifacts', cleanArtifactsToggle ? cleanArtifactsToggle.checked : true);
    formData.append('defringe_low', defringeSlider.value);
    formData.append('solid_high', '238');

    try {
      const resp = await fetch('/api/remove-bg?format=base64', {
        method: 'POST',
        body: formData
      });

      if (!resp.ok) {
        const errData = await resp.json().catch(() => ({}));
        throw new Error(errData.detail || `Server error (HTTP ${resp.status})`);
      }

      const data = await resp.json();
      currentResultBase64 = data.image_base64;
      currentMaskBase64 = data.mask_base64;

      resultImg.src = currentResultBase64;
      latencyStat.textContent = `⚡ ${data.latency_ms} ms`;
      dimStat.textContent = `${data.width}x${data.height}`;
      modelStat.textContent = data.model_used.toUpperCase();

      // Reset split slider to middle
      setSplitPosition(50);

    } catch (err) {
      console.error('Failed to remove background:', err);
      alert(`Background removal failed: ${err.message}`);
    } finally {
      clearInterval(pollInterval);
      processingOverlay.style.display = 'none';
      isProcessing = false;
      fetchLogs();
    }
  }

  // --- 7. Interactive Split Slider ---
  function setSplitPosition(pct) {
    pct = Math.max(0, Math.min(100, pct));
    splitSlider.style.left = `${pct}%`;
    origLayer.style.clipPath = `polygon(0 0, ${pct}% 0, ${pct}% 100%, 0 100%)`;
    resultLayer.style.clipPath = `polygon(${pct}% 0, 100% 0, 100% 100%, ${pct}% 100%)`;
  }

  function handleSplitPointer(clientX) {
    const rect = canvasWrapper.getBoundingClientRect();
    if (!rect.width) return;
    const offsetX = clientX - rect.left;
    const pct = (offsetX / rect.width) * 100;
    setSplitPosition(pct);
  }

  splitSlider.addEventListener('mousedown', (e) => {
    isDraggingSlider = true;
    e.preventDefault();
  });

  canvasWrapper.addEventListener('mousedown', (e) => {
    isDraggingSlider = true;
    handleSplitPointer(e.clientX);
  });

  window.addEventListener('mouseup', () => {
    isDraggingSlider = false;
  });

  window.addEventListener('mousemove', (e) => {
    if (!isDraggingSlider) return;
    handleSplitPointer(e.clientX);
  });

  // Touch support for split slider
  splitSlider.addEventListener('touchstart', (e) => {
    isDraggingSlider = true;
  }, { passive: true });

  canvasWrapper.addEventListener('touchstart', (e) => {
    isDraggingSlider = true;
    if (e.touches[0]) handleSplitPointer(e.touches[0].clientX);
  }, { passive: true });

  window.addEventListener('touchend', () => {
    isDraggingSlider = false;
  });

  window.addEventListener('touchmove', (e) => {
    if (!isDraggingSlider || !e.touches[0]) return;
    handleSplitPointer(e.touches[0].clientX);
  }, { passive: true });

  // --- 8. Zoom Controls ---
  function applyZoom() {
    canvasWrapper.style.transform = `scale(${currentZoom})`;
    zoomLevelText.textContent = `${Math.round(currentZoom * 100)}%`;
  }

  zoomInBtn.addEventListener('click', () => {
    currentZoom = Math.min(3.0, currentZoom + 0.2);
    applyZoom();
  });

  zoomOutBtn.addEventListener('click', () => {
    currentZoom = Math.max(0.4, currentZoom - 0.2);
    applyZoom();
  });

  zoomResetBtn.addEventListener('click', () => {
    currentZoom = 1.0;
    applyZoom();
  });

  // --- 8. Download / Export Handlers ---
  downloadBtn.addEventListener('click', async () => {
    if (!currentResultBase64) return;
    const defaultFilename = `removed_${currentRawFile ? currentRawFile.name.replace(/\.[^/.]+$/, '') : 'subject'}.png`;

    // 1. Native Windows Desktop Save Dialog (in pywebview / .exe)
    if (window.pywebview && window.pywebview.api && window.pywebview.api.save_image_dialog) {
      try {
        const res = await window.pywebview.api.save_image_dialog(currentResultBase64, defaultFilename);
        if (res && res.success) {
          const originalHTML = downloadBtn.innerHTML;
          downloadBtn.innerHTML = `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="20 6 9 17 4 12"/></svg> Saved!`;
          setTimeout(() => { downloadBtn.innerHTML = originalHTML; }, 2000);
          return;
        } else if (res && res.cancelled) {
          return; // User cancelled
        }
      } catch (err) {
        console.warn('Native dialog error, falling back to HTTP download:', err);
      }
    }

    // 2. Browser Attachment Download Fallback
    try {
      const resp = await fetch('/api/download-image', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          image_base64: currentResultBase64
        })
      });

      if (!resp.ok) throw new Error('Download request failed');

      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = defaultFilename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) {
      // Direct Data URL anchor fallback
      const a = document.createElement('a');
      a.href = currentResultBase64;
      a.download = defaultFilename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
    }
  });

  copyClipboardBtn.addEventListener('click', async () => {
    if (!currentResultBase64) return;
    try {
      const res = await fetch(currentResultBase64);
      const blob = await res.blob();
      await navigator.clipboard.write([
        new ClipboardItem({ 'image/png': blob })
      ]);
      const originalHTML = copyClipboardBtn.innerHTML;
      copyClipboardBtn.innerHTML = `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="20 6 9 17 4 12"/></svg> Copied!`;
      setTimeout(() => { copyClipboardBtn.innerHTML = originalHTML; }, 2000);
    } catch (err) {
      alert('Failed to copy to clipboard: ' + err);
    }
  });

  resetBtn.addEventListener('click', () => {
    currentRawFile = null;
    currentResultBase64 = null;
    origImg.src = '';
    resultImg.src = '';
    emptyViewport.style.display = 'flex';
    comparisonContainer.style.display = 'none';
    downloadBtn.disabled = true;
    copyClipboardBtn.disabled = true;
    resetBtn.disabled = true;
    fileInput.value = '';
  });

  // --- 10. Batch Processing ---
  batchFileInput.addEventListener('change', async (e) => {
    const files = Array.from(e.target.files || []);
    if (!files.length) return;

    batchEmpty.style.display = 'none';
    downloadBatchZipBtn.disabled = false;
    clearBatchBtn.disabled = false;

    for (const file of files) {
      const itemCard = document.createElement('div');
      itemCard.className = 'batch-item-card';
      itemCard.innerHTML = `
        <div class="batch-thumb-wrapper">
          <div class="spinner-ring" style="width: 28px; height: 28px; border-width: 3px;"></div>
        </div>
        <div class="batch-item-meta">
          <span class="batch-item-name" title="${file.name}">${file.name}</span>
          <span class="batch-item-status">Queued in GPU worker...</span>
        </div>
      `;
      batchGrid.appendChild(itemCard);

      // Async process each
      processBatchFile(file, itemCard);
    }
  });

  async function processBatchFile(file, cardElement) {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('model', modelSelect.value);
    formData.append('refine_edges', 'true');

    try {
      const resp = await fetch('/api/remove-bg?format=base64', {
        method: 'POST',
        body: formData
      });
      const data = await resp.json();

      const thumbWrapper = cardElement.querySelector('.batch-thumb-wrapper');
      thumbWrapper.innerHTML = `<img src="${data.image_base64}" alt="${file.name}">`;

      const statusEl = cardElement.querySelector('.batch-item-status');
      statusEl.textContent = `✓ Done (${data.latency_ms} ms)`;
      statusEl.style.color = 'var(--success)';

      // Add single download btn
      const dlLink = document.createElement('button');
      dlLink.className = 'btn btn-secondary';
      dlLink.style.padding = '4px 8px';
      dlLink.style.fontSize = '0.75rem';
      dlLink.textContent = 'Save PNG';
      dlLink.onclick = async () => {
        const defaultFilename = `removed_${file.name.replace(/\.[^/.]+$/, '')}.png`;
        if (window.pywebview && window.pywebview.api && window.pywebview.api.save_image_dialog) {
          try {
            await window.pywebview.api.save_image_dialog(data.image_base64, defaultFilename);
            return;
          } catch(e) {}
        }
        const a = document.createElement('a');
        a.download = defaultFilename;
        a.href = data.image_base64;
        a.click();
      };
      cardElement.appendChild(dlLink);
      batchItems.push({ file, data });

    } catch (err) {
      const statusEl = cardElement.querySelector('.batch-item-status');
      statusEl.textContent = `✗ Failed: ${err.message}`;
      statusEl.style.color = 'var(--danger)';
    }
  }

  downloadBatchZipBtn.addEventListener('click', async () => {
    if (!batchItems.length) return;
    const formData = new FormData();
    batchItems.forEach(item => {
      formData.append('files', item.file);
    });
    formData.append('as_zip', 'true');
    formData.append('model', modelSelect.value);

    downloadBatchZipBtn.textContent = 'Generating ZIP...';
    try {
      const resp = await fetch('/api/remove-bg-batch', {
        method: 'POST',
        body: formData
      });
      const blob = await resp.blob();

      if (window.pywebview && window.pywebview.api && window.pywebview.api.save_zip_dialog) {
        const reader = new FileReader();
        reader.readAsDataURL(blob);
        reader.onloadend = async () => {
          await window.pywebview.api.save_zip_dialog(reader.result, 'removed_backgrounds_batch.zip');
        };
        return;
      }

      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = 'removed_backgrounds_batch.zip';
      a.click();
    } catch (e) {
      alert('Failed to generate ZIP: ' + e);
    } finally {
      downloadBatchZipBtn.innerHTML = `
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="15"/></svg>
        Download All (ZIP)`;
    }
  });

  clearBatchBtn.addEventListener('click', () => {
    batchGrid.innerHTML = '';
    batchGrid.appendChild(batchEmpty);
    batchEmpty.style.display = 'flex';
    batchItems = [];
    downloadBatchZipBtn.disabled = true;
    clearBatchBtn.disabled = true;
    batchFileInput.value = '';
  });

  // --- 11. API Monitor & Queue Management Modal ---
  const queuePill = document.getElementById('queuePill');
  const queueModal = document.getElementById('queueModal');
  const modalCloseBtn = document.getElementById('modalCloseBtn');
  const modalClearQueueBtn = document.getElementById('modalClearQueueBtn');
  const queueJobsList = document.getElementById('queueJobsList');
  let queuePollInterval = null;

  queuePill.addEventListener('click', () => {
    queueModal.style.display = 'flex';
    fetchQueueModalData();
    if (!queuePollInterval) {
      queuePollInterval = setInterval(fetchQueueModalData, 1000);
    }
  });

  modalCloseBtn.addEventListener('click', () => {
    queueModal.style.display = 'none';
    if (queuePollInterval) {
      clearInterval(queuePollInterval);
      queuePollInterval = null;
    }
  });

  queueModal.addEventListener('click', (e) => {
    if (e.target === queueModal) {
      queueModal.style.display = 'none';
      if (queuePollInterval) {
        clearInterval(queuePollInterval);
        queuePollInterval = null;
      }
    }
  });

  async function fetchQueueModalData() {
    try {
      const resp = await fetch('/api/queue');
      if (!resp.ok) return;
      const data = await resp.json();

      const allJobs = [...(data.active || []), ...(data.queued || [])];

      if (!allJobs.length) {
        queueJobsList.innerHTML = `
          <div class="queue-empty-state">
            <span class="status-dot" style="background: var(--success); width: 12px; height: 12px;"></span>
            <p>GPU worker queue is currently idle. No active or pending tasks.</p>
          </div>
        `;
        return;
      }

      queueJobsList.innerHTML = allJobs.map(job => `
        <div class="queue-job-item">
          <div class="job-meta-left">
            <div class="job-title-row">
              <span class="job-id">${job.job_id}</span>
              <span class="job-status-tag ${job.status === 'running' ? 'job-status-running' : 'job-status-queued'}">${job.status}</span>
              <span style="font-size:0.75rem; color: var(--accent); font-weight:700;">${job.model}</span>
            </div>
            <div class="job-details-row">
              <span>Client: ${job.client}</span>
              <span>Endpoint: ${job.endpoint}</span>
              <span>Started: ${job.created_at}</span>
              <span>⏱ ${job.elapsed_sec}s</span>
            </div>
          </div>
          <button class="btn-cancel-job" onclick="cancelSpecificJob('${job.job_id}')" title="Cancel this job">
            Cancel ✕
          </button>
        </div>
      `).join('');

    } catch (e) {}
  }

  window.cancelSpecificJob = async (jobId) => {
    try {
      const resp = await fetch(`/api/queue/${jobId}`, { method: 'DELETE' });
      const res = await resp.json();
      fetchQueueModalData();
      fetchSystemStatus();
    } catch(e) {
      alert('Failed to cancel job: ' + e);
    }
  };

  modalClearQueueBtn.addEventListener('click', async () => {
    try {
      const resp = await fetch('/api/queue/clear', { method: 'POST' });
      const res = await resp.json();
      fetchQueueModalData();
      fetchSystemStatus();
    } catch(e) {
      alert('Failed to clear queue: ' + e);
    }
  });

  async function fetchSystemStatus() {
    try {
      const resp = await fetch('/api/status');
      if (!resp.ok) return;
      const data = await resp.json();

      // GPU status
      if (data.gpu_info && data.gpu_info.has_gpu) {
        gpuStatusText.textContent = `⚡ RTX 50-Series DirectML (${data.gpu_info.active_provider})`;
      } else {
        gpuStatusText.textContent = `CPU Standard Mode`;
      }

      // Queue status
      queueValue.textContent = `${data.metrics.active_jobs} active / ${data.metrics.queued_jobs} queued`;
    } catch (e) {
      // quiet fail on disconnect
    }
  }

  async function fetchLogs() {
    try {
      const resp = await fetch('/api/logs');
      if (!resp.ok) return;
      const data = await resp.json();

      if (!data.logs || !data.logs.length) {
        logsTableBody.innerHTML = `<tr><td colspan="7" class="empty-table">No API requests recorded yet. Incoming backend requests will appear here live.</td></tr>`;
        return;
      }

      logsTableBody.innerHTML = data.logs.map(log => `
        <tr>
          <td>${log.timestamp}</td>
          <td><span style="color: ${log.method === 'POST' ? 'var(--accent)' : 'var(--text-muted)'}; font-weight:700;">${log.method}</span></td>
          <td>${log.path}</td>
          <td><span style="color: ${log.status_code === 200 ? 'var(--success)' : 'var(--danger)'}; font-weight:700;">${log.status_code}</span></td>
          <td>${log.latency_ms} ms</td>
          <td>${log.client}</td>
          <td style="color: var(--text-dim);">${log.model} (${log.extra})</td>
        </tr>
      `).join('');
    } catch (e) {}
  }

  // Poll system status & logs periodically
  setInterval(fetchSystemStatus, 3000);
  setInterval(() => {
    if (activeTab === 'monitor') fetchLogs();
  }, 2000);
  fetchSystemStatus();

  // --- 12. Code Generator Snippets ---
  const codeSnippets = {
    nodejs: `// Node.js (Axios / Fetch) - Remove Background via REST API
const fs = require('fs');
const axios = require('axios');
const FormData = require('form-data');

async function removeBackground() {
  const form = new FormData();
  form.append('file', fs.createReadStream('input.jpg'));
  form.append('model', 'rmbg-2.0'); // 'rmbg-2.0' (Ultra) or 'rmbg-1.4' (Fast)
  form.append('refine_edges', 'true');

  const response = await axios.post('http://localhost:8000/api/remove-bg', form, {
    headers: form.getHeaders(),
    responseType: 'arraybuffer'
  });

  fs.writeFileSync('output_transparent.png', response.data);
  console.log('Background removed in ' + response.headers['x-process-time-ms'] + 'ms');
}

removeBackground();`,

    python: `# Python (Requests) - Remove Background via REST API
import requests

def remove_background(image_path: str, output_path: str = "output.png"):
    url = "http://localhost:8000/api/remove-bg"
    files = {"file": open(image_path, "rb")}
    data = {
        "model": "rmbg-2.0",       # 'rmbg-2.0' (Ultra) or 'rmbg-1.4' (Fast)
        "refine_edges": True,       # Sub-pixel Hermite smoothing
        "defringe_low": 12
    }

    response = requests.post(url, files=files, data=data)
    response.raise_for_status()

    with open(output_path, "wb") as f:
        f.write(response.content)
    
    print(f"Done! Processed in {response.headers.get('X-Process-Time-Ms')} ms")

remove_background("input.jpg")`,

    curl: `# cURL Command Line Call
curl -X POST "http://localhost:8000/api/remove-bg" \\
  -F "file=@input.jpg" \\
  -F "model=rmbg-2.0" \\
  -F "refine_edges=true" \\
  -o "output_transparent.png"`,

    csharp: `// C# (.NET HttpClient) - Remove Background
using System;
using System.IO;
using System.Net.Http;
using System.Threading.Tasks;

class Program {
    static async Task Main() {
        using var client = new HttpClient();
        using var form = new MultipartFormDataContent();
        using var fileStream = File.OpenRead("input.jpg");
        
        form.Add(new StreamContent(fileStream), "file", "input.jpg");
        form.Add(new StringContent("rmbg-2.0"), "model");
        form.Add(new StringContent("true"), "refine_edges");

        var response = await client.PostAsync("http://localhost:8000/api/remove-bg", form);
        response.EnsureSuccessStatusCode();

        var bytes = await response.Content.ReadAsByteArrayAsync();
        await File.WriteAllBytesAsync("output_transparent.png", bytes);
        Console.WriteLine("Background removed successfully!");
    }
}`,

    php: `<?php
// PHP cURL - Remove Background
$ch = curl_init();
$cfile = new CURLFile('input.jpg', 'image/jpeg', 'input.jpg');

$data = [
    'file' => $cfile,
    'model' => 'rmbg-2.0',
    'refine_edges' => 'true'
];

curl_setopt($ch, CURLOPT_URL, 'http://localhost:8000/api/remove-bg');
curl_setopt($ch, CURLOPT_POST, 1);
curl_setopt($ch, CURLOPT_POSTFIELDS, $data);
curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);

$result = curl_exec($ch);
curl_close($ch);

file_put_contents('output_transparent.png', $result);
echo "Background removed successfully!";
?>`
  };

  function updateCodeSnippet() {
    codeSnippetContent.textContent = codeSnippets[activeCodeLang] || codeSnippets.nodejs;
  }

  codeTabs.forEach(tab => {
    tab.addEventListener('click', () => {
      codeTabs.forEach(t => t.classList.remove('active'));
      tab.classList.add('active');
      activeCodeLang = tab.dataset.lang;
      updateCodeSnippet();
    });
  });

  copyCodeBtn.addEventListener('click', () => {
    navigator.clipboard.writeText(codeSnippetContent.textContent).then(() => {
      copyCodeBtn.textContent = '✓ Copied!';
      setTimeout(() => {
        copyCodeBtn.innerHTML = `
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
          Copy Snippet`;
      }, 1800);
    });
  });

  updateCodeSnippet();
});
