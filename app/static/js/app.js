class LogSQLExtractor {
    constructor() {
        this.results = [];
        this.init();
        this.loadFromLocalStorage();
    }

    init() {
        this.bindEvents();
    }

    bindEvents() {
        document.querySelectorAll('.mode-tab').forEach(tab => {
            tab.addEventListener('click', (e) => this.switchMode(e.target.dataset.mode));
        });

        document.getElementById('extractBtn').addEventListener('click', () => this.extract());
        document.getElementById('fileInput').addEventListener('change', (e) => this.handleFileUpload(e));
        document.getElementById('logInput').addEventListener('input', (e) => this.updateCharCount(e));

        document.getElementById('copyAllBtn').addEventListener('click', () => this.copyAll());
        document.getElementById('formatAllBtn').addEventListener('click', () => this.formatAll());
        document.getElementById('exportBtn').addEventListener('click', () => this.exportSQL());
        document.getElementById('clearAllBtn').addEventListener('click', () => this.clearAll());
        document.getElementById('testConnectionBtn').addEventListener('click', () => this.testConnection());
        document.getElementById('saveAIConfigBtn').addEventListener('click', () => this.saveAIConfig());

        this.addConfigChangeListeners();
    }

    addConfigChangeListeners() {
        const configFields = [
            'matchPrefixes', 'sqlStartPrefix', 'paramPrefix', 'stopWords',
            'enableParamReplace', 'enableDeduplicate', 'enableAIFallback',
            'openaiApiKey', 'openaiBaseUrl', 'openaiModel'
        ];

        configFields.forEach(field => {
            const el = document.getElementById(field);
            if (el) {
                const event = el.type === 'checkbox' ? 'change' : 'input';
                el.addEventListener(event, () => this.saveToLocalStorage());
            }
        });

        document.getElementById('logInput').addEventListener('input', () => this.saveToLocalStorage());
    }

    switchMode(mode) {
        document.querySelectorAll('.mode-tab').forEach(tab => {
            tab.classList.toggle('active', tab.dataset.mode === mode);
        });

        document.getElementById('manualConfig').style.display = mode === 'manual' ? 'block' : 'none';
        document.getElementById('aiConfig').style.display = mode === 'ai' ? 'block' : 'none';

        this.saveToLocalStorage();
    }

    getCurrentMode() {
        return document.querySelector('.mode-tab.active').dataset.mode;
    }

    getConfig() {
        return {
            mode: this.getCurrentMode(),
            matchPrefixes: document.getElementById('matchPrefixes').value,
            sqlStartPrefix: document.getElementById('sqlStartPrefix').value,
            paramPrefix: document.getElementById('paramPrefix').value,
            stopWords: document.getElementById('stopWords').value,
            enableParamReplace: document.getElementById('enableParamReplace').checked,
            enableDeduplicate: document.getElementById('enableDeduplicate').checked,
            enableAIFallback: document.getElementById('enableAIFallback').checked,
            openaiApiKey: document.getElementById('openaiApiKey').value,
            openaiBaseUrl: document.getElementById('openaiBaseUrl').value,
            openaiModel: document.getElementById('openaiModel').value
        };
    }

    async extract() {
        const logContent = document.getElementById('logInput').value.trim();

        if (!logContent) {
            this.showToast('请输入日志内容', 'error');
            return;
        }

        const config = this.getConfig();
        const extractBtn = document.getElementById('extractBtn');
        const progressBar = document.getElementById('progressBar');

        extractBtn.disabled = true;
        progressBar.style.display = 'block';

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
                this.results = data.results;
                this.renderResults();
                this.showToast(`成功提取 ${data.count} 条SQL语句`, 'success');
                this.saveToLocalStorage();
            } else {
                this.showToast(data.error || '提取失败', 'error');
            }
        } catch (error) {
            this.showToast('请求失败: ' + error.message, 'error');
        } finally {
            extractBtn.disabled = false;
            progressBar.style.display = 'none';
        }
    }

    renderResults() {
        const container = document.getElementById('outputContainer');

        if (this.results.length === 0) {
            container.innerHTML = `
                <div class="empty-state">
                    <div class="empty-icon">🔍</div>
                    <p>未提取到SQL语句</p>
                    <p class="empty-hint">请调整匹配前缀或检查日志格式</p>
                </div>
            `;
            return;
        }

        container.innerHTML = this.results.map((r, index) => {
            const typeClass = r.type.toLowerCase().replace(' ', '-') || 'unknown';
            const paramMismatch = !r.param_count_match ? '<span class="param-mismatch">参数数量不匹配</span>' : '';
            const paramsStr = r.params && r.params.length > 0
                ? `参数: [${r.params.map(p => p || 'NULL').join(', ')}] ${paramMismatch}`
                : '';

            return `
                <div class="sql-item" data-index="${index}">
                    <div class="sql-header">
                        <span class="sql-type ${typeClass}">${r.type || 'Unknown'}</span>
                        <div class="sql-actions">
                            <button class="btn btn-small btn-secondary" onclick="app.formatOne(${index})">格式化</button>
                            <button class="btn btn-small btn-secondary" onclick="app.copyOne(${index})">复制</button>
                        </div>
                    </div>
                    ${paramsStr ? `<div class="sql-params">${paramsStr}</div>` : ''}
                    <pre class="sql-content unformatted">${this.escapeHtml(r.sql)}</pre>
                </div>
            `;
        }).join('');
    }

    async handleFileUpload(e) {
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
                this.updateCharCount();
                document.getElementById('fileInfo').textContent = `${files.length} 个文件`;
                this.showToast(`成功加载 ${data.files.length} 个文件`, 'success');
                this.saveToLocalStorage();
            } else {
                this.showToast(data.errors?.join(', ') || '文件处理失败', 'error');
            }
        } catch (error) {
            this.showToast('上传失败: ' + error.message, 'error');
        }

        e.target.value = '';
    }

    updateCharCount() {
        const content = document.getElementById('logInput').value;
        document.getElementById('charCount').textContent = `${content.length} 字符`;
    }

    async copyOne(index) {
        const sql = this.results[index].sql;
        await navigator.clipboard.writeText(sql);
        this.showToast('已复制到剪贴板', 'success');
    }

    async copyAll() {
        if (this.results.length === 0) return;
        const allSQL = this.results.map(r => r.sql + ';').join('\n\n');
        await navigator.clipboard.writeText(allSQL);
        this.showToast(`已复制 ${this.results.length} 条SQL`, 'success');
    }

    async formatOne(index) {
        const sql = this.results[index].sql;

        try {
            const response = await fetch('/api/format', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ sql })
            });

            const data = await response.json();

            if (data.success) {
                const item = document.querySelector(`.sql-item[data-index="${index}"] .sql-content`);
                item.textContent = data.formatted;
                item.classList.remove('unformatted');
            }
        } catch (error) {
            this.showToast('格式化失败', 'error');
        }
    }

    async formatAll() {
        for (let i = 0; i < this.results.length; i++) {
            await this.formatOne(i);
        }
        this.showToast('格式化完成', 'success');
    }

    exportSQL() {
        if (this.results.length === 0) {
            this.showToast('没有可导出的SQL', 'error');
            return;
        }

        const content = this.results.map((r, i) =>
            `-- ${i + 1}. ${r.type}\n${r.sql};\n`
        ).join('\n');

        const blob = new Blob([content], { type: 'text/plain;charset=utf-8' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `extracted_${new Date().toISOString().slice(0, 10)}.sql`;
        a.click();
        URL.revokeObjectURL(url);

        this.showToast('导出成功', 'success');
    }

    clearAll() {
        document.getElementById('logInput').value = '';
        document.getElementById('fileInfo').textContent = '';
        this.results = [];
        this.renderResults();
        this.updateCharCount();
        localStorage.removeItem('logSqlExtractor');
        this.showToast('已清空', 'success');
    }

    async testConnection() {
        const apiKey = document.getElementById('openaiApiKey').value;
        const baseUrl = document.getElementById('openaiBaseUrl').value;
        const statusEl = document.getElementById('connectionStatus');

        if (!apiKey) {
            statusEl.textContent = '请输入API Key';
            statusEl.className = 'error';
            return;
        }

        const formData = new FormData();
        formData.append('api_key', apiKey);
        formData.append('base_url', baseUrl);

        try {
            const response = await fetch('/api/ai/test', {
                method: 'POST',
                body: formData
            });

            const data = await response.json();

            if (data.success) {
                statusEl.textContent = '✓ 连接成功';
                statusEl.className = 'success';
            } else {
                statusEl.textContent = '✗ 连接失败: ' + data.error?.slice(0, 30);
                statusEl.className = 'error';
            }
        } catch (error) {
            statusEl.textContent = '✗ 请求失败';
            statusEl.className = 'error';
        }

        setTimeout(() => {
            statusEl.textContent = '';
        }, 5000);
    }

    /**
     * 保存AI配置到localStorage
     */
    saveAIConfig() {
        const config = {
            mode: this.getCurrentMode(),
            openaiApiKey: document.getElementById('openaiApiKey').value,
            openaiBaseUrl: document.getElementById('openaiBaseUrl').value,
            openaiModel: document.getElementById('openaiModel').value,
            matchPrefixes: document.getElementById('matchPrefixes').value,
            sqlStartPrefix: document.getElementById('sqlStartPrefix').value,
            paramPrefix: document.getElementById('paramPrefix').value,
            stopWords: document.getElementById('stopWords').value,
            enableParamReplace: document.getElementById('enableParamReplace').checked,
            enableDeduplicate: document.getElementById('enableDeduplicate').checked,
            enableAIFallback: document.getElementById('enableAIFallback').checked
        };

        localStorage.setItem('aiConfig', JSON.stringify(config));

        const statusEl = document.getElementById('saveConfigStatus');
        statusEl.textContent = '✓ 配置已保存';
        statusEl.className = 'success';

        setTimeout(() => {
            statusEl.textContent = '';
        }, 3000);

        this.showToast('AI配置已保存', 'success');
    }

    /**
     * 从localStorage加载AI配置
     */
    loadAIConfig() {
        try {
            const saved = localStorage.getItem('aiConfig');
            if (!saved) return;

            const config = JSON.parse(saved);

            if (config.mode) {
                this.switchMode(config.mode);
            }
            if (config.openaiApiKey) {
                document.getElementById('openaiApiKey').value = config.openaiApiKey;
            }
            if (config.openaiBaseUrl) {
                document.getElementById('openaiBaseUrl').value = config.openaiBaseUrl;
            }
            if (config.openaiModel) {
                document.getElementById('openaiModel').value = config.openaiModel;
            }
            if (config.matchPrefixes !== undefined) {
                document.getElementById('matchPrefixes').value = config.matchPrefixes;
            }
            if (config.sqlStartPrefix !== undefined) {
                document.getElementById('sqlStartPrefix').value = config.sqlStartPrefix;
            }
            if (config.paramPrefix !== undefined) {
                document.getElementById('paramPrefix').value = config.paramPrefix;
            }
            if (config.stopWords !== undefined) {
                document.getElementById('stopWords').value = config.stopWords;
            }
            if (config.enableParamReplace !== undefined) {
                document.getElementById('enableParamReplace').checked = config.enableParamReplace;
            }
            if (config.enableDeduplicate !== undefined) {
                document.getElementById('enableDeduplicate').checked = config.enableDeduplicate;
            }
            if (config.enableAIFallback !== undefined) {
                document.getElementById('enableAIFallback').checked = config.enableAIFallback;
            }
        } catch (e) {
            console.warn('加载AI配置失败', e);
        }
    }

    saveToLocalStorage() {
        const data = {
            logContent: document.getElementById('logInput').value,
            config: this.getConfig(),
            results: this.results
        };
        localStorage.setItem('logSqlExtractor', JSON.stringify(data));
    }

    loadFromLocalStorage() {
        this.loadAIConfig();

        try {
            const saved = localStorage.getItem('logSqlExtractor');
            if (!saved) return;

            const data = JSON.parse(saved);

            if (data.logContent) {
                document.getElementById('logInput').value = data.logContent;
                this.updateCharCount();
            }

            if (data.results && data.results.length > 0) {
                this.results = data.results;
                this.renderResults();
            }
        } catch (e) {
            console.warn('Load from localStorage failed', e);
        }
    }

    showToast(message, type = '') {
        const toast = document.getElementById('toast');
        toast.textContent = message;
        toast.className = 'toast show ' + type;

        setTimeout(() => {
            toast.classList.remove('show');
        }, 3000);
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}

const app = new LogSQLExtractor();
