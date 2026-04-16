/**
 * 日志SQL提取工具 - 前端主逻辑
 * 功能：
 * 1. 日志输入与文件上传
 * 2. 手动规则配置与AI配置管理
 * 3. SQL提取、格式化、导出
 * 4. 配置本地存储(localStorage)
 */

// localStorage 键名常量
const STORAGE_KEYS = {
    AI_CONFIG: 'logSqlExtractor_aiConfig',
    MANUAL_CONFIG: 'logSqlExtractor_manualConfig',
    LOG_CONTENT: 'logSqlExtractor_logContent',
    RESULTS: 'logSqlExtractor_results'
};

// 默认配置
const DEFAULT_AI_CONFIG = {
    apiKey: '',
    baseUrl: 'https://api.openai.com/v1',
    model: 'gpt-3.5-turbo'
};

const DEFAULT_MANUAL_CONFIG = {
    matchPrefixes: 'Logic SQL:,Actual SQL:,:::',
    sqlStartPrefix: '',
    paramPrefix: '',
    stopWords: ''
};

// ==================== 工具函数 ====================

/**
 * 生成唯一请求ID
 */
function generateRequestId() {
    return Math.random().toString(36).substring(2, 10);
}

/**
 * 显示保存状态提示
 * @param {string} elementId - 状态元素ID
 * @param {string} message - 提示消息
 * @param {boolean} isSuccess - 是否成功
 */
function showSaveStatus(elementId, message, isSuccess = true) {
    const el = document.getElementById(elementId);
    if (!el) return;

    el.textContent = message;
    el.className = `save-status show ${isSuccess ? 'success' : 'error'}`;

    setTimeout(() => {
        el.classList.remove('show');
    }, 3000);
}

/**
 * 显示Toast提示
 * @param {string} message - 消息内容
 * @param {string} type - 类型(success/error/info)
 */
function showToast(message, type = 'info') {
    const toast = document.getElementById('toast');
    if (!toast) return;

    toast.textContent = message;
    toast.className = `toast toast-${type} show`;

    setTimeout(() => {
        toast.classList.remove('show');
    }, 3000);
}

// ==================== 配置管理 ====================

/**
 * 保存AI配置到localStorage
 */
function saveAIConfig() {
    const config = {
        apiKey: document.getElementById('openaiApiKey').value,
        baseUrl: document.getElementById('openaiBaseUrl').value,
        model: document.getElementById('openaiModel').value
    };

    try {
        localStorage.setItem(STORAGE_KEYS.AI_CONFIG, JSON.stringify(config));
        showSaveStatus('aiSaveStatus', '✓ AI配置已保存', true);
        console.log('AI配置已保存:', config);
    } catch (e) {
        console.error('保存AI配置失败:', e);
        showSaveStatus('aiSaveStatus', '✗ 保存失败', false);
    }
}

/**
 * 重置AI配置为默认值
 */
function resetAIConfig() {
    if (!confirm('确定要重置AI配置为默认值吗？')) return;

    document.getElementById('openaiApiKey').value = DEFAULT_AI_CONFIG.apiKey;
    document.getElementById('openaiBaseUrl').value = DEFAULT_AI_CONFIG.baseUrl;
    document.getElementById('openaiModel').value = DEFAULT_AI_CONFIG.model;

    localStorage.removeItem(STORAGE_KEYS.AI_CONFIG);
    showSaveStatus('aiSaveStatus', '✓ 已重置为默认配置', true);
}

/**
 * 保存手动规则配置到localStorage
 */
function saveManualConfig() {
    const config = {
        matchPrefixes: document.getElementById('matchPrefixes').value,
        sqlStartPrefix: document.getElementById('sqlStartPrefix').value,
        paramPrefix: document.getElementById('paramPrefix').value,
        stopWords: document.getElementById('stopWords').value
    };

    try {
        localStorage.setItem(STORAGE_KEYS.MANUAL_CONFIG, JSON.stringify(config));
        showSaveStatus('manualSaveStatus', '✓ 手动配置已保存', true);
        console.log('手动配置已保存:', config);
    } catch (e) {
        console.error('保存手动配置失败:', e);
        showSaveStatus('manualSaveStatus', '✗ 保存失败', false);
    }
}

/**
 * 重置手动规则配置为默认值
 */
function resetManualConfig() {
    if (!confirm('确定要重置手动规则配置为默认值吗？')) return;

    document.getElementById('matchPrefixes').value = DEFAULT_MANUAL_CONFIG.matchPrefixes;
    document.getElementById('sqlStartPrefix').value = DEFAULT_MANUAL_CONFIG.sqlStartPrefix;
    document.getElementById('paramPrefix').value = DEFAULT_MANUAL_CONFIG.paramPrefix;
    document.getElementById('stopWords').value = DEFAULT_MANUAL_CONFIG.stopWords;

    localStorage.removeItem(STORAGE_KEYS.MANUAL_CONFIG);
    showSaveStatus('manualSaveStatus', '✓ 已重置为默认配置', true);
}

/**
 * 从localStorage加载AI配置
 */
function loadAIConfig() {
    try {
        const saved = localStorage.getItem(STORAGE_KEYS.AI_CONFIG);
        if (!saved) {
            console.log('没有找到保存的AI配置');
            return;
        }

        const config = JSON.parse(saved);
        if (config.apiKey !== undefined) document.getElementById('openaiApiKey').value = config.apiKey;
        if (config.baseUrl !== undefined) document.getElementById('openaiBaseUrl').value = config.baseUrl;
        if (config.model !== undefined) document.getElementById('openaiModel').value = config.model;

        console.log('AI配置已从localStorage加载:', config);
    } catch (e) {
        console.warn('加载AI配置失败:', e);
    }
}

/**
 * 从localStorage加载手动规则配置
 */
function loadManualConfig() {
    try {
        const saved = localStorage.getItem(STORAGE_KEYS.MANUAL_CONFIG);
        if (!saved) {
            console.log('没有找到保存的手动配置');
            return;
        }

        const config = JSON.parse(saved);
        if (config.matchPrefixes !== undefined) document.getElementById('matchPrefixes').value = config.matchPrefixes;
        if (config.sqlStartPrefix !== undefined) document.getElementById('sqlStartPrefix').value = config.sqlStartPrefix;
        if (config.paramPrefix !== undefined) document.getElementById('paramPrefix').value = config.paramPrefix;
        if (config.stopWords !== undefined) document.getElementById('stopWords').value = config.stopWords;

        console.log('手动配置已从localStorage加载:', config);
    } catch (e) {
        console.warn('加载手动配置失败:', e);
    }
}

// ==================== 日志内容管理 ====================

/**
 * 保存日志内容到localStorage
 */
function saveLogContent() {
    const content = document.getElementById('logInput').value;
    try {
        localStorage.setItem(STORAGE_KEYS.LOG_CONTENT, content);
    } catch (e) {
        console.warn('保存日志内容失败:', e);
    }
}

/**
 * 从localStorage加载日志内容
 */
function loadLogContent() {
    try {
        const content = localStorage.getItem(STORAGE_KEYS.LOG_CONTENT);
        if (content) {
            document.getElementById('logInput').value = content;
            updateCharCount();
        }
    } catch (e) {
        console.warn('加载日志内容失败:', e);
    }
}

// ==================== 结果管理 ====================

/**
 * 保存提取结果到localStorage
 */
function saveResults(results) {
    try {
        localStorage.setItem(STORAGE_KEYS.RESULTS, JSON.stringify(results));
    } catch (e) {
        console.warn('保存结果失败:', e);
    }
}

/**
 * 从localStorage加载提取结果
 */
function loadResults() {
    try {
        const saved = localStorage.getItem(STORAGE_KEYS.RESULTS);
        if (saved) {
            return JSON.parse(saved);
        }
    } catch (e) {
        console.warn('加载结果失败:', e);
    }
    return [];
}

// ==================== 模式切换 ====================

/**
 * 切换模式
 * @param {string} mode - 模式名称(manual/ai)
 */
function switchMode(mode) {
    console.log('切换模式:', mode);

    // 更新标签样式
    document.querySelectorAll('.mode-tab').forEach(tab => {
        tab.classList.toggle('active', tab.dataset.mode === mode);
    });

    // 显示/隐藏配置区域
    const manualConfig = document.getElementById('manualConfig');
    const aiConfig = document.getElementById('aiConfig');

    if (manualConfig) {
        manualConfig.style.display = mode === 'manual' ? 'block' : 'none';
    }
    if (aiConfig) {
        aiConfig.style.display = mode === 'ai' ? 'block' : 'none';
    }
}

/**
 * 获取当前模式
 * @returns {string} 当前模式
 */
function getCurrentMode() {
    const activeTab = document.querySelector('.mode-tab.active');
    return activeTab ? activeTab.dataset.mode : 'manual';
}

/**
 * 获取当前配置
 * @returns {Object} 配置对象
 */
function getConfig() {
    const mode = getCurrentMode();

    if (mode === 'ai') {
        return {
            mode: mode,
            openai_api_key: document.getElementById('openaiApiKey').value,
            openai_base_url: document.getElementById('openaiBaseUrl').value,
            openai_model: document.getElementById('openaiModel').value,
            enable_param_replace: document.getElementById('enableParamReplace').checked,
            enable_deduplicate: document.getElementById('enableDeduplicate').checked,
            enable_ai_fallback: document.getElementById('enableAIFallback').checked
        };
    } else {
        return {
            mode: mode,
            match_prefixes: document.getElementById('matchPrefixes').value,
            sql_start_prefix: document.getElementById('sqlStartPrefix').value,
            param_prefix: document.getElementById('paramPrefix').value,
            stop_words: document.getElementById('stopWords').value,
            enable_param_replace: document.getElementById('enableParamReplace').checked,
            enable_deduplicate: document.getElementById('enableDeduplicate').checked,
            enable_ai_fallback: document.getElementById('enableAIFallback').checked
        };
    }
}

// ==================== SQL提取 ====================

/**
 * 提取SQL
 */
async function extractSQL() {
    const logContent = document.getElementById('logInput').value.trim();

    if (!logContent) {
        showToast('请输入日志内容', 'error');
        return;
    }

    const config = getConfig();
    const extractBtn = document.getElementById('extractBtn');
    const progressBar = document.getElementById('progressBar');

    if (extractBtn) extractBtn.disabled = true;
    if (progressBar) progressBar.style.display = 'block';

    try {
        const response = await fetch('/api/parse', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                log_content: logContent,
                ...config
            })
        });

        const data = await response.json();

        if (data.success) {
            renderResults(data.results);
            saveResults(data.results);
            showToast(`成功提取 ${data.count} 条SQL语句`, 'success');
        } else {
            showToast(data.error || '提取失败', 'error');
        }
    } catch (error) {
        showToast('请求失败: ' + error.message, 'error');
    } finally {
        if (extractBtn) extractBtn.disabled = false;
        if (progressBar) progressBar.style.display = 'none';
    }
}

/**
 * 渲染提取结果
 * @param {Array} results - SQL结果数组
 */
function renderResults(results) {
    const container = document.getElementById('outputContainer');

    if (!container) return;

    if (results.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <div class="empty-icon">🎯</div>
                <p>未提取到SQL语句</p>
                <p class="empty-hint">请调整匹配前缀或检查日志格式</p>
            </div>
        `;
        return;
    }

    container.innerHTML = results.map((r, index) => `
        <div class="sql-item" data-index="${index}">
            <div class="sql-header">
                <span class="sql-type ${(r.type || 'unknown').toLowerCase().replace(/\s+/g, '-')}">${r.type || 'Unknown'}</span>
                <div class="sql-actions">
                    <button class="btn btn-small btn-secondary" onclick="copyOne(${index})">复制</button>
                    <button class="btn btn-small btn-secondary" onclick="formatOne(${index})">格式化</button>
                </div>
            </div>
            ${r.params && r.params.length > 0 ? `<div class="sql-params">参数: [${r.params.map(p => p === null ? 'NULL' : `'${p}'`).join(', ')}]</div>` : ''}
            <pre class="sql-content">${escapeHtml(r.sql)}</pre>
        </div>
    `).join('');
}

// ==================== 复制和格式化 ====================

/**
 * 复制单条SQL
 * @param {number} index - SQL索引
 */
async function copyOne(index) {
    const results = loadResults();
    if (index >= 0 && index < results.length) {
        await navigator.clipboard.writeText(results[index].sql);
        showToast('已复制到剪贴板', 'success');
    }
}

/**
 * 复制所有SQL
 */
async function copyAll() {
    const results = loadResults();
    if (results.length === 0) {
        showToast('没有可复制的SQL', 'error');
        return;
    }

    const allSQL = results.map(r => r.sql + ';').join('\n\n');
    await navigator.clipboard.writeText(allSQL);
    showToast(`已复制 ${results.length} 条SQL`, 'success');
}

/**
 * 格式化单条SQL
 * @param {number} index - SQL索引
 */
async function formatOne(index) {
    const results = loadResults();
    if (index < 0 || index >= results.length) return;

    const sql = results[index].sql;

    try {
        const response = await fetch('/api/format', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ sql })
        });

        const data = await response.json();

        if (data.success) {
            const items = document.querySelectorAll('.sql-item');
            if (items[index]) {
                const pre = items[index].querySelector('pre');
                if (pre) pre.textContent = data.formatted;
            }
            showToast('格式化成功', 'success');
        } else {
            showToast('格式化失败', 'error');
        }
    } catch (error) {
        showToast('格式化请求失败', 'error');
    }
}

/**
 * 格式化所有SQL
 */
async function formatAll() {
    const results = loadResults();
    for (let i = 0; i < results.length; i++) {
        await formatOne(i);
    }
    showToast('格式化完成', 'success');
}

// ==================== 导出和清空 ====================

/**
 * 导出SQL
 */
function exportSQL() {
    const results = loadResults();
    if (results.length === 0) {
        showToast('没有可导出的SQL', 'error');
        return;
    }

    const content = results.map((r, i) =>
        `-- ${i + 1}. ${r.type}\n${r.sql};\n`
    ).join('\n');

    const blob = new Blob([content], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `extracted_${new Date().toISOString().slice(0, 10)}.sql`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);

    showToast('导出成功', 'success');
}

/**
 * 清空全部
 */
function clearAll() {
    if (!confirm('确定要清空所有内容吗？')) return;

    document.getElementById('logInput').value = '';
    const container = document.getElementById('outputContainer');
    if (container) {
        container.innerHTML = `
            <div class="empty-state">
                <div class="empty-icon">🎯</div>
                <p>暂无提取结果</p>
                <p class="empty-hint">配置规则后点击"开始提取"</p>
            </div>
        `;
    }

    localStorage.removeItem(STORAGE_KEYS.LOG_CONTENT);
    localStorage.removeItem(STORAGE_KEYS.RESULTS);

    updateCharCount();
    showToast('已清空所有内容', 'success');
}

// ==================== 文件上传 ====================

/**
 * 处理文件上传
 * @param {Event} e - 文件选择事件
 */
async function handleFileUpload(e) {
    const files = e.target.files;
    if (files.length === 0) return;

    const formData = new FormData();
    for (let file of files) {
        formData.append('files', file);
    }

    try {
        const response = await fetch('/api/upload', {
            method: 'POST',
            body: formData
        });

        const data = await response.json();

        if (data.success) {
            document.getElementById('logInput').value = data.merged_content;
            saveLogContent();
            updateCharCount();
            showToast(`成功加载 ${data.files.length} 个文件`, 'success');
        } else {
            showToast(data.errors?.join(', ') || '文件处理失败', 'error');
        }
    } catch (error) {
        showToast('上传失败: ' + error.message, 'error');
    }

    e.target.value = '';
}

/**
 * 更新字符计数
 */
function updateCharCount() {
    const content = document.getElementById('logInput').value;
    const charCount = document.getElementById('charCount');
    if (charCount) {
        charCount.textContent = `${content.length} 字符`;
    }
}

/**
 * HTML转义
 * @param {string} text - 原始文本
 * @returns {string} 转义后的文本
 */
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// ==================== 测试连接 ====================

/**
 * 测试AI连接
 */
async function testConnection() {
    const apiKey = document.getElementById('openaiApiKey').value;
    const baseUrl = document.getElementById('openaiBaseUrl').value;
    const statusEl = document.getElementById('connectionStatus');

    if (!apiKey) {
        if (statusEl) {
            statusEl.textContent = '请输入API Key';
            statusEl.className = 'error';
        }
        return;
    }

    const formData = new FormData();
    formData.append('api_key', apiKey);
    formData.append('base_url', baseUrl);

    if (statusEl) {
        statusEl.textContent = '测试中...';
        statusEl.className = '';
    }

    try {
        const response = await fetch('/api/ai/test', {
            method: 'POST',
            body: formData
        });

        const data = await response.json();

        if (statusEl) {
            if (data.success) {
                statusEl.textContent = '✓ 连接成功';
                statusEl.className = 'success';
            } else {
                statusEl.textContent = '✗ 连接失败: ' + (data.error?.slice(0, 30) || '未知错误');
                statusEl.className = 'error';
            }
        }
    } catch (error) {
        if (statusEl) {
            statusEl.textContent = '✗ 请求失败';
            statusEl.className = 'error';
        }
    }

    setTimeout(() => {
        if (statusEl) statusEl.textContent = '';
    }, 5000);
}

// ==================== 初始化 ====================

/**
 * 初始化应用
 */
function initApp() {
    console.log('开始初始化应用...');
    console.log('当前页面URL:', window.location.href);
    console.log('User-Agent:', navigator.userAgent);

    // 绑定模式切换事件
    document.querySelectorAll('.mode-tab').forEach(tab => {
        tab.addEventListener('click', (e) => switchMode(e.target.dataset.mode));
    });

    // 绑定保存配置按钮事件
    const saveAIConfigBtn = document.getElementById('saveAIConfigBtn');
    const resetAIConfigBtn = document.getElementById('resetAIConfigBtn');
    const saveManualConfigBtn = document.getElementById('saveManualConfigBtn');
    const resetManualConfigBtn = document.getElementById('resetManualConfigBtn');

    console.log('保存按钮元素:', {
        saveAIConfigBtn: !!saveAIConfigBtn,
        resetAIConfigBtn: !!resetAIConfigBtn,
        saveManualConfigBtn: !!saveManualConfigBtn,
        resetManualConfigBtn: !!resetManualConfigBtn
    });

    if (saveAIConfigBtn) {
        saveAIConfigBtn.addEventListener('click', saveAIConfig);
        console.log('AI保存按钮事件已绑定');
    }
    if (resetAIConfigBtn) resetAIConfigBtn.addEventListener('click', resetAIConfig);
    if (saveManualConfigBtn) {
        saveManualConfigBtn.addEventListener('click', saveManualConfig);
        console.log('手动保存按钮事件已绑定');
    }
    if (resetManualConfigBtn) resetManualConfigBtn.addEventListener('click', resetManualConfig);

    // 绑定提取按钮事件
    const extractBtn = document.getElementById('extractBtn');
    if (extractBtn) extractBtn.addEventListener('click', extractSQL);

    // 绑定文件上传事件
    const fileInput = document.getElementById('fileInput');
    if (fileInput) fileInput.addEventListener('change', handleFileUpload);

    // 绑定清空和导出按钮
    const clearAllBtn = document.getElementById('clearAllBtn');
    const exportBtn = document.getElementById('exportBtn');
    const copyAllBtn = document.getElementById('copyAllBtn');
    const formatAllBtn = document.getElementById('formatAllBtn');
    const testConnectionBtn = document.getElementById('testConnectionBtn');

    if (clearAllBtn) clearAllBtn.addEventListener('click', clearAll);
    if (exportBtn) exportBtn.addEventListener('click', exportSQL);
    if (copyAllBtn) copyAllBtn.addEventListener('click', copyAll);
    if (formatAllBtn) formatAllBtn.addEventListener('click', formatAll);
    if (testConnectionBtn) testConnectionBtn.addEventListener('click', testConnection);

    // 绑定日志输入事件（自动保存）
    const logInput = document.getElementById('logInput');
    if (logInput) {
        let saveTimeout;
        logInput.addEventListener('input', () => {
            updateCharCount();
            clearTimeout(saveTimeout);
            saveTimeout = setTimeout(saveLogContent, 1000);
        });
    }

    // 加载保存的配置和数据
    loadAIConfig();
    loadManualConfig();
    loadLogContent();

    // 加载并显示之前的结果
    const savedResults = loadResults();
    if (savedResults.length > 0) {
        renderResults(savedResults);
    }

    // 初始化模式显示 - 默认显示手动配置
    const activeTab = document.querySelector('.mode-tab.active');
    const currentMode = activeTab ? activeTab.dataset.mode : 'manual';
    switchMode(currentMode);

    console.log('应用初始化完成，当前模式:', currentMode);
}

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', initApp);
