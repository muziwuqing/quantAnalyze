// 全局变量
let apiBaseURL = 'http://localhost:8000';
let charts = {};
let currentStock = null;
let strategies = [];
let websocket = null;
let wsConnectionId = null;
let subscribedSymbols = new Set();

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', function() {
    initializeDashboard();
    setupEventListeners();
    loadSystemStatus();
    initializeWebSocket();
});

// 初始化仪表盘
function initializeDashboard() {
    loadPortfolioData();
    loadRecentSignals();
    initializeCharts();
}

// 设置事件监听器
function setupEventListeners() {
    // 股票搜索
    document.getElementById('stock-search-btn').addEventListener('click', searchStocks);
    document.getElementById('stock-search-input').addEventListener('keypress', function(e) {
        if (e.key === 'Enter') {
            searchStocks();
        }
    });

    // 时间范围选择
    document.getElementById('time-range-select').addEventListener('change', function() {
        if (currentStock) {
            loadStockData(currentStock);
        }
    });

    // 回测表单
    document.getElementById('backtest-form').addEventListener('submit', function(e) {
        e.preventDefault();
        runBacktest();
    });

    // 数据源配置
    document.getElementById('data-source-form').addEventListener('submit', function(e) {
        e.preventDefault();
        saveDataSourceConfig();
    });

    // 交易设置
    document.getElementById('trading-settings-form').addEventListener('submit', function(e) {
        e.preventDefault();
        saveTradingSettings();
    });

    // 策略表单
    document.getElementById('strategy-form').addEventListener('submit', function(e) {
        e.preventDefault();
        saveStrategy();
    });

    // 策略类型选择
    document.getElementById('strategy-type').addEventListener('change', function() {
        loadStrategyParameters(this.value);
    });

    // 保存策略按钮
    document.getElementById('save-strategy-btn').addEventListener('click', saveStrategy);
}

// 加载组合数据
async function loadPortfolioData() {
    try {
        const response = await fetch(`${apiBaseURL}/api/risk/performance`);
        const data = await response.json();

        // 更新仪表盘数据
        document.getElementById('total-assets').textContent = formatCurrency(data.total_value || 0);
        document.getElementById('daily-profit').textContent = formatCurrency(data.daily_profit || 0, true);
        document.getElementById('position-count').textContent = data.position_count || 0;
        
        // 更新风险等级
        const riskLevel = data.risk_level || 'low';
        const riskElement = document.getElementById('risk-level');
        riskElement.textContent = getRiskLevelText(riskLevel);
        riskElement.className = `h5 mb-0 font-weight-bold risk-${riskLevel}`;

        // 更新图表
        updateAssetChart(data.equity_curve || []);
        updatePositionChart(data.positions || []);

    } catch (error) {
        console.error('加载组合数据失败:', error);
        showNotification('加载组合数据失败', 'error');
    }
}

// 加载最新交易信号
async function loadRecentSignals() {
    try {
        // 模拟信号数据（实际应该从API获取）
        const signals = [
            {
                timestamp: new Date().toISOString(),
                symbol: '000001',
                name: '平安银行',
                action: 'BUY',
                price: 12.50,
                strength: 0.8,
                strategy: 'MA交叉策略',
                reason: '金叉形成，成交量放大'
            },
            {
                timestamp: new Date(Date.now() - 3600000).toISOString(),
                symbol: '000002',
                name: '万科A',
                action: 'SELL',
                price: 18.30,
                strength: 0.7,
                strategy: 'RSI策略',
                reason: 'RSI超买，建议减仓'
            }
        ];

        const tbody = document.querySelector('#signals-table tbody');
        tbody.innerHTML = '';

        signals.forEach(signal => {
            const row = createSignalRow(signal);
            tbody.appendChild(row);
        });

    } catch (error) {
        console.error('加载交易信号失败:', error);
    }
}

// 创建信号行
function createSignalRow(signal) {
    const row = document.createElement('tr');
    
    const actionClass = signal.action === 'BUY' ? 'signal-buy' : 
                       signal.action === 'SELL' ? 'signal-sell' : 'signal-hold';
    
    const actionText = signal.action === 'BUY' ? '买入' : 
                      signal.action === 'SELL' ? '卖出' : '持有';

    row.innerHTML = `
        <td>${formatDateTime(signal.timestamp)}</td>
        <td>${signal.symbol}</td>
        <td>${signal.name}</td>
        <td><span class="badge ${actionClass}">${actionText}</span></td>
        <td>¥${signal.price.toFixed(2)}</td>
        <td>
            <div class="signal-strength">
                <div class="signal-strength-fill" style="width: ${signal.strength * 100}%"></div>
            </div>
        </td>
        <td>${signal.strategy}</td>
        <td>
            <button class="btn btn-sm btn-outline-primary" onclick="executeSignal('${signal.symbol}', '${signal.action}')">
                执行
            </button>
        </td>
    `;
    
    return row;
}

// 搜索股票
async function searchStocks() {
    const keyword = document.getElementById('stock-search-input').value.trim();
    if (!keyword) {
        showNotification('请输入搜索关键词', 'warning');
        return;
    }

    try {
        const response = await fetch(`${apiBaseURL}/api/stock/search?keyword=${encodeURIComponent(keyword)}`);
        const data = await response.json();

        displaySearchResults(data.results);

    } catch (error) {
        console.error('搜索股票失败:', error);
        showNotification('搜索股票失败', 'error');
    }
}

// 显示搜索结果
function displaySearchResults(results) {
    const resultsDiv = document.getElementById('search-results');
    
    if (results.length === 0) {
        resultsDiv.innerHTML = '<div class="alert alert-info">未找到匹配的股票</div>';
        resultsDiv.style.display = 'block';
        return;
    }

    let html = '<div class="row">';
    results.forEach(stock => {
        html += `
            <div class="col-md-6 mb-2">
                <div class="card">
                    <div class="card-body py-2">
                        <div class="d-flex justify-content-between align-items-center">
                            <div>
                                <h6 class="mb-0">${stock.name}</h6>
                                <small class="text-muted">${stock.symbol}</small>
                            </div>
                            <button class="btn btn-sm btn-primary" onclick="selectStock('${stock.symbol}')">
                                查看
                            </button>
                        </div>
                    </div>
                </div>
            </div>
        `;
    });
    html += '</div>';

    resultsDiv.innerHTML = html;
    resultsDiv.style.display = 'block';
}

// 选择股票
async function selectStock(symbol) {
    currentStock = symbol;
    await loadStockData(symbol);
    
    // 订阅实时数据
    subscribeToStock(symbol);
    
    // 切换到股票详情视图
    document.getElementById('search-results').style.display = 'none';
    document.getElementById('stock-details').style.display = 'block';
}

// 加载股票数据
async function loadStockData(symbol) {
    try {
        // 获取历史价格数据
        const timeRange = document.getElementById('time-range-select').value;
        const endDate = new Date();
        const startDate = getStartDateByRange(timeRange);
        
        const response = await fetch(
            `${apiBaseURL}/api/stock/historical?symbol=${symbol}&start_date=${formatDate(startDate)}&end_date=${formatDate(endDate)}`
        );
        const data = await response.json();

        // 更新价格图表
        updateStockPriceChart(data.data);
        
        // 加载技术指标
        await loadTechnicalIndicators(symbol);

    } catch (error) {
        console.error('加载股票数据失败:', error);
        showNotification('加载股票数据失败', 'error');
    }
}

// 加载技术指标
async function loadTechnicalIndicators(symbol) {
    try {
        // 获取各种技术指标
        const indicators = ['sma', 'ema', 'rsi', 'macd'];
        const indicatorsDiv = document.getElementById('technical-indicators');
        
        let html = '';
        for (const indicator of indicators) {
            const response = await fetch(`${apiBaseURL}/api/indicators/${indicator}?symbol=${symbol}`);
            const data = await response.json();
            
            html += `
                <div class="mb-3">
                    <h6>${indicator.toUpperCase()}</h6>
                    <div class="small text-muted">
                        当前值: ${data.values[data.values.length - 1]?.toFixed(2) || 'N/A'}
                    </div>
                </div>
            `;
        }
        
        indicatorsDiv.innerHTML = html;

    } catch (error) {
        console.error('加载技术指标失败:', error);
    }
}

// 加载策略列表
async function loadStrategies() {
    try {
        const response = await fetch(`${apiBaseURL}/api/strategies`);
        const data = await response.json();
        
        strategies = data.strategies;
        displayStrategies(strategies);
        
        // 更新回测页面的策略选择器
        updateBacktestStrategySelector(strategies);

    } catch (error) {
        console.error('加载策略列表失败:', error);
    }
}

// 显示策略列表
function displayStrategies(strategies) {
    const tbody = document.querySelector('#strategies-table tbody');
    tbody.innerHTML = '';
    
    strategies.forEach(strategy => {
        const row = document.createElement('tr');
        row.innerHTML = `
            <td>${strategy.name}</td>
            <td>${strategy.type}</td>
            <td>
                <span class="badge ${strategy.enabled ? 'bg-success' : 'bg-secondary'}">
                    ${strategy.enabled ? '启用' : '禁用'}
                </span>
            </td>
            <td>${strategy.return_rate ? (strategy.return_rate * 100).toFixed(2) + '%' : 'N/A'}</td>
            <td>${strategy.max_drawdown ? (strategy.max_drawdown * 100).toFixed(2) + '%' : 'N/A'}</td>
            <td>${strategy.sharpe_ratio ? strategy.sharpe_ratio.toFixed(2) : 'N/A'}</td>
            <td>
                <button class="btn btn-sm btn-outline-primary me-1" onclick="editStrategy('${strategy.name}')">
                    编辑
                </button>
                <button class="btn btn-sm btn-outline-danger" onclick="deleteStrategy('${strategy.name}')">
                    删除
                </button>
            </td>
        `;
        tbody.appendChild(row);
    });
}

// 加载风险数据
async function loadRiskData() {
    try {
        // 加载风险概览
        const performanceResponse = await fetch(`${apiBaseURL}/api/risk/performance`);
        const performanceData = await performanceResponse.json();
        
        document.getElementById('portfolio-volatility').textContent = 
            (performanceData.volatility * 100).toFixed(2) + '%';
        document.getElementById('max-drawdown').textContent = 
            (performanceData.max_drawdown * 100).toFixed(2) + '%';
        document.getElementById('var-95').textContent = 
            formatCurrency(performanceData.var_95 || 0);
        document.getElementById('beta-coefficient').textContent = 
            performanceData.beta?.toFixed(2) || '0.00';

        // 加载风险警报
        const alertsResponse = await fetch(`${apiBaseURL}/api/risk/alerts`);
        const alertsData = await alertsResponse.json();
        
        displayRiskAlerts(alertsData.alerts);

        // 加载仓位数据
        loadPositions();

    } catch (error) {
        console.error('加载风险数据失败:', error);
    }
}

// 显示风险警报
function displayRiskAlerts(alerts) {
    const alertsDiv = document.getElementById('risk-alerts');
    
    if (alerts.length === 0) {
        alertsDiv.innerHTML = '<div class="alert alert-success">当前无风险警报</div>';
        return;
    }

    let html = '';
    alerts.forEach(alert => {
        const alertClass = alert.level === 'high' ? 'alert-danger' : 
                          alert.level === 'medium' ? 'alert-warning' : 'alert-info';
        
        html += `
            <div class="alert ${alertClass} alert-dismissible fade show" role="alert">
                <strong>${alert.symbol}</strong> - ${alert.message}
                <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
            </div>
        `;
    });
    
    alertsDiv.innerHTML = html;
}

// 加载仓位数据
async function loadPositions() {
    try {
        // 模拟仓位数据（实际应该从API获取）
        const positions = [
            {
                symbol: '000001',
                name: '平安银行',
                quantity: 1000,
                cost_price: 12.00,
                current_price: 12.50,
                stop_loss: 11.40
            },
            {
                symbol: '000002',
                name: '万科A',
                quantity: 500,
                cost_price: 18.50,
                current_price: 18.30,
                stop_loss: 17.58
            }
        ];

        const tbody = document.querySelector('#positions-table tbody');
        tbody.innerHTML = '';

        positions.forEach(position => {
            const row = createPositionRow(position);
            tbody.appendChild(row);
        });

    } catch (error) {
        console.error('加载仓位数据失败:', error);
    }
}

// 创建仓位行
function createPositionRow(position) {
    const row = document.createElement('tr');
    
    const marketValue = position.quantity * position.current_price;
    const profit = (position.current_price - position.cost_price) * position.quantity;
    const profitRate = ((position.current_price - position.cost_price) / position.cost_price) * 100;
    
    const profitClass = profit >= 0 ? 'profit-positive' : 'profit-negative';
    
    row.innerHTML = `
        <td>${position.symbol}</td>
        <td>${position.name}</td>
        <td>${position.quantity}</td>
        <td>¥${position.cost_price.toFixed(2)}</td>
        <td>¥${position.current_price.toFixed(2)}</td>
        <td>¥${marketValue.toFixed(2)}</td>
        <td class="${profitClass}">${formatCurrency(profit, true)}</td>
        <td class="${profitClass}">${profitRate.toFixed(2)}%</td>
        <td>¥${position.stop_loss.toFixed(2)}</td>
        <td>
            <button class="btn btn-sm btn-outline-danger" onclick="closePosition('${position.symbol}')">
                平仓
            </button>
        </td>
    `;
    
    return row;
}

// 运行回测
async function runBacktest() {
    const formData = new FormData(document.getElementById('backtest-form'));
    const symbols = document.getElementById('backtest-symbols').value.split(',').map(s => s.trim());
    
    const backtestConfig = {
        symbols: symbols,
        start_date: formData.get('start_date'),
        end_date: formData.get('end_date'),
        initial_capital: parseFloat(formData.get('initial_capital')),
        commission_rate: parseFloat(formData.get('commission_rate')),
        position_size: parseFloat(formData.get('position_size'))
    };

    try {
        const response = await fetch(`${apiBaseURL}/api/backtest/run`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(backtestConfig)
        });
        
        const data = await response.json();
        displayBacktestResults(data);

    } catch (error) {
        console.error('运行回测失败:', error);
        showNotification('运行回测失败', 'error');
    }
}

// 显示回测结果
function displayBacktestResults(results) {
    const resultsDiv = document.getElementById('backtest-results');
    resultsDiv.style.display = 'block';
    
    // 更新回测图表
    updateBacktestChart(results.equity_curve);
    
    // 更新回测统计
    const statsDiv = document.getElementById('backtest-stats');
    statsDiv.innerHTML = `
        <div class="row">
            <div class="col-sm-6 mb-3">
                <div class="small text-gray-500">总收益率</div>
                <div class="h5 mb-0 ${results.total_return >= 0 ? 'profit-positive' : 'profit-negative'}">
                    ${(results.total_return * 100).toFixed(2)}%
                </div>
            </div>
            <div class="col-sm-6 mb-3">
                <div class="small text-gray-500">年化收益率</div>
                <div class="h5 mb-0 ${results.annual_return >= 0 ? 'profit-positive' : 'profit-negative'}">
                    ${(results.annual_return * 100).toFixed(2)}%
                </div>
            </div>
            <div class="col-sm-6 mb-3">
                <div class="small text-gray-500">最大回撤</div>
                <div class="h5 mb-0 text-danger">
                    ${(results.max_drawdown * 100).toFixed(2)}%
                </div>
            </div>
            <div class="col-sm-6 mb-3">
                <div class="small text-gray-500">夏普比率</div>
                <div class="h5 mb-0">
                    ${results.sharpe_ratio?.toFixed(2) || 'N/A'}
                </div>
            </div>
            <div class="col-sm-6 mb-3">
                <div class="small text-gray-500">交易次数</div>
                <div class="h5 mb-0">
                    ${results.total_trades || 0}
                </div>
            </div>
            <div class="col-sm-6 mb-3">
                <div class="small text-gray-500">胜率</div>
                <div class="h5 mb-0">
                    ${(results.win_rate * 100).toFixed(2)}%
                </div>
            </div>
        </div>
    `;
    
    // 滚动到结果区域
    resultsDiv.scrollIntoView({ behavior: 'smooth' });
}

// 加载系统状态
async function loadSystemStatus() {
    try {
        const response = await fetch(`${apiBaseURL}/api/system/status`);
        const data = await response.json();
        
        const statusDiv = document.getElementById('system-status');
        statusDiv.innerHTML = `
            <div class="row">
                <div class="col-md-4">
                    <div class="mb-3">
                        <div class="small text-gray-500">数据管理器</div>
                        <div class="d-flex align-items-center">
                            <span class="badge ${data.services.data_manager.status === 'running' ? 'bg-success' : 'bg-danger'}">
                                ${data.services.data_manager.status === 'running' ? '运行中' : '已停止'}
                            </span>
                            <small class="text-muted ms-2">
                                可用数据源: ${data.services.data_manager.available_providers}
                            </small>
                        </div>
                    </div>
                </div>
                <div class="col-md-4">
                    <div class="mb-3">
                        <div class="small text-gray-500">策略管理器</div>
                        <div class="d-flex align-items-center">
                            <span class="badge ${data.services.strategies.status === 'running' ? 'bg-success' : 'bg-danger'}">
                                ${data.services.strategies.status === 'running' ? '运行中' : '已停止'}
                            </span>
                            <small class="text-muted ms-2">
                                活跃策略: ${data.services.strategies.active_strategies}/${data.services.strategies.total_strategies}
                            </small>
                        </div>
                    </div>
                </div>
                <div class="col-md-4">
                    <div class="mb-3">
                        <div class="small text-gray-500">风险管理器</div>
                        <div class="d-flex align-items-center">
                            <span class="badge ${data.services.risk_manager.status === 'running' ? 'bg-success' : 'bg-danger'}">
                                ${data.services.risk_manager.status === 'running' ? '运行中' : '已停止'}
                            </span>
                            <small class="text-muted ms-2">
                                监控: ${data.services.risk_manager.monitoring_active ? '启用' : '禁用'}
                            </small>
                        </div>
                    </div>
                </div>
            </div>
            <div class="small text-muted">
                最后更新: ${formatDateTime(data.timestamp)}
            </div>
        `;

    } catch (error) {
        console.error('加载系统状态失败:', error);
    }
}

// 初始化图表
function initializeCharts() {
    // 资产走势图
    const assetCtx = document.getElementById('assetChart').getContext('2d');
    charts.asset = new Chart(assetCtx, {
        type: 'line',
        data: {
            labels: [],
            datasets: [{
                label: '总资产',
                data: [],
                borderColor: '#4e73df',
                backgroundColor: 'rgba(78, 115, 223, 0.05)',
                borderWidth: 2,
                fill: true,
                tension: 0.4
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    display: false
                }
            },
            scales: {
                x: {
                    grid: {
                        display: false
                    }
                },
                y: {
                    beginAtZero: false,
                    ticks: {
                        callback: function(value) {
                            return '¥' + value.toLocaleString();
                        }
                    }
                }
            }
        }
    });

    // 持仓分布图
    const positionCtx = document.getElementById('positionChart').getContext('2d');
    charts.position = new Chart(positionCtx, {
        type: 'doughnut',
        data: {
            labels: [],
            datasets: [{
                data: [],
                backgroundColor: [
                    '#4e73df',
                    '#1cc88a',
                    '#36b9cc',
                    '#f6c23e',
                    '#e74a3b'
                ],
                borderWidth: 0
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'bottom'
                }
            }
        }
    });
}

// 更新资产图表
function updateAssetChart(data) {
    if (!charts.asset || data.length === 0) return;

    const labels = data.map(item => formatDateTime(item.timestamp));
    const values = data.map(item => item.value);

    charts.asset.data.labels = labels;
    charts.asset.data.datasets[0].data = values;
    charts.asset.update();
}

// 更新持仓图表
function updatePositionChart(positions) {
    if (!charts.position || positions.length === 0) return;

    const labels = positions.map(p => p.symbol);
    const values = positions.map(p => p.market_value);

    charts.position.data.labels = labels;
    charts.position.data.datasets[0].data = values;
    charts.position.update();
}

// 更新股票价格图表
function updateStockPriceChart(data) {
    const ctx = document.getElementById('stock-price-chart');
    if (!ctx) return;

    if (charts.stockPrice) {
        charts.stockPrice.destroy();
    }

    const labels = data.map(item => formatDateTime(item.datetime));
    const prices = data.map(item => item.close);

    charts.stockPrice = new Chart(ctx.getContext('2d'), {
        type: 'line',
        data: {
            labels: labels,
            datasets: [{
                label: '收盘价',
                data: prices,
                borderColor: '#4e73df',
                backgroundColor: 'rgba(78, 115, 223, 0.05)',
                borderWidth: 2,
                fill: true,
                tension: 0.4
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    display: false
                }
            },
            scales: {
                x: {
                    grid: {
                        display: false
                    }
                },
                y: {
                    beginAtZero: false,
                    ticks: {
                        callback: function(value) {
                            return '¥' + value.toFixed(2);
                        }
                    }
                }
            }
        }
    });
}

// 更新回测图表
function updateBacktestChart(data) {
    const ctx = document.getElementById('backtest-chart');
    if (!ctx) return;

    if (charts.backtest) {
        charts.backtest.destroy();
    }

    const labels = data.map(item => formatDateTime(item.date));
    const values = data.map(item => item.portfolio_value);
    const benchmark = data.map(item => item.benchmark_value);

    charts.backtest = new Chart(ctx.getContext('2d'), {
        type: 'line',
        data: {
            labels: labels,
            datasets: [{
                label: '策略收益',
                data: values,
                borderColor: '#4e73df',
                backgroundColor: 'rgba(78, 115, 223, 0.05)',
                borderWidth: 2,
                fill: true,
                tension: 0.4
            }, {
                label: '基准收益',
                data: benchmark,
                borderColor: '#858796',
                backgroundColor: 'rgba(133, 135, 150, 0.05)',
                borderWidth: 2,
                fill: false,
                tension: 0.4
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'top'
                }
            },
            scales: {
                x: {
                    grid: {
                        display: false
                    }
                },
                y: {
                    beginAtZero: false,
                    ticks: {
                        callback: function(value) {
                            return '¥' + value.toLocaleString();
                        }
                    }
                }
            }
        }
    });
}

// 加载策略参数
function loadStrategyParameters(strategyType) {
    const parametersDiv = document.getElementById('strategy-parameters');
    
    const parameters = {
        'ma_cross': `
            <div class="row">
                <div class="col-md-6">
                    <div class="mb-3">
                        <label class="form-label">短期周期</label>
                        <input type="number" class="form-control" name="short_period" value="10" min="5" max="50">
                    </div>
                </div>
                <div class="col-md-6">
                    <div class="mb-3">
                        <label class="form-label">长期周期</label>
                        <input type="number" class="form-control" name="long_period" value="30" min="20" max="200">
                    </div>
                </div>
            </div>
        `,
        'rsi': `
            <div class="row">
                <div class="col-md-6">
                    <div class="mb-3">
                        <label class="form-label">RSI周期</label>
                        <input type="number" class="form-control" name="period" value="14" min="5" max="30">
                    </div>
                </div>
                <div class="col-md-6">
                    <div class="mb-3">
                        <label class="form-label">超买阈值</label>
                        <input type="number" class="form-control" name="overbought" value="70" min="50" max="90">
                    </div>
                </div>
            </div>
        `,
        'macd': `
            <div class="row">
                <div class="col-md-4">
                    <div class="mb-3">
                        <label class="form-label">快线周期</label>
                        <input type="number" class="form-control" name="fast_period" value="12" min="5" max="20">
                    </div>
                </div>
                <div class="col-md-4">
                    <div class="mb-3">
                        <label class="form-label">慢线周期</label>
                        <input type="number" class="form-control" name="slow_period" value="26" min="20" max="40">
                    </div>
                </div>
                <div class="col-md-4">
                    <div class="mb-3">
                        <label class="form-label">信号线周期</label>
                        <input type="number" class="form-control" name="signal_period" value="9" min="5" max="15">
                    </div>
                </div>
            </div>
        `,
        'bollinger': `
            <div class="row">
                <div class="col-md-6">
                    <div class="mb-3">
                        <label class="form-label">周期</label>
                        <input type="number" class="form-control" name="period" value="20" min="10" max="50">
                    </div>
                </div>
                <div class="col-md-6">
                    <div class="mb-3">
                        <label class="form-label">标准差倍数</label>
                        <input type="number" class="form-control" name="std_dev" value="2" min="1" max="3" step="0.1">
                    </div>
                </div>
            </div>
        `
    };
    
    parametersDiv.innerHTML = parameters[strategyType] || '';
}

// 更新回测策略选择器
function updateBacktestStrategySelector(strategies) {
    const selector = document.getElementById('backtest-strategy');
    selector.innerHTML = '';
    
    strategies.forEach(strategy => {
        const option = document.createElement('option');
        option.value = strategy.name;
        option.textContent = strategy.name;
        option.selected = strategy.enabled;
        selector.appendChild(option);
    });
}

// 工具函数
function formatCurrency(value, showSign = false) {
    const sign = showSign && value >= 0 ? '+' : '';
    return sign + '¥' + Math.abs(value).toLocaleString('zh-CN', {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    });
}

function formatDateTime(timestamp) {
    const date = new Date(timestamp);
    return date.toLocaleString('zh-CN', {
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit'
    });
}

function formatDate(date) {
    return date.toISOString().split('T')[0];
}

function getStartDateByRange(range) {
    const now = new Date();
    const startDate = new Date();
    
    switch (range) {
        case '1d':
            startDate.setDate(now.getDate() - 1);
            break;
        case '1w':
            startDate.setDate(now.getDate() - 7);
            break;
        case '1m':
            startDate.setMonth(now.getMonth() - 1);
            break;
        case '3m':
            startDate.setMonth(now.getMonth() - 3);
            break;
        case '6m':
            startDate.setMonth(now.getMonth() - 6);
            break;
        case '1y':
            startDate.setFullYear(now.getFullYear() - 1);
            break;
        default:
            startDate.setMonth(now.getMonth() - 1);
    }
    
    return startDate;
}

function getRiskLevelText(level) {
    const levels = {
        'low': '低',
        'medium': '中',
        'high': '高'
    };
    return levels[level] || '未知';
}

function showNotification(message, type = 'info') {
    // 创建通知元素
    const notification = document.createElement('div');
    notification.className = `alert alert-${type} alert-dismissible fade show position-fixed`;
    notification.style.top = '20px';
    notification.style.right = '20px';
    notification.style.zIndex = '9999';
    notification.innerHTML = `
        ${message}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;
    
    document.body.appendChild(notification);
    
    // 3秒后自动消失
    setTimeout(() => {
        notification.remove();
    }, 3000);
}

// 交易操作函数
async function executeSignal(symbol, action) {
    if (!confirm(`确认执行${action === 'BUY' ? '买入' : '卖出'}操作？`)) {
        return;
    }
    
    try {
        // 这里应该调用实际的交易API
        showNotification(`${action === 'BUY' ? '买入' : '卖出'}订单已提交`, 'success');
        
        // 刷新数据
        loadPortfolioData();
        loadRecentSignals();
        
    } catch (error) {
        console.error('执行交易失败:', error);
        showNotification('执行交易失败', 'error');
    }
}

async function closePosition(symbol) {
    if (!confirm(`确认平仓 ${symbol}？`)) {
        return;
    }
    
    try {
        // 这里应该调用实际的平仓API
        showNotification(`平仓订单已提交`, 'success');
        
        // 刷新数据
        loadPortfolioData();
        loadRiskData();
        
    } catch (error) {
        console.error('平仓失败:', error);
        showNotification('平仓失败', 'error');
    }
}

// 配置保存函数
async function saveDataSourceConfig() {
    try {
        const formData = new FormData(document.getElementById('data-source-form'));
        const config = {
            primary_source: formData.get('primary-data-source'),
            tushare_token: formData.get('tushare-token')
        };
        
        const response = await fetch(`${apiBaseURL}/api/config/data_source`, {
            method: 'PUT',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(config)
        });
        
        if (response.ok) {
            showNotification('数据源配置已保存', 'success');
        } else {
            throw new Error('保存失败');
        }
    } catch (error) {
        console.error('保存配置失败:', error);
        showNotification('保存配置失败', 'error');
    }
}

async function saveTradingSettings() {
    try {
        const formData = new FormData(document.getElementById('trading-settings-form'));
        const config = {
            default_stop_loss: parseFloat(formData.get('default-stop-loss')),
            max_position_ratio: parseFloat(formData.get('max-position-ratio')),
            decision_mode: formData.get('decision-mode')
        };
        
        const response = await fetch(`${apiBaseURL}/api/config/trading`, {
            method: 'PUT',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(config)
        });
        
        if (response.ok) {
            showNotification('交易设置已保存', 'success');
        } else {
            throw new Error('保存失败');
        }
    } catch (error) {
        console.error('保存设置失败:', error);
        showNotification('保存设置失败', 'error');
    }
}

// 加载配置到表单
async function loadConfigToForms() {
    try {
        const response = await fetch(`${apiBaseURL}/api/config/full`);
        const config = await response.json();
        
        // 数据源配置
        if (config.data_source) {
            document.getElementById('primary-data-source').value = config.data_source.primary_source || 'tushare';
            document.getElementById('tushare-token').value = config.data_source.tushare_token || '';
        }
        
        // 交易设置
        if (config.trading) {
            document.getElementById('default-stop-loss').value = config.trading.default_stop_loss || 0.05;
            document.getElementById('max-position-ratio').value = config.trading.max_position_ratio || 0.3;
            document.getElementById('decision-mode').value = config.trading.decision_mode || 'balanced';
        }
        
    } catch (error) {
        console.error('加载配置失败:', error);
    }
}

// 导出配置
async function exportConfig(format = 'yaml') {
    try {
        const response = await fetch(`${apiBaseURL}/api/config/export?format=${format}`, {
            method: 'POST'
        });
        
        const data = await response.json();
        
        if (response.ok) {
            showNotification(`配置已导出: ${data.filename}`, 'success');
            
            // 创建下载链接
            const a = document.createElement('a');
            a.href = `${apiBaseURL}/exports/${data.filename}`;
            a.download = data.filename;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
        } else {
            throw new Error(data.detail || '导出失败');
        }
    } catch (error) {
        console.error('导出配置失败:', error);
        showNotification('导出配置失败', 'error');
    }
}

// 验证配置
async function validateConfig() {
    try {
        const response = await fetch(`${apiBaseURL}/api/config/validate`);
        const result = await response.json();
        
        if (result.valid) {
            showNotification('配置验证通过', 'success');
        } else {
            let message = '配置验证失败:\n';
            if (result.errors.length > 0) {
                message += '错误: ' + result.errors.join(', ');
            }
            if (result.warnings.length > 0) {
                message += '\n警告: ' + result.warnings.join(', ');
            }
            showNotification(message, 'warning');
        }
        
        return result;
    } catch (error) {
        console.error('验证配置失败:', error);
        showNotification('验证配置失败', 'error');
        return null;
    }
}

// 重新加载配置
async function reloadConfig() {
    try {
        const response = await fetch(`${apiBaseURL}/api/config/reload`, {
            method: 'POST'
        });
        
        if (response.ok) {
            showNotification('配置已重新加载', 'success');
            loadConfigToForms();
            loadSystemStatus();
        } else {
            throw new Error('重新加载失败');
        }
    } catch (error) {
        console.error('重新加载配置失败:', error);
        showNotification('重新加载配置失败', 'error');
    }
}

async function saveStrategy() {
    try {
        // 这里应该调用实际的策略保存API
        showNotification('策略已保存', 'success');
        
        // 关闭模态框
        const modal = bootstrap.Modal.getInstance(document.getElementById('strategyModal'));
        modal.hide();
        
        // 刷新策略列表
        loadStrategies();
        
    } catch (error) {
        console.error('保存策略失败:', error);
        showNotification('保存策略失败', 'error');
    }
}

function editStrategy(strategyName) {
    // 加载策略配置到模态框
    const strategy = strategies.find(s => s.name === strategyName);
    if (strategy) {
        document.getElementById('strategy-name').value = strategy.name;
        document.getElementById('strategy-type').value = strategy.type;
        loadStrategyParameters(strategy.type);
        
        // 显示模态框
        const modal = new bootstrap.Modal(document.getElementById('strategyModal'));
        modal.show();
    }
}

async function deleteStrategy(strategyName) {
    if (!confirm(`确认删除策略 ${strategyName}？`)) {
        return;
    }
    
    try {
        // 这里应该调用实际的策略删除API
        showNotification('策略已删除', 'success');
        
        // 刷新策略列表
        loadStrategies();
        
    } catch (error) {
        console.error('删除策略失败:', error);
        showNotification('删除策略失败', 'error');
    }
}

// 页面切换事件
document.addEventListener('shown.bs.tab', function (e) {
    const target = e.target.getAttribute('href');
    
    switch (target) {
        case '#dashboard':
            loadPortfolioData();
            loadRecentSignals();
            break;
        case '#strategies':
            loadStrategies();
            break;
        case '#risk':
            loadRiskData();
            break;
        case '#settings':
            loadSystemStatus();
            loadConfigToForms();
            break;
    }
});

// WebSocket相关函数
function initializeWebSocket() {
    try {
        // 使用WebSocket连接
        const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const wsURL = `${wsProtocol}//${window.location.host}/ws`;
        
        websocket = new WebSocket(wsURL);
        
        websocket.onopen = function(event) {
            console.log('WebSocket连接已建立');
            showNotification('实时数据连接已建立', 'success');
            
            // 定期发送心跳
            setInterval(() => {
                if (websocket && websocket.readyState === WebSocket.OPEN) {
                    websocket.send(JSON.stringify({type: 'ping'}));
                }
            }, 30000);
        };
        
        websocket.onmessage = function(event) {
            try {
                const message = JSON.parse(event.data);
                handleWebSocketMessage(message);
            } catch (error) {
                console.error('解析WebSocket消息失败:', error);
            }
        };
        
        websocket.onclose = function(event) {
            console.log('WebSocket连接已关闭');
            showNotification('实时数据连接已断开', 'warning');
            
            // 尝试重新连接
            setTimeout(() => {
                if (!websocket || websocket.readyState === WebSocket.CLOSED) {
                    initializeWebSocket();
                }
            }, 5000);
        };
        
        websocket.onerror = function(error) {
            console.error('WebSocket错误:', error);
            showNotification('WebSocket连接错误', 'error');
        };
        
    } catch (error) {
        console.error('初始化WebSocket失败:', error);
        showNotification('无法建立实时数据连接', 'warning');
    }
}

function handleWebSocketMessage(message) {
    switch (message.type) {
        case 'stock_data':
            handleStockData(message.data);
            break;
        case 'trading_signal':
            handleTradingSignal(message.data);
            break;
        case 'risk_alert':
            handleRiskAlert(message.data);
            break;
        case 'system_status':
            handleSystemStatus(message.data);
            break;
        case 'pong':
            // 心跳响应，无需处理
            break;
        case 'subscriptions':
            updateSubscriptionsList(message.symbols);
            break;
        default:
            console.log('未知消息类型:', message.type, message);
    }
}

function handleStockData(data) {
    if (data.error) {
        console.error('股票数据错误:', data.error);
        return;
    }
    
    // 更新当前股票的图表
    if (currentStock === data.symbol) {
        updateStockPriceChartRealtime(data);
    }
    
    // 更新仪表盘中的持仓数据
    updatePositionDataRealtime(data);
    
    // 更新技术指标
    updateTechnicalIndicatorsRealtime(data);
}

function handleTradingSignal(signal) {
    // 添加到最新信号列表
    addSignalToTable(signal);
    
    // 显示通知
    const actionText = signal.action === 'BUY' ? '买入' : 
                      signal.action === 'SELL' ? '卖出' : '持有';
    showNotification(`${signal.symbol} ${actionText}信号: ${signal.reason}`, 'info');
}

function handleRiskAlert(alert) {
    // 显示风险警报
    showNotification(`风险警报: ${alert.message}`, 'warning');
    
    // 更新风险警报列表
    addRiskAlertToList(alert);
}

function handleSystemStatus(status) {
    // 更新连接状态指示器
    updateConnectionStatus(status);
}

function subscribeToStock(symbol) {
    if (!websocket || websocket.readyState !== WebSocket.OPEN) {
        showNotification('WebSocket未连接', 'warning');
        return;
    }
    
    if (!subscribedSymbols.has(symbol)) {
        websocket.send(JSON.stringify({
            type: 'subscribe',
            symbol: symbol
        }));
        subscribedSymbols.add(symbol);
        console.log(`订阅股票: ${symbol}`);
    }
}

function unsubscribeFromStock(symbol) {
    if (!websocket || websocket.readyState !== WebSocket.OPEN) {
        return;
    }
    
    if (subscribedSymbols.has(symbol)) {
        websocket.send(JSON.stringify({
            type: 'unsubscribe',
            symbol: symbol
        }));
        subscribedSymbols.delete(symbol);
        console.log(`取消订阅股票: ${symbol}`);
    }
}

function updateStockPriceChartRealtime(data) {
    if (!charts.stockPrice) return;
    
    const chart = charts.stockPrice;
    const timestamp = formatDateTime(data.timestamp);
    
    // 添加新数据点
    chart.data.labels.push(timestamp);
    chart.data.datasets[0].data.push(data.price);
    
    // 保持最多显示50个数据点
    if (chart.data.labels.length > 50) {
        chart.data.labels.shift();
        chart.data.datasets[0].data.shift();
    }
    
    chart.update('none'); // 无动画更新
}

function updatePositionDataRealtime(data) {
    // 查找对应的持仓行并更新
    const rows = document.querySelectorAll('#positions-table tbody tr');
    rows.forEach(row => {
        const symbolCell = row.cells[0];
        if (symbolCell && symbolCell.textContent === data.symbol) {
            // 更新当前价
            row.cells[4].textContent = `¥${data.price.toFixed(2)}`;
            
            // 重新计算盈亏
            const quantity = parseInt(row.cells[2].textContent);
            const costPrice = parseFloat(row.cells[3].textContent.replace('¥', ''));
            const marketValue = quantity * data.price;
            const profit = (data.price - costPrice) * quantity;
            const profitRate = ((data.price - costPrice) / costPrice) * 100;
            
            row.cells[5].textContent = `¥${marketValue.toFixed(2)}`;
            row.cells[6].textContent = formatCurrency(profit, true);
            row.cells[7].textContent = `${profitRate.toFixed(2)}%`;
            
            // 更新样式
            const profitClass = profit >= 0 ? 'profit-positive' : 'profit-negative';
            row.cells[6].className = profitClass;
            row.cells[7].className = profitClass;
        }
    });
}

function updateTechnicalIndicatorsRealtime(data) {
    if (!data.indicators || currentStock !== data.symbol) return;
    
    const indicatorsDiv = document.getElementById('technical-indicators');
    if (!indicatorsDiv) return;
    
    // 更新指标值
    Object.keys(data.indicators).forEach(indicator => {
        const value = data.indicators[indicator];
        const element = indicatorsDiv.querySelector(`[data-indicator="${indicator}"]`);
        if (element) {
            element.textContent = value.toFixed(2);
        }
    });
}

function addSignalToTable(signal) {
    const tbody = document.querySelector('#signals-table tbody');
    if (!tbody) return;
    
    // 检查是否已存在相同的信号
    const existingRows = tbody.querySelectorAll('tr');
    for (let row of existingRows) {
        if (row.cells[0].textContent === formatDateTime(signal.timestamp) &&
            row.cells[1].textContent === signal.symbol) {
            return; // 已存在，不重复添加
        }
    }
    
    // 在表格顶部添加新行
    const row = createSignalRow(signal);
    tbody.insertBefore(row, tbody.firstChild);
    
    // 保持最多显示20条记录
    while (tbody.children.length > 20) {
        tbody.removeChild(tbody.lastChild);
    }
}

function addRiskAlertToList(alert) {
    const alertsDiv = document.getElementById('risk-alerts');
    if (!alertsDiv) return;
    
    const alertClass = alert.level === 'high' ? 'alert-danger' : 
                      alert.level === 'medium' ? 'alert-warning' : 'alert-info';
    
    const alertElement = document.createElement('div');
    alertElement.className = `alert ${alertClass} alert-dismissible fade show`;
    alertElement.innerHTML = `
        <strong>${alert.symbol}</strong> - ${alert.message}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;
    
    // 在顶部添加新警报
    alertsDiv.insertBefore(alertElement, alertsDiv.firstChild);
    
    // 保持最多显示10条警报
    while (alertsDiv.children.length > 10) {
        alertsDiv.removeChild(alertsDiv.lastChild);
    }
}

function updateConnectionStatus(status) {
    const statusElement = document.querySelector('.navbar-text');
    if (statusElement) {
        const statusText = status.data_streamer_running ? '系统运行中' : '系统暂停';
        const statusClass = status.data_streamer_running ? 'text-success' : 'text-warning';
        
        statusElement.innerHTML = `<i class="bi bi-circle-fill ${statusClass}"></i> ${statusText}`;
    }
}

function updateSubscriptionsList(symbols) {
    subscribedSymbols = new Set(symbols);
    console.log('当前订阅:', Array.from(subscribedSymbols));
}

// 定时刷新数据
setInterval(() => {
    if (document.querySelector('#dashboard.active')) {
        loadPortfolioData();
        loadRecentSignals();
    }
}, 30000); // 30秒刷新一次