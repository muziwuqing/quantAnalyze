# 股票自动交易系统使用说明

## 系统概述

这是一个完整的股票自动交易系统，包含以下核心功能：
- 多数据源股票数据获取
- 技术指标计算和分析
- 交易策略管理和回测
- 风险管理和仓位控制
- 实时数据展示和Web界面
- 配置管理系统

## 快速开始

### 1. 环境准备

确保已安装Python 3.8+，然后安装依赖：

```bash
pip install -r requirements.txt
```

### 2. 配置系统

编辑 `config/system.yaml` 文件，配置数据库、Redis、数据源等参数。

### 3. 启动系统

```bash
python start.py
```

系统启动后，可以通过以下地址访问：
- Web界面: http://localhost:8000
- API文档: http://localhost:8000/docs
- WebSocket: ws://localhost:8000/ws

## 功能说明

### 仪表盘
- 显示总资产、今日收益、持仓数量和风险等级
- 资产走势图表和持仓分布图
- 最新交易信号列表

### 股票搜索与分析
- 搜索股票并查看详细信息
- 实时价格走势图表
- 技术指标实时计算和显示

### 策略管理
- 创建、编辑和删除交易策略
- 支持多种策略类型：移动平均线交叉、RSI、MACD、布林带
- 策略参数配置和优化

### 风险管理
- 实时风险监控和警报
- 仓位管理和止损设置
- 组合风险指标分析

### 回测分析
- 历史数据回测
- 策略性能评估
- 收益曲线和统计指标

### 系统设置
- 数据源配置
- 交易参数设置
- 系统状态监控

## API接口

系统提供完整的REST API和WebSocket接口：

### 主要API端点
- `GET /api/stock/search` - 搜索股票
- `GET /api/stock/historical` - 获取历史数据
- `GET /api/indicators/{type}` - 获取技术指标
- `POST /api/trading/decision` - 获取交易决策
- `GET /api/risk/summary` - 获取风险摘要
- `POST /api/backtest/run` - 运行回测

### WebSocket消息类型
- `subscribe` - 订阅股票数据
- `unsubscribe` - 取消订阅
- `stock_data` - 实时股票数据
- `trading_signal` - 交易信号
- `risk_alert` - 风险警报

## 配置说明

### 数据源配置
```yaml
data_source:
  primary_source: tushare  # 主数据源
  tushare_token: your_token  # Tushare API令牌
  baostock_enabled: true  # 启用BaoStock
  yfinance_enabled: true  # 启用Yahoo Finance
```

### 交易配置
```yaml
trading:
  enabled: false  # 是否启用实际交易
  commission_rate: 0.001  # 佣金率
  default_stop_loss: 0.05  # 默认止损比例
  max_position_ratio: 0.3  # 最大仓位比例
  paper_trading: true  # 模拟交易模式
```

### 风险配置
```yaml
risk:
  max_portfolio_risk: 0.02  # 最大组合风险
  max_position_risk: 0.01  # 最大单仓位风险
  max_drawdown_threshold: 0.15  # 最大回撤阈值
```

## 注意事项

1. **数据获取**: 需要配置相应的数据源API令牌
2. **交易模式**: 默认为模拟交易，实际交易需要谨慎配置
3. **风险控制**: 建议在模拟环境中充分测试后再使用实盘
4. **系统监控**: 定期检查系统状态和日志

## 故障排除

### 常见问题

1. **WebSocket连接失败**
   - 检查防火墙设置
   - 确认端口8000未被占用

2. **数据获取失败**
   - 验证API令牌配置
   - 检查网络连接

3. **数据库连接错误**
   - 确认数据库服务运行状态
   - 检查连接参数配置

### 日志查看

系统日志位于 `logs/trading.log`，包含详细的运行信息和错误记录。

## 开发扩展

### 添加新的数据源
1. 在 `data/` 目录下创建新的数据提供者
2. 继承 `BaseProvider` 类
3. 实现必要的方法
4. 在 `data_manager.py` 中注册

### 添加新的技术指标
1. 在 `indicators/` 目录下创建指标文件
2. 继承 `BaseIndicator` 类
3. 实现 `calculate` 和 `generate_signals` 方法
4. 在 `manager.py` 中注册

### 添加新的交易策略
1. 在 `strategies/` 目录下创建策略文件
2. 继承 `BaseStrategy` 类
3. 实现策略逻辑
4. 在 `manager.py` 中注册

## 许可证

本项目仅供学习和研究使用，实际交易风险自负。