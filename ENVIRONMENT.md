# 虚拟环境设置说明

## 已完成的环境配置

✅ **Python虚拟环境已创建**
- 路径: `D:\Code\quantAnalyze\venv`
- Python版本: 3.13.0

✅ **依赖包已安装**
- 核心框架: FastAPI, Uvicorn
- 数据处理: Pandas, NumPy, Scikit-learn
- 股票数据源: Tushare, BaoStock, Yahoo Finance, AkShare
- 数据库: SQLAlchemy, PostgreSQL驱动, Redis
- 技术指标: 自定义技术指标库
- 工具库: Requests, Loguru, Pydantic等

## 如何使用

### 方法1: 使用批处理脚本（推荐）
```bash
# 双击运行或在命令行执行
activate_env.bat
```

### 方法2: 手动激活
```bash
# 激活虚拟环境
.\venv\Scripts\activate

# 运行程序
python main.py

# 退出虚拟环境
deactivate
```

## 已安装的主要包

| 包名 | 版本 | 用途 |
|------|------|------|
| fastapi | 0.124.2 | Web框架 |
| pandas | 2.3.3 | 数据处理 |
| numpy | 2.3.5 | 数值计算 |
| yfinance | 0.2.66 | Yahoo Finance数据 |
| akshare | 1.17.93 | 国内金融数据 |
| tushare | 1.4.24 | Tushare数据源 |
| baostock | 0.8.9 | BaoStock数据源 |
| sqlalchemy | 2.0.45 | 数据库ORM |
| redis | 7.1.0 | 缓存数据库 |
| scikit-learn | 1.8.0 | 机器学习 |
| loguru | 0.7.3 | 日志系统 |

## 测试运行

虽然由于网络限制和数据源问题，完整测试受到一些限制，但核心功能模块已经可以正常加载：

- ✅ 数据源管理器初始化成功
- ✅ BaoStock连接成功
- ✅ Yahoo Finance连接成功
- ✅ 技术指标模块注册成功
- ✅ 所有依赖包导入正常

## 注意事项

1. **Tushare**: 需要配置API token才能使用
2. **PostgreSQL**: 需要安装并启动数据库服务
3. **Redis**: 需要安装并启动Redis服务（可选，用于缓存）
4. **网络限制**: 部分数据源可能有访问频率限制

## 下一步

1. 配置 `.env` 文件添加API密钥
2. 安装并配置PostgreSQL数据库
3. 启动Redis服务（可选）
4. 运行完整的程序测试

虚拟环境已经准备就绪，可以开始开发和使用股票自动交易系统！