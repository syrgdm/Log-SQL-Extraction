/**
 * 日志SQL提取工具 - 前端主脚本
 * 
 * 实现三栏式交互界面，支持文本粘贴和文件上传
 */

// 全局状态
const state = {
    currentTab: 'text',
    extractMode: 'manual',
    uploadedFile: null,
    extractResults: [],
    isProcessing: false
};

// DOM 元素缓存
const elements = {};

/**
 * 初始化应用
 */
document.addEventListener('DOMContentLoaded', () => {
    cacheElements();
    bindEvents();
    loadHistory();
});

/**
 * 缓存DOM元素引用
 */
function cacheElements() {
    // 输入区
    elements.logInput = document.getElementById('log-input');
    elements.inputStats = document.getElementById('input-stats');
    elements.clearBtn = document.getElementById('clear-btn');
    elements.fileInput = document.getElementById('file-input');
    elements.fileUploadArea = document.getElementById('file-upload-area');
    elements.fileInfo = document.getElementById('file-info');
    elements.fileName = document.getElementById('file-name');
    elements.fileSize = document.getElementById('file-size');
    elements.removeFileBtn = document.getElementById('remove-file-btn');
    
    // 标签页
    elements.tabBtns = document.querySelectorAll('.tab-btn');
    elements.tabContents = document.querySelectorAll('.tab-content');
    
    // 配置区
    elements.modeRadios = document.querySelectorAll('input[name="extract-mode"]');
    elements.manualConfig = document.getElementById('manual-config');
    elements.aiConfig = document.getElementById('ai-config');
    elements.matchPrefixes = document.getElementById('match-prefixes');
    elements.sqlStartPrefix = document.getElementById('sql-start-prefix');
    elements.paramPrefix = document.getElementById('param-prefix');
    elements.redundantFilters = document.getElementById('redundant-filters');
    elements.sqlEndMarkers = document.getElementById('sql-end-markers');
    elements.enableParamReplace = document.getElementById('enable-param-replace');
    elements.aiApiKey = document.getElementById('ai-api-key');
    elements.aiModel = document.getElementById('ai-model');
    elements.aiAutoFallback = document.getElementById('ai-auto-fallback');
    elements.enableDeduplication = document.getElementById('enable-deduplication');
    elements.enableFormat = document.getElementById('enable-format');
    
    // 操作按钮
    elements.extractBtn = document.getElementById('extract-btn');
    elements.copyAllBtn = document.getElementById('copy-all-btn');
    elements.exportBtn = document.getElementById('export-btn');
    
    // 输出区
    elements.statsBar = document.getElementById('stats-bar');
    elements.totalCount = document.getElementById('total-count');
    elements.uniqueCount = document.getElementById('unique-count');
    elements.processingTime = document.getElementById('processing-time');
    elements.usedMode = document.getElementById('used-mode');
    elements.resultsContainer = document.getElementById('results-container');
    
    // 遮罩和提示
    elements.loadingOverlay = document.getElementById('loading-overlay');
    elements.toast = document.getElementById('toast');
}

/**
 * 绑定事件处理
 */
function bindEvents() {
    // 标签页切换
    elements.tabBtns.forEach(btn => {
        btn.addEventListener('click', () => switchTab(btn.dataset.tab));
    });
    
    // 文本输入统计
    elements.logInput.addEventListener('input', updateInputStats);
    elements.clearBtn.addEventListener('click', clearInput);
    
    // 文件上传
    elements.fileUploadArea.addEventListener('click', () => elements.fileInput.click());
    elements.fileUploadArea.addEventListener('dragover', handleDragOver);
    elements.fileUploadArea.addEventListener('dragleave', handleDragLeave);
    elements.fileUploadArea.addEventListener('drop', handleDrop);
    elements.fileInput.addEventListener('change', handleFileSelect);
    elements.removeFileBtn.addEventListener('click', removeFile);
    
    // 提取模式切换
    elements.modeRadios.forEach(radio => {
        radio.addEventListener('change', () => switchMode(radio.value));
    });
    
    // 提取按钮
    elements.extractBtn.addEventListener('click', startExtraction);
    
    // 输出操作
    elements.copyAllBtn.addEventListener('click', copyAllSQL);
    elements.exportBtn.addEventListener('click', exportSQL);
    
    // 配置变更自动保存
    const configInputs = document.querySelectorAll('#manual-config input, #ai-config input, #ai-config select');
    configInputs.forEach(input => {
        input.addEventListener('change', saveConfig);
    });
}

/**
 * 切换标签页
 */
function switchTab(tab) {
    state.currentTab = tab;
    
    elements.tabBtns.forEach(btn => {
        btn.classList.toggle('active', btn.dataset.tab === tab);
    });
    
    elements.tabContents.forEach(content => {
        content.classList.toggle('active', content.id === `${tab}-tab`);
    });
}

/**
 * 更新输入统计
 */
function updateInputStats() {
    const length = elements.logInput.value.length;
    elements.inputStats.textContent = `${length} 字符`;
}

/**
 * 清空输入
 */
function clearInput() {
    elements.logInput.value = '';
    updateInputStats();
    showToast('已清空输入', 'success');
}

/**
 * 拖拽处理
 */
function handleDragOver(e) {
    e.preventDefault();
    elements.fileUploadArea.classList.add('dragover');
}

function handleDragLeave(e) {
    e.preventDefault();
    elements.fileUploadArea.classList.remove('dragover');
}

function handleDrop(e) {
    e.preventDefault();
    elements.fileUploadArea.classList.remove('dragover');
    
    const files = e.dataTransfer.files;
    if (files.length > 0) {
        handleFile(files[0]);
    }
}

/**
 * 文件选择处理
 */
function handleFileSelect(e) {
    const file = e.target.files[0];
    if (file) {
        handleFile(file);
    }
}

/**
 * 处理文件
 */
function handleFile(file) {
    // 验证文件类型
    const validTypes = ['text/plain', 'application/octet-stream'];
    const validExtensions = ['.txt', '.log'];
    const extension = file.name.substring(file.name.lastIndexOf('.')).toLowerCase();
    
    if (!validExtensions.includes(extension)) {
        showToast('仅支持 .txt 和 .log 文件', 'error');
        return;
    }
    
    // 验证文件大小 (100MB)
    if (file.size > 100 * 1024 * 1024) {
        showToast('文件大小不能超过 100MB', 'error');
        return;
    }
    
    state.uploadedFile = file;
    
    // 显示文件信息
    elements.fileName.textContent = file.name;
    elements.fileSize.textContent = formatFileSize(file.size);
    elements.fileInfo.style.display = 'flex';
    
    showToast(`已选择文件: ${file.name}`, 'success');
}

/**
 * 移除文件
 */
function removeFile(e) {
    e.stopPropagation();
    state.uploadedFile = null;
    elements.fileInput.value = '';
    elements.fileInfo.style.display = 'none';
}

/**
 * 格式化文件大小
 */
function formatFileSize(bytes) {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

/**
 * 切换提取模式
 */
function switchMode(mode) {
    state.extractMode = mode;
    
    if (mode === 'manual') {
        elements.manualConfig.style.display = 'block';
        elements.aiConfig.style.display = 'none';
    } else {
        elements.manualConfig.style.display = 'none';
        elements.aiConfig.style.display = 'block';
    }
}

/**
 * 开始提取
 */
async function startExtraction() {
    if (state.isProcessing) return;
    
    // 验证输入
    if (state.currentTab === 'text') {
        if (!elements.logInput.value.trim()) {
            showToast('请输入日志内容', 'error');
            return;
        }
    } else {
        if (!state.uploadedFile) {
            showToast('请选择文件', 'error');
            return;
        }
    }
    
    // AI模式验证API Key
    if (state.extractMode === 'auto' && !elements.aiApiKey.value.trim()) {
        showToast('请输入 OpenAI API Key', 'error');
        return;
    }
    
    state.isProcessing = true;
    showLoading(true);
    
    try {
        let response;
        
        if (state.currentTab === 'text') {
            response = await extractFromText();
        } else {
            response = await extractFromFile();
        }
        
        if (response.success) {
            state.extractResults = response.results;
            displayResults(response);
            saveHistory();
            showToast(`成功提取 ${response.total_count} 条SQL`, 'success');
        } else {
            showToast(response.message, 'error');
        }
    } catch (error) {
        showToast('提取失败: ' + error.message, 'error');
        console.error('提取错误:', error);
    } finally {
        state.isProcessing = false;
        showLoading(false);
    }
}

/**
 * 从文本提取
 */
async function extractFromText() {
    const config = buildConfig();
    
    const response = await fetch('/api/extract', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify({
            mode: state.extractMode,
            text: elements.logInput.value,
            manual_config: config.manual,
            ai_config: config.ai,
            enable_deduplication: elements.enableDeduplication.checked,
            enable_format: elements.enableFormat.checked
        })
    });
    
    return await response.json();
}

/**
 * 从文件提取
 */
async function extractFromFile() {
    const formData = new FormData();
    formData.append('file', state.uploadedFile);
    formData.append('mode', state.extractMode);
    formData.append('match_prefixes', elements.matchPrefixes.value);
    formData.append('sql_start_prefix', elements.sqlStartPrefix.value);
    formData.append('param_prefix', elements.paramPrefix.value);
    formData.append('redundant_filters', elements.redundantFilters.value);
    formData.append('sql_end_markers', elements.sqlEndMarkers.value);
    formData.append('enable_param_replace', elements.enableParamReplace.checked);
    formData.append('enable_deduplication', elements.enableDeduplication.checked);
    formData.append('enable_format', elements.enableFormat.checked);
    
    if (state.extractMode === 'auto') {
        formData.append('ai_api_key', elements.aiApiKey.value);
        formData.append('ai_model', elements.aiModel.value);
        formData.append('ai_auto_fallback', elements.aiAutoFallback.checked);
    }
    
    const response = await fetch('/api/extract/file', {
        method: 'POST',
        body: formData
    });
    
    return await response.json();
}

/**
 * 构建配置对象
 */
function buildConfig() {
    const manual = {
        match_prefixes: elements.matchPrefixes.value.split(',').map(s => s.trim()).filter(s => s),
        sql_start_prefix: elements.sqlStartPrefix.value || null,
        param_prefix: elements.paramPrefix.value,
        redundant_filters: elements.redundantFilters.value.split(',').map(s => s.trim()).filter(s => s),
        sql_end_markers: elements.sqlEndMarkers.value.split(',').map(s => s.trim()).filter(s => s),
        enable_param_replace: elements.enableParamReplace.checked
    };
    
    const ai = state.extractMode === 'auto' ? {
        api_key: elements.aiApiKey.value,
        model: elements.aiModel.value,
        auto_fallback: elements.aiAutoFallback.checked
    } : null;
    
    return { manual, ai };
}

/**
 * 显示结果
 */
function displayResults(data) {
    // 更新统计
    elements.statsBar.style.display = 'flex';
    elements.totalCount.textContent = `提取: ${data.total_count} 条`;
    elements.uniqueCount.textContent = `去重: ${data.unique_count} 条`;
    elements.processingTime.textContent = `耗时: ${data.processing_time_ms}ms`;
    elements.usedMode.textContent = `模式: ${data.used_mode === 'auto' ? 'AI' : '规则'}`;
    
    // 启用操作按钮
    elements.copyAllBtn.disabled = data.total_count === 0;
    elements.exportBtn.disabled = data.total_count === 0;
    
    // 渲染结果列表
    if (data.results.length === 0) {
        elements.resultsContainer.innerHTML = `
            <div class="empty-state">
                <div class="empty-icon">🔍</div>
                <p>未找到SQL语句</p>
                <p class="empty-hint">请检查输入日志格式或调整提取配置</p>
            </div>
        `;
        return;
    }
    
    const html = data.results.map((result, index) => createResultCard(result, index)).join('');
    elements.resultsContainer.innerHTML = html;
}

/**
 * 创建结果卡片
 */
function createResultCard(result, index) {
    const sqlDisplay = result.replaced_sql || result.formatted_sql || result.original_sql;
    const paramsDisplay = result.params ? JSON.stringify(result.params) : '无';
    
    return `
        <div class="sql-result-card">
            <div class="sql-result-header">
                <span class="sql-result-index">#${result.index}</span>
                <span class="sql-result-type ${result.sql_type.toLowerCase()}">
                    ${result.sql_type.toUpperCase()}
                </span>
            </div>
            <div class="sql-result-body">
                <pre class="sql-code">${escapeHtml(sqlDisplay)}</pre>
            </div>
            <div class="sql-result-footer">
                <span class="sql-result-params">参数: ${escapeHtml(paramsDisplay)}</span>
                <div class="sql-result-actions">
                    <button class="btn btn-small btn-secondary" onclick="copySQL(${index})">
                        复制
                    </button>
                </div>
            </div>
        </div>
    `;
}

/**
 * 复制单条SQL
 */
function copySQL(index) {
    const result = state.extractResults[index];
    if (!result) return;
    
    const sql = result.replaced_sql || result.formatted_sql || result.original_sql;
    copyToClipboard(sql);
}

/**
 * 复制全部SQL
 */
function copyAllSQL() {
    if (state.extractResults.length === 0) return;
    
    const allSQL = state.extractResults.map(r => {
        return r.replaced_sql || r.formatted_sql || r.original_sql;
    }).join('\n\n');
    
    copyToClipboard(allSQL);
}

/**
 * 导出SQL文件
 */
async function exportSQL() {
    if (state.extractResults.length === 0) return;
    
    try {
        const response = await fetch('/api/export/sql', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(state.extractResults)
        });
        
        if (response.ok) {
            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `extracted_${new Date().getTime()}.sql`;
            document.body.appendChild(a);
            a.click();
            window.URL.revokeObjectURL(url);
            document.body.removeChild(a);
            showToast('导出成功', 'success');
        }
    } catch (error) {
        showToast('导出失败: ' + error.message, 'error');
    }
}

/**
 * 复制到剪贴板
 */
async function copyToClipboard(text) {
    try {
        await navigator.clipboard.writeText(text);
        showToast('已复制到剪贴板', 'success');
    } catch (err) {
        // 降级方案
        const textarea = document.createElement('textarea');
        textarea.value = text;
        document.body.appendChild(textarea);
        textarea.select();
        document.execCommand('copy');
        document.body.removeChild(textarea);
        showToast('已复制到剪贴板', 'success');
    }
}

/**
 * 显示/隐藏加载遮罩
 */
function showLoading(show) {
    elements.loadingOverlay.style.display = show ? 'flex' : 'none';
}

/**
 * 显示提示消息
 */
function showToast(message, type = 'info') {
    elements.toast.textContent = message;
    elements.toast.className = `toast ${type}`;
    elements.toast.classList.add('show');
    
    setTimeout(() => {
        elements.toast.classList.remove('show');
    }, 3000);
}

/**
 * HTML转义
 */
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

/**
 * 保存配置到 localStorage
 */
function saveConfig() {
    const config = {
        matchPrefixes: elements.matchPrefixes.value,
        sqlStartPrefix: elements.sqlStartPrefix.value,
        paramPrefix: elements.paramPrefix.value,
        redundantFilters: elements.redundantFilters.value,
        sqlEndMarkers: elements.sqlEndMarkers.value,
        enableParamReplace: elements.enableParamReplace.checked,
        enableDeduplication: elements.enableDeduplication.checked,
        enableFormat: elements.enableFormat.checked,
        aiModel: elements.aiModel.value,
        aiAutoFallback: elements.aiAutoFallback.checked
    };
    
    localStorage.setItem('sqlExtractorConfig', JSON.stringify(config));
}

/**
 * 加载配置
 */
function loadHistory() {
    // 加载配置
    const savedConfig = localStorage.getItem('sqlExtractorConfig');
    if (savedConfig) {
        try {
            const config = JSON.parse(savedConfig);
            elements.matchPrefixes.value = config.matchPrefixes || 'Logic SQL:,Actual SQL:';
            elements.sqlStartPrefix.value = config.sqlStartPrefix || '';
            elements.paramPrefix.value = config.paramPrefix || ':::';
            elements.redundantFilters.value = config.redundantFilters || '';
            elements.sqlEndMarkers.value = config.sqlEndMarkers || ';';
            elements.enableParamReplace.checked = config.enableParamReplace !== false;
            elements.enableDeduplication.checked = config.enableDeduplication === true;
            elements.enableFormat.checked = config.enableFormat !== false;
            elements.aiModel.value = config.aiModel || 'gpt-3.5-turbo';
            elements.aiAutoFallback.checked = config.aiAutoFallback !== false;
        } catch (e) {
            console.error('加载配置失败:', e);
        }
    }
}

/**
 * 保存历史记录
 */
function saveHistory() {
    // 保存输入内容（限制大小）
    const input = elements.logInput.value;
    if (input && input.length < 100000) {
        localStorage.setItem('sqlExtractorLastInput', input);
    }
}
