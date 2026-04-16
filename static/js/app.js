/**
 * 日志SQL提取工具 - 前端交互逻辑
 * 实现文件上传、日志提取、结果展示等功能
 */

// API基础URL
const API_BASE_URL = window.location.origin;

// 状态管理
const state = {
    mode: 'rule',
    fileContent: null,
    fileName: null,
    fileSize: null,
    results: [],
    history: []
};

// DOM元素
const elements = {
    // 输入区
    uploadArea: document.getElementById('uploadArea'),
    fileInput: document.getElementById('fileInput'),
    uploadInfo: document.getElementById('uploadInfo'),
    fileName: document.getElementById('fileName'),
    fileSize: document.getElementById('fileSize'),
    removeFileBtn: document.getElementById('removeFileBtn'),
    encoding: document.getElementById('encoding'),
    logInput: document.getElementById('logInput'),
    clearInputBtn: document.getElementById('clearInputBtn'),
    loadHistoryBtn: document.getElementById('loadHistoryBtn'),

    // 配置区
    ruleModeBtn: document.getElementById('ruleModeBtn'),
    aiModeBtn: document.getElementById('aiModeBtn'),
    aiConfig: document.getElementById('aiConfig'),
    ruleConfig: document.getElementById('ruleConfig'),
    
    // AI配置
    apiKey: document.getElementById('apiKey'),
    baseUrl: document.getElementById('baseUrl'),
    model: document.getElementById('model'),
    temperature: document.getElementById('temperature'),
    temperatureValue: document.getElementById('temperatureValue'),
    fallbackToRules: document.getElementById('fallbackToRules'),

    // 规则配置
    matchPrefixes: document.getElementById('matchPrefixes'),
    sqlStartPrefix: document.getElementById('sqlStartPrefix'),
    paramPrefix: document.getElementById('paramPrefix'),
    filterWords: document.getElementById('filterWords'),
    enableParamReplace: document.getElementById('enableParamReplace'),
    enableDedup: document.getElementById('enableDedup'),
    enableFormat: document.getElementById('enableFormat'),

    // 操作按钮
    extractBtn: document.getElementById('extractBtn'),

    // 输出区
    resultContainer: document.getElementById('resultContainer'),
    resultStats: document.getElementById('resultStats'),
    copyAllBtn: document.getElementById('copyAllBtn'),
    exportBtn: document.getElementById('exportBtn'),

    // 状态栏
    statusMessage: document.getElementById('statusMessage'),
    processingTime: document.getElementById('processingTime'),

    // 弹窗
    historyModal: document.getElementById('historyModal'),
    historyList: document.getElementById('historyList'),

    // 加载遮罩
    loadingOverlay: document.getElementById('loadingOverlay')
};

/**
 * 初始化应用
 */
function init() {
    loadHistory();
    bindEvents();
    loadSavedConfig();
}

/**
 * 绑定事件监听器
 */
function bindEvents() {
    // 文件上传
    elements.uploadArea.addEventListener('click', () => elements.fileInput.click());
    elements.fileInput.addEventListener('change', handleFileSelect);
    elements.uploadArea.addEventListener('dragover', handleDragOver);
    elements.uploadArea.addEventListener('dragleave', handleDragLeave);
    elements.uploadArea.addEventListener('drop', handleDrop);
    elements.removeFileBtn.addEventListener('click', removeFile);

    // 清空输入
    elements.clearInputBtn.addEventListener('click', clearInput);

    // 模式切换
    elements.ruleModeBtn.addEventListener('click', () => switchMode('rule'));
    elements.aiModeBtn.addEventListener('click', () => switchMode('ai'));

    // Temperature滑块
    elements.temperature.addEventListener('input', (e) => {
        elements.temperatureValue.textContent = e.target.value;
    });

    // 提取按钮
    elements.extractBtn.addEventListener('click', extractSQL);

    // 复制和导出
    elements.copyAllBtn.addEventListener('click', copyAllSQL);
    elements.exportBtn.addEventListener('click', exportSQL);

    // 历史记录
    elements.loadHistoryBtn.addEventListener('click', showHistoryModal);

    // 弹窗关闭
    elements.historyModal.querySelector('.modal-close').addEventListener('click', hideHistoryModal);
    elements.historyModal.addEventListener('click', (e) => {
        if (e.target === elements.historyModal) hideHistoryModal();
    });

    // 配置保存
    document.querySelectorAll('.form-control, input[type="checkbox"]').forEach(el => {
        el.addEventListener('change', saveConfig);
    });
}

/**
 * 处理文件选择
 */
function handleFileSelect(e) {
    const file = e.target.files[0];
    if (file) processFile(file);
}

/**
 * 处理拖拽悬停
 */
function handleDragOver(e) {
    e.preventDefault();
    elements.uploadArea.classList.add('dragover');
}

/**
 * 处理拖拽离开
 */
function handleDragLeave(e) {
    e.preventDefault();
    elements.uploadArea.classList.remove('dragover');
}

/**
 * 处理文件拖放
 */
function handleDrop(e) {
    e.preventDefault();
    elements.uploadArea.classList.remove('dragover');
    
    const file = e.dataTransfer.files[0];
    if (file) processFile(file);
}

/**
 * 处理上传的文件
 */
async function processFile(file) {
    const validExtensions = ['.txt', '.log'];
    const fileExt = '.' + file.name.split('.').pop().toLowerCase();
    
    if (!validExtensions.includes(fileExt)) {
        showStatus('仅支持 .txt 和 .log 文件', 'error');
        return;
    }

    const maxSize = 100 * 1024 * 1024; // 100MB
    if (file.size > maxSize) {
        showStatus('文件大小超过限制（最大100MB）', 'error');
        return;
    }

    showLoading(true);

    try {
        const encoding = elements.encoding.value;
        const content = await readFileContent(file, encoding);
        
        state.fileContent = content;
        state.fileName = file.name;
        state.fileSize = file.size;

        // 更新UI
        elements.fileName.textContent = file.name;
        elements.fileSize.textContent = formatFileSize(file.size);
        elements.uploadInfo.style.display = 'flex';
        elements.uploadArea.querySelector('.upload-placeholder').style.display = 'none';
        elements.logInput.value = content.substring(0, 10000); // 预览前10000字符
        
        showStatus(`文件已加载: ${file.name}`, 'success');
    } catch (error) {
        showStatus(`文件读取失败: ${error.message}`, 'error');
    } finally {
        showLoading(false);
    }
}

/**
 * 读取文件内容
 */
function readFileContent(file, encoding) {
    return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = (e) => resolve(e.target.result);
        reader.onerror = () => reject(new Error('文件读取失败'));
        
        // 尝试指定编码
        try {
            reader.readAsText(file, encoding);
        } catch {
            reader.readAsText(file);
        }
    });
}

/**
 * 移除文件
 */
function removeFile(e) {
    e.stopPropagation();
    
    state.fileContent = null;
    state.fileName = null;
    state.fileSize = null;
    
    elements.fileInput.value = '';
    elements.uploadInfo.style.display = 'none';
    elements.uploadArea.querySelector('.upload-placeholder').style.display = 'block';
    elements.logInput.value = '';
    
    showStatus('文件已移除');
}

/**
 * 清空输入
 */
function clearInput() {
    state.fileContent = null;
    state.fileName = null;
    state.fileSize = null;
    
    elements.fileInput.value = '';
    elements.uploadInfo.style.display = 'none';
    elements.uploadArea.querySelector('.upload-placeholder').style.display = 'block';
    elements.logInput.value = '';
    elements.resultContainer.innerHTML = `
        <div class="empty-state">
            <span class="empty-icon">📝</span>
            <p>提取结果将显示在这里</p>
        </div>
    `;
    elements.copyAllBtn.disabled = true;
    elements.exportBtn.disabled = true;
    elements.resultStats.textContent = '';
    
    showStatus('已清空');
}

/**
 * 切换模式
 */
function switchMode(mode) {
    state.mode = mode;
    
    elements.ruleModeBtn.classList.toggle('active', mode === 'rule');
    elements.aiModeBtn.classList.toggle('active', mode === 'ai');
    
    elements.aiConfig.style.display = mode === 'ai' ? 'block' : 'none';
    elements.ruleConfig.style.display = mode === 'rule' ? 'block' : 'none';
}

/**
 * 提取SQL
 */
async function extractSQL() {
    const logContent = state.fileContent || elements.logInput.value.trim();
    
    if (!logContent) {
        showStatus('请输入日志内容或上传文件', 'error');
        return;
    }

    showLoading(true);
    const startTime = Date.now();

    try {
        let response;
        
        if (state.fileName) {
            // 文件上传提取
            const formData = new FormData();
            formData.append('file', dataURLtoBlob(state.fileContent, state.fileName), state.fileName);
            formData.append('mode', state.mode);
            formData.append('encoding', elements.encoding.value);
            formData.append('match_prefixes', elements.matchPrefixes.value);
            formData.append('sql_start_prefix', elements.sqlStartPrefix.value);
            formData.append('param_prefix', elements.paramPrefix.value);
            formData.append('filter_words', elements.filterWords.value);
            formData.append('enable_param_replace', elements.enableParamReplace.checked);
            formData.append('enable_dedup', elements.enableDedup.checked);
            formData.append('enable_format', elements.enableFormat.checked);
            formData.append('fallback_to_rules', elements.fallbackToRules.checked);
            
            if (state.mode === 'ai') {
                formData.append('api_key', elements.apiKey.value);
                formData.append('base_url', elements.baseUrl.value);
                formData.append('model', elements.model.value);
            }
            
            response = await fetch(`${API_BASE_URL}/api/upload/extract`, {
                method: 'POST',
                body: formData
            });
        } else {
            // 文本提取
            const requestData = {
                log_content: logContent,
                mode: state.mode,
                fallback_to_rules: elements.fallbackToRules.checked,
                rules: {
                    match_prefixes: elements.matchPrefixes.value.split(',').map(s => s.trim()).filter(Boolean),
                    sql_start_prefix: elements.sqlStartPrefix.value.split(',').map(s => s.trim()).filter(Boolean),
                    param_prefix: elements.paramPrefix.value,
                    filter_words: elements.filterWords.value.split(',').map(s => s.trim()).filter(Boolean),
                    enable_param_replace: elements.enableParamReplace.checked,
                    enable_dedup: elements.enableDedup.checked,
                    enable_format: elements.enableFormat.checked
                }
            };
            
            if (state.mode === 'ai') {
                requestData.ai_config = {
                    api_key: elements.apiKey.value,
                    base_url: elements.baseUrl.value,
                    model: elements.model.value,
                    temperature: parseFloat(elements.temperature.value)
                };
            }
            
            response = await fetch(`${API_BASE_URL}/api/extract`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(requestData)
            });
        }

        const result = await response.json();
        
        if (result.success) {
            state.results = result.sql_list;
            displayResults(result);
            saveToHistory(logContent, result);
            showStatus(`成功提取 ${result.total_count} 条SQL`, 'success');
        } else {
            showStatus(result.message || '提取失败', 'error');
            displayErrors(result.errors);
        }
        
        elements.processingTime.textContent = `耗时: ${result.processing_time.toFixed(2)}s`;
        
    } catch (error) {
        showStatus(`请求失败: ${error.message}`, 'error');
    } finally {
        showLoading(false);
    }
}

/**
 * 显示提取结果
 */
function displayResults(result) {
    const { sql_list, total_count, dedup_count, mode_used } = result;
    
    if (!sql_list || sql_list.length === 0) {
        elements.resultContainer.innerHTML = `
            <div class="empty-state">
                <span class="empty-icon">🔍</span>
                <p>未提取到SQL语句</p>
            </div>
        `;
        elements.copyAllBtn.disabled = true;
        elements.exportBtn.disabled = true;
        return;
    }

    let html = '';
    sql_list.forEach((item, index) => {
        const typeClass = item.sql_type ? item.sql_type.toLowerCase() : '';
        const typeLabel = item.sql_type || 'SQL';
        
        html += `
            <div class="sql-item" data-index="${index}">
                <div class="sql-item-header">
                    <div class="sql-item-meta">
                        <span class="sql-item-id">#${item.id}</span>
                        <span class="sql-item-type ${typeClass}">${typeLabel}</span>
                        ${item.line_number ? `<span style="color: var(--text-secondary); font-size: 12px;">行${item.line_number}</span>` : ''}
                    </div>
                    <div class="sql-item-actions">
                        <button class="btn btn-secondary btn-sm copy-btn" data-index="${index}">复制</button>
                        <button class="btn btn-secondary btn-sm format-btn" data-index="${index}">格式化</button>
                    </div>
                </div>
                <div class="sql-item-content">${escapeHtml(item.sql)}</div>
                ${item.params ? `<div class="sql-item-params">参数: ${escapeHtml(JSON.stringify(item.params))}</div>` : ''}
            </div>
        `;
    });

    elements.resultContainer.innerHTML = html;
    
    // 绑定复制和格式化按钮事件
    elements.resultContainer.querySelectorAll('.copy-btn').forEach(btn => {
        btn.addEventListener('click', () => copySQL(parseInt(btn.dataset.index)));
    });
    elements.resultContainer.querySelectorAll('.format-btn').forEach(btn => {
        btn.addEventListener('click', () => formatSingleSQL(parseInt(btn.dataset.index)));
    });

    // 更新统计
    let statsText = `共 ${total_count} 条`;
    if (dedup_count > 0) {
        statsText += ` (去重 ${dedup_count} 条)`;
    }
    statsText += ` | 模式: ${mode_used}`;
    elements.resultStats.textContent = statsText;

    elements.copyAllBtn.disabled = false;
    elements.exportBtn.disabled = false;
}

/**
 * 显示错误
 */
function displayErrors(errors) {
    if (!errors || errors.length === 0) return;
    
    elements.resultContainer.innerHTML = `
        <div class="empty-state" style="color: var(--danger-color);">
            <span class="empty-icon">⚠️</span>
            <p>提取过程中发生错误</p>
            <ul style="text-align: left; margin-top: 10px;">
                ${errors.map(e => `<li>${escapeHtml(e)}</li>`).join('')}
            </ul>
        </div>
    `;
}

/**
 * 复制单条SQL
 */
async function copySQL(index) {
    const item = state.results[index];
    if (!item) return;
    
    try {
        await navigator.clipboard.writeText(item.sql);
        showStatus('已复制到剪贴板', 'success');
    } catch {
        showStatus('复制失败', 'error');
    }
}

/**
 * 格式化单条SQL
 */
async function formatSingleSQL(index) {
    const item = state.results[index];
    if (!item) return;
    
    try {
        const response = await fetch(`${API_BASE_URL}/api/format`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ sql: item.sql })
        });
        
        const result = await response.json();
        
        if (result.success) {
            state.results[index].sql = result.formatted_sql;
            
            const contentEl = elements.resultContainer.querySelector(`.sql-item[data-index="${index}"] .sql-item-content`);
            if (contentEl) {
                contentEl.textContent = result.formatted_sql;
            }
            
            showStatus('格式化完成', 'success');
        }
    } catch (error) {
        showStatus('格式化失败', 'error');
    }
}

/**
 * 复制全部SQL
 */
async function copyAllSQL() {
    if (state.results.length === 0) return;
    
    const allSQL = state.results.map(item => item.sql).join('\n\n');
    
    try {
        await navigator.clipboard.writeText(allSQL);
        showStatus('已复制全部SQL到剪贴板', 'success');
    } catch {
        showStatus('复制失败', 'error');
    }
}

/**
 * 导出SQL文件
 */
function exportSQL() {
    if (state.results.length === 0) return;
    
    const allSQL = state.results.map(item => `-- ${item.sql_type || 'SQL'} #${item.id}\n${item.sql}`).join('\n\n');
    const blob = new Blob([allSQL], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    
    const a = document.createElement('a');
    a.href = url;
    a.download = `extracted_sql_${new Date().toISOString().slice(0, 10)}.sql`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    
    showStatus('SQL文件已导出', 'success');
}

/**
 * 显示状态消息
 */
function showStatus(message, type = 'info') {
    elements.statusMessage.textContent = message;
    elements.statusMessage.className = `status-message ${type}`;
}

/**
 * 显示/隐藏加载遮罩
 */
function showLoading(show) {
    elements.loadingOverlay.style.display = show ? 'flex' : 'none';
}

/**
 * 显示历史记录弹窗
 */
function showHistoryModal() {
    renderHistoryList();
    elements.historyModal.classList.add('show');
}

/**
 * 隐藏历史记录弹窗
 */
function hideHistoryModal() {
    elements.historyModal.classList.remove('show');
}

/**
 * 渲染历史记录列表
 */
function renderHistoryList() {
    const history = loadHistory();
    
    if (history.length === 0) {
        elements.historyList.innerHTML = '<p style="text-align: center; color: var(--text-secondary);">暂无历史记录</p>';
        return;
    }
    
    let html = '';
    history.slice(0, 20).forEach((item, index) => {
        html += `
            <div class="history-item" data-index="${index}">
                <div class="history-item-header">
                    <span class="history-item-time">${item.time}</span>
                    <span class="history-item-count">${item.count} 条SQL</span>
                </div>
                <div class="history-item-preview">${escapeHtml(item.preview)}</div>
            </div>
        `;
    });
    
    elements.historyList.innerHTML = html;
    
    // 绑定点击事件
    elements.historyList.querySelectorAll('.history-item').forEach(el => {
        el.addEventListener('click', () => {
            const index = parseInt(el.dataset.index);
            loadFromHistory(index);
            hideHistoryModal();
        });
    });
}

/**
 * 加载历史记录
 */
function loadHistory() {
    try {
        const data = localStorage.getItem('sql_extraction_history');
        state.history = data ? JSON.parse(data) : [];
    } catch {
        state.history = [];
    }
    return state.history;
}

/**
 * 保存到历史记录
 */
function saveToHistory(logContent, result) {
    const history = loadHistory();
    
    history.unshift({
        time: new Date().toLocaleString(),
        preview: logContent.substring(0, 100) + (logContent.length > 100 ? '...' : ''),
        count: result.total_count,
        logContent: logContent.substring(0, 5000), // 限制存储大小
        result: result.sql_list.slice(0, 50) // 限制存储数量
    });
    
    // 最多保留20条
    state.history = history.slice(0, 20);
    localStorage.setItem('sql_extraction_history', JSON.stringify(state.history));
}

/**
 * 从历史记录加载
 */
function loadFromHistory(index) {
    const item = state.history[index];
    if (!item) return;
    
    elements.logInput.value = item.logContent || '';
    state.results = item.result || [];
    displayResults({
        sql_list: item.result,
        total_count: item.count,
        dedup_count: 0,
        mode_used: 'history'
    });
    
    showStatus(`已加载历史记录 (${item.time})`, 'success');
}

/**
 * 保存配置
 */
function saveConfig() {
    const config = {
        mode: state.mode,
        matchPrefixes: elements.matchPrefixes.value,
        sqlStartPrefix: elements.sqlStartPrefix.value,
        paramPrefix: elements.paramPrefix.value,
        filterWords: elements.filterWords.value,
        enableParamReplace: elements.enableParamReplace.checked,
        enableDedup: elements.enableDedup.checked,
        enableFormat: elements.enableFormat.checked,
        baseUrl: elements.baseUrl.value,
        model: elements.model.value,
        temperature: elements.temperature.value,
        fallbackToRules: elements.fallbackToRules.checked
    };
    
    localStorage.setItem('sql_extraction_config', JSON.stringify(config));
}

/**
 * 加载保存的配置
 */
function loadSavedConfig() {
    try {
        const config = JSON.parse(localStorage.getItem('sql_extraction_config'));
        if (!config) return;
        
        if (config.matchPrefixes) elements.matchPrefixes.value = config.matchPrefixes;
        if (config.sqlStartPrefix) elements.sqlStartPrefix.value = config.sqlStartPrefix;
        if (config.paramPrefix) elements.paramPrefix.value = config.paramPrefix;
        if (config.filterWords) elements.filterWords.value = config.filterWords;
        if (config.enableParamReplace !== undefined) elements.enableParamReplace.checked = config.enableParamReplace;
        if (config.enableDedup !== undefined) elements.enableDedup.checked = config.enableDedup;
        if (config.enableFormat !== undefined) elements.enableFormat.checked = config.enableFormat;
        if (config.baseUrl) elements.baseUrl.value = config.baseUrl;
        if (config.model) elements.model.value = config.model;
        if (config.temperature) {
            elements.temperature.value = config.temperature;
            elements.temperatureValue.textContent = config.temperature;
        }
        if (config.fallbackToRules !== undefined) elements.fallbackToRules.checked = config.fallbackToRules;
    } catch {
        // 忽略错误
    }
}

/**
 * 格式化文件大小
 */
function formatFileSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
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
 * 数据URL转Blob
 */
function dataURLtoBlob(data, filename) {
    const arr = data.split(',');
    const mime = arr[0].match(/:(.*?);/)[1];
    const bstr = atob(arr[1]);
    let n = bstr.length;
    const u8arr = new Uint8Array(n);
    while (n--) {
        u8arr[n] = bstr.charCodeAt(n);
    }
    return new Blob([u8arr], { type: mime });
}

// 初始化应用
document.addEventListener('DOMContentLoaded', init);
