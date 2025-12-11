# 股票自动交易系统

一个基于Python的智能股票自动交易系统，通过技术分析预测股票走势并自动执行买卖操作。

## 功能特性

- 🔍 **多数据源支持**: 集成Tushare、BaoStock、Yahoo Finance等多个数据源
- 📊 **技术指标计算**: 支持MA、MACD、RSI、KDJ等多种技术指标
- 🤖 **智能交易决策**: 基于多种策略的交易信号生成
- 🛡️ **风险管理**: 内置止损、仓位控制等风险控制机制
- 💾 **数据存储**: PostgreSQL数据库存储，Redis缓存加速
- 📈 **实时监控**: 实时行情监控和交易信号推送

## 系统架构

```
quantAnalyze/
├── config/              # 配置文件
│   ├── __init__.py
│   └── settings.py      # 应用配置
├── data/                # 数据获取模块
│   ├── __init__.py
│   ├── models.py        # 数据模型
│   ├── base_provider.py # 数据提供者基类
│   ├── tushare_provider.py
│   ├── baostock_provider.py
│   ├── yfinance_provider.py
│   └── data_manager.py  # 数据管理器
├── database/            # 数据库模块
│   ├── __init__.py
│   ├── models.py        # 数据库模型
│   ├── connection.py    # 数据库连接
│   ├── cache.py         # 缓存管理
│   └── repository.py    # 数据仓储
├── indicators/          # 技术指标模块 (待实现)
├── strategies/          # 交易策略模块 (待实现)
├── trading/             # 交易执行模块 (待实现)
├── risk/                # 风险管理模块 (待实现)
├── main.py              # 主程序入口
├── requirements.txt     # 依赖包
├── .env.example         # 环境变量示例
└── README.md            # 项目说明
```

## 快速开始

### 1. 环境准备

```bash
# 克隆项目
git clone <repository-url>
cd quantAnalyze

# 安装依赖
pip install -r requirements.txt
```

### 2. 配置环境变量

```bash
# 复制环境变量模板
cp .env.example .env

# 编辑配置文件，填入你的API密钥
# TUSHARE_TOKEN=your_tushare_token_here
# DATABASE_URL=postgresql://username:password@localhost:5432/quantanalyze
# REDIS_URL=redis://localhost:6379/0
```

### 3. 数据库准备

```bash
# 安装PostgreSQL和Redis
# 创建数据库
createdb quantanalyze

# 启动Redis服务
redis-server
```

### 4. 运行程序

```bash
# 运行主程序
python main.py
```

## 数据源配置

### Tushare
- 需要注册Tushare账号并获取token
- 免费账号有限制，建议升级获取更多权限
- 支持：股票基本信息、历史行情、财务数据

### BaoStock
- 免费使用，无需注册
- 数据质量较好，更新及时
- 支持：A股历史行情、基本信息

### Yahoo Finance
- 国际化数据源，支持全球市场
- 无需注册，免费使用
- 支持：实时行情、历史数据、财务指标

## 使用示例

### 获取股票信息

```python
from data.data_manager import data_manager

# 获取股票基本信息
stock_info = await data_manager.get_stock_info("000001")
print(f"股票名称: {stock_info.name}")

# 获取历史价格
from datetime import date, timedelta
end_date = date.today()
start_date = end_date - timedelta(days=30)

prices = await data_manager.get_historical_prices(
    "000001", start_date, end_date
)
for price in prices[-5:]:  # 显示最近5天
    print(f"{price.datetime}: {price.close}")
```

### 数据存储

```python
from database.repository import StockRepository
from database import get_db

# 获取数据库会话
db = next(get_db())
repo = StockRepository(db)

# 保存股票信息
repo.save_stock_info(stock_info)

# 保存价格数据
repo.save_stock_prices(prices)

# 查询数据
prices = repo.get_stock_prices("000001", limit=10)
```

## 开发计划

- [x] 数据获取模块
- [x] 数据存储和缓存
- [ ] 技术指标计算模块
- [ ] 交易策略引擎
- [ ] 风险管理系统
- [ ] 交易执行模块
- [ ] 用户界面
- [ ] 监控告警系统

## 风险提示

⚠️ **重要提示**：
1. 本系统仅供学习和研究使用
2. 实盘交易存在风险，请谨慎使用
3. 建议先在模拟环境中充分测试
4. 任何投资决策都应基于自己的判断
5. 作者不对使用本系统造成的任何损失负责

## 贡献指南

欢迎提交Issue和Pull Request来改进项目！

## 许可证

MIT License

## 联系方式

如有问题或建议，请通过以下方式联系：
- 提交Issue
- 发送邮件

---

**免责声明**: 本软件仅用于教育和研究目的。使用本软件进行实际交易的任何损失由用户自行承担。