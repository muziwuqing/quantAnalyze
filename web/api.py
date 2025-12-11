import os
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from fastapi import FastAPI, HTTPException, Depends, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from loguru import logger
import uuid

from data.data_manager import data_manager
from strategies.manager import strategy_manager
from risk.manager import risk_manager
from indicators.manager import technical_indicators
from config.manager import config_manager
from web.websocket import handle_websocket_connection, data_streamer, broadcast_system_status


# FastAPI应用实例
app = FastAPI(
    title="股票自动交易系统API",
    description="提供股票数据获取、技术指标计算、交易决策和风险管理等功能的API接口",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)


class StockInfoRequest(BaseModel):
    symbol: str = Field(..., description="股票代码，如：000001或sz.000001")


class HistoricalDataRequest(BaseModel):
    symbol: str = Field(..., description="股票代码")
    start_date: str = Field(..., description="开始日期，格式：YYYY-MM-DD")
    end_date: str = Field(..., description="结束日期，格式：YYYY-MM-DD")
    frequency: str = Field("daily", description="数据频率：daily, weekly, monthly")


class IndicatorRequest(BaseModel):
    symbol: str = Field(..., description="股票代码")
    indicator_type: str = Field(..., description="指标类型：sma, ema, rsi, macd, bollinger")
    period: Optional[int] = Field(None, description="指标周期")


class TradingSignalRequest(BaseModel):
    symbol: str = Field(..., description="股票代码")
    decision_mode: str = Field("balanced", description="决策模式：conservative, balanced, aggressive")


class PositionSizeRequest(BaseModel):
    symbol: str = Field(..., description="股票代码")
    signal_strength: float = Field(..., description="信号强度 0-1")
    current_price: float = Field(..., description="当前价格")
    stop_loss_price: Optional[float] = Field(None, description="止损价格")


# 全局异常处理器
@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.detail, "timestamp": datetime.now().isoformat()}
    )


@app.get("/")
async def root():
    """根路径"""
    return {
        "message": "股票自动交易系统API",
        "version": "1.0.0",
        "status": "running",
        "timestamp": datetime.now().isoformat()
    }


@app.get("/health")
async def health_check():
    """健康检查"""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "services": {
            "data_manager": len(data_manager.get_available_providers()) > 0,
            "strategies": len(strategy_manager.strategies) > 0,
            "risk_manager": True
        }
    }


# 数据获取相关接口
@app.get("/api/stock/info")
async def get_stock_info(request: StockInfoRequest):
    """获取股票基本信息"""
    try:
        stock_info = await data_manager.get_stock_info(request.symbol)
        
        if not stock_info:
            raise HTTPException(status_code=404, detail=f"未找到股票信息: {request.symbol}")
        
        return {
            "symbol": stock_info.symbol,
            "name": stock_info.name,
            "market": stock_info.market,
            "industry": stock_info.industry,
            "sector": stock_info.sector,
            "list_date": stock_info.list_date.isoformat() if stock_info.list_date else None,
            "is_st": stock_info.is_st,
            "market_cap": stock_info.market_cap
        }
    except Exception as e:
        logger.error(f"获取股票信息失败 {request.symbol}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/stock/historical")
async def get_historical_data(request: HistoricalDataRequest):
    """获取历史价格数据"""
    try:
        start_date = datetime.strptime(request.start_date, "%Y-%m-%d")
        end_date = datetime.strptime(request.end_date, "%Y-%m-%d")
        
        prices = await data_manager.get_historical_prices(
            request.symbol, start_date, end_date, request.frequency
        )
        
        if not prices:
            raise HTTPException(status_code=404, detail=f"未找到历史数据: {request.symbol}")
        
        return {
            "symbol": request.symbol,
            "frequency": request.frequency,
            "data": [
                {
                    "datetime": price.datetime.isoformat(),
                    "open": price.open,
                    "high": price.high,
                    "low": price.low,
                    "close": price.close,
                    "volume": price.volume,
                    "amount": price.amount
                }
                for price in prices
            ]
        }
    except Exception as e:
        logger.error(f"获取历史数据失败 {request.symbol}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/stock/search")
async def search_stocks(keyword: str = ""):
    """搜索股票"""
    try:
        if not keyword:
            raise HTTPException(status_code=400, detail="搜索关键词不能为空")
        
        stocks = await data_manager.search_stocks(keyword)
        
        return {
            "keyword": keyword,
            "count": len(stocks),
            "results": [
                {
                    "symbol": stock.symbol,
                    "name": stock.name,
                    "market": stock.market,
                    "industry": stock.industry
                }
                for stock in stocks[:20]  # 限制返回数量
            ]
        }
    except Exception as e:
        logger.error(f"搜索股票失败 {keyword}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# 技术指标相关接口
@app.get("/api/indicators/{indicator_type}")
async def get_indicator(
    indicator_type: str,
    symbol: str,
    period: Optional[int] = None
):
    """获取技术指标"""
    try:
        # 模拟获取价格数据
        end_date = datetime.now()
        start_date = end_date - timedelta(days=100)
        
        prices = await data_manager.get_historical_prices(symbol, start_date, end_date)
        
        if not prices:
            raise HTTPException(status_code=404, detail=f"未找到价格数据: {symbol}")
        
        # 计算指标
        if indicator_type == "sma":
            if period is None:
                period = 20
            result = technical_indicators.calculate_sma(prices, period)
        elif indicator_type == "ema":
            if period is None:
                period = 20
            result = technical_indicators.calculate_ema(prices, period)
        elif indicator_type == "rsi":
            if period is None:
                period = 14
            result = technical_indicators.calculate_rsi(prices, period)
        elif indicator_type == "macd":
            result = technical_indicators.calculate_macd(prices)
        elif indicator_type == "bollinger":
            result = technical_indicators.calculate_bollinger_bands(prices)
        else:
            raise HTTPException(status_code=400, detail=f"不支持的指标类型: {indicator_type}")
        
        if not result or not result.values:
            raise HTTPException(status_code=404, detail=f"无法计算指标: {indicator_type}")
        
        return {
            "symbol": symbol,
            "indicator_type": indicator_type,
            "period": period or "default",
            "values": result.values,
            "timestamps": [t.isoformat() for t in result.timestamps],
            "parameters": result.parameters
        }
    except Exception as e:
        logger.error(f"获取技术指标失败 {indicator_type} {symbol}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/indicators/trend-analysis/{symbol}")
async def get_trend_analysis(symbol: str):
    """获取趋势分析"""
    try:
        # 模拟获取价格数据
        end_date = datetime.now()
        start_date = end_date - timedelta(days=60)
        
        prices = await data_manager.get_historical_prices(symbol, start_date, end_date)
        
        if not prices:
            raise HTTPException(status_code=404, detail=f"未找到价格数据: {symbol}")
        
        analysis = technical_indicators.get_trend_analysis(prices)
        
        return {
            "symbol": symbol,
            "trend_direction": analysis["trend_direction"],
            "trend_strength": analysis["trend_strength"],
            "support_level": analysis.get("support_level"),
            "resistance_level": analysis.get("resistance_level"),
            "signals": analysis["signals"]
        }
    except Exception as e:
        logger.error(f"获取趋势分析失败 {symbol}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/indicators/risk-metrics/{symbol}")
async def get_risk_metrics(symbol: str):
    """获取风险指标"""
    try:
        # 模拟获取价格数据
        end_date = datetime.now()
        start_date = end_date - timedelta(days=60)
        
        prices = await data_manager.get_historical_prices(symbol, start_date, end_date)
        
        if not prices:
            raise HTTPException(status_code=404, detail=f"未找到价格数据: {symbol}")
        
        metrics = technical_indicators.get_risk_metrics(prices)
        
        return {
            "symbol": symbol,
            "volatility": metrics["volatility"],
            "max_drawdown": metrics["max_drawdown"],
            "current_drawdown": metrics["current_drawdown"],
            "var_95": metrics["var_95"],
            "var_99": metrics["var_99"],
            "beta": metrics["beta"],
            "position_risk": metrics["position_risk"],
            "portfolio_risk": metrics["portfolio_risk"]
        }
    except Exception as e:
        logger.error(f"获取风险指标失败 {symbol}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# 交易决策相关接口
@app.post("/api/trading/decision")
async def get_trading_decision(request: TradingSignalRequest):
    """获取交易决策"""
    try:
        # 模拟获取价格数据
        end_date = datetime.now()
        start_date = end_date - timedelta(days=30)
        
        prices = await data_manager.get_historical_prices(request.symbol, start_date, end_date)
        
        if not prices:
            raise HTTPException(status_code=404, detail=f"未找到价格数据: {request.symbol}")
        
        # 更新决策引擎配置
        engine_config = {
            "mode": request.decision_mode,
            "decision_criteria": {
                "min_signal_strength": 0.5,
                "min_confidence": 0.4,
                "max_risk_level": "medium"
            }
        }
        
        strategy_manager.initialize_decision_engine(engine_config)
        
        # 生成决策
        decision = strategy_manager.decision_engine.make_decision(request.symbol, prices)
        
        if not decision:
            return {
                "symbol": request.symbol,
                "action": "HOLD",
                "reason": "未生成交易决策",
                "confidence": 0.0,
                "risk_level": "low"
            }
        
        return {
            "symbol": decision.symbol,
            "action": decision.action.value,
            "strength": decision.strength,
            "price": decision.price,
            "timestamp": decision.timestamp.isoformat(),
            "strategy_name": decision.strategy_name,
            "reason": decision.reason,
            "confidence": decision.confidence,
            "risk_level": decision.risk_level,
            "indicators": decision.indicators
        }
    except Exception as e:
        logger.error(f"获取交易决策失败 {request.symbol}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# 仓位管理相关接口
@app.post("/api/position/calculate-size")
async def calculate_position_size(request: PositionSizeRequest):
    """计算仓位大小"""
    try:
        result = risk_manager.calculate_position_size(
            request.symbol,
            request.signal_strength,
            request.current_price,
            request.stop_loss_price
        )
        
        return {
            "symbol": result.symbol,
            "suggested_size": result.suggested_size,
            "quantity": result.quantity,
            "position_value": result.position_value,
            "risk_amount": result.risk_amount,
            "reason": result.reason,
            "confidence": result.confidence,
            "adjustments": result.adjustments
        }
    except Exception as e:
        logger.error(f"计算仓位大小失败 {request.symbol}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# 风险管理相关接口
@app.get("/api/risk/summary")
async def get_risk_summary():
    """获取风险摘要"""
    try:
        summary = risk_manager.get_risk_summary()
        return summary
    except Exception as e:
        logger.error(f"获取风险摘要失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/risk/performance")
async def get_portfolio_performance():
    """获取组合绩效"""
    try:
        performance = risk_manager.get_portfolio_performance()
        return performance
    except Exception as e:
        logger.error(f"获取组合绩效失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/risk/alerts")
async def get_risk_alerts():
    """获取风险警报"""
    try:
        active_alerts = risk_manager.get_active_alerts()
        
        return {
            "total_alerts": len(active_alerts),
            "alerts": [
                {
                    "alert_type": alert.alert_type.value,
                    "symbol": alert.symbol,
                    "level": alert.level.value,
                    "message": alert.message,
                    "current_value": alert.current_value,
                    "threshold": alert.threshold,
                    "timestamp": alert.timestamp.isoformat(),
                    "action_required": alert.action_required,
                    "suggested_action": alert.suggested_action
                }
                for alert in active_alerts
            ]
        }
    except Exception as e:
        logger.error(f"获取风险警报失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# 策略管理相关接口
@app.get("/api/strategies")
async def list_strategies():
    """获取策略列表"""
    try:
        strategies = strategy_manager.list_strategies()
        
        return {
            "strategies": strategies,
            "total_count": len(strategies)
        }
    except Exception as e:
        logger.error(f"获取策略列表失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/strategies/{strategy_name}")
async def get_strategy_details(strategy_name: str):
    """获取策略详情"""
    try:
        strategy = strategy_manager.get_strategy(strategy_name)
        
        if not strategy:
            raise HTTPException(status_code=404, detail=f"策略不存在: {strategy_name}")
        
        config = strategy_manager.export_strategy_config(strategy_name)
        
        return config
    except Exception as e:
        logger.error(f"获取策略详情失败 {strategy_name}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/strategies/{strategy_name}/optimize")
async def optimize_strategy_parameters(
    strategy_name: str,
    parameter_ranges: Dict[str, List[Any]]
):
    """优化策略参数"""
    try:
        # 模拟优化数据
        optimization_data = {
            "symbols": ["test_symbol"],
            "price_data": {},  # 应该包含实际价格数据
            "start_date": datetime.now() - timedelta(days=100),
            "end_date": datetime.now()
        }
        
        results = strategy_manager.optimize_strategy_parameters(
            strategy_name,
            parameter_ranges,
            optimization_data,
            "sharpe_ratio"
        )
        
        return results
    except Exception as e:
        logger.error(f"策略参数优化失败 {strategy_name}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# 回测相关接口
@app.post("/api/backtest/run")
async def run_backtest(
    symbols: List[str],
    start_date: str,
    end_date: str,
    initial_capital: float = 100000.0,
    commission_rate: float = 0.001,
    position_size: float = 0.3
):
    """运行回测"""
    try:
        start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        end_dt = datetime.strptime(end_date, "%Y-%m-%d")
        
        # 模拟价格数据
        price_data = {}
        for symbol in symbols:
            prices = await data_manager.get_historical_prices(symbol, start_dt, end_dt)
            price_data[symbol] = prices
        
        if not price_data:
            raise HTTPException(status_code=400, detail="无法获取价格数据")
        
        # 配置回测
        backtest_config = {
            "start_date": start_dt,
            "end_date": end_dt,
            "initial_capital": initial_capital,
            "commission_rate": commission_rate,
            "position_size": position_size
        }
        
        results = strategy_manager.run_backtest(symbols, price_data, backtest_config)
        
        return results
    except Exception as e:
        logger.error(f"运行回测失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# 配置管理相关接口
@app.get("/api/config")
async def get_config():
    """获取系统配置"""
    try:
        return config_manager.get_config_summary()
    except Exception as e:
        logger.error(f"获取配置失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/config/full")
async def get_full_config():
    """获取完整系统配置"""
    try:
        from config.manager import asdict
        return asdict(config_manager.config)
    except Exception as e:
        logger.error(f"获取完整配置失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.put("/api/config/{section}")
async def update_config_section(section: str, config_data: Dict[str, Any]):
    """更新配置节"""
    try:
        success_count = 0
        
        for key, value in config_data.items():
            if config_manager.update_config(section, key, value):
                success_count += 1
        
        return {
            "section": section,
            "updated_items": success_count,
            "total_items": len(config_data)
        }
    except Exception as e:
        logger.error(f"更新配置失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.put("/api/config/{section}/{key}")
async def update_config_item(section: str, key: str, value: Any):
    """更新配置项"""
    try:
        success = config_manager.update_config(section, key, value)
        
        if success:
            return {
                "section": section,
                "key": key,
                "value": value,
                "status": "updated"
            }
        else:
            raise HTTPException(status_code=400, detail=f"更新配置失败: {section}.{key}")
    except Exception as e:
        logger.error(f"更新配置项失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/config/export")
async def export_config(format: str = "yaml"):
    """导出配置"""
    try:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"config_export_{timestamp}.{format}"
        filepath = f"exports/{filename}"
        
        # 确保导出目录存在
        os.makedirs("exports", exist_ok=True)
        
        success = config_manager.export_config(filepath, format)
        
        if success:
            return {
                "filename": filename,
                "filepath": filepath,
                "format": format,
                "status": "exported"
            }
        else:
            raise HTTPException(status_code=500, detail="导出配置失败")
    except Exception as e:
        logger.error(f"导出配置失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/config/import")
async def import_config(file_path: str):
    """导入配置"""
    try:
        success = config_manager.import_config(file_path)
        
        if success:
            return {
                "filepath": file_path,
                "status": "imported"
            }
        else:
            raise HTTPException(status_code=400, detail="导入配置失败")
    except Exception as e:
        logger.error(f"导入配置失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/config/validate")
async def validate_config():
    """验证配置"""
    try:
        validation_result = config_manager.validate_config()
        return validation_result
    except Exception as e:
        logger.error(f"验证配置失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/config/reload")
async def reload_config():
    """重新加载配置"""
    try:
        config_manager.load_config()
        return {
            "status": "reloaded",
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        logger.error(f"重新加载配置失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# 系统状态相关接口
@app.get("/api/system/status")
async def get_system_status():
    """获取系统状态"""
    try:
        return {
            "timestamp": datetime.now().isoformat(),
            "services": {
                "data_manager": {
                    "status": "running",
                    "available_providers": len(data_manager.get_available_providers()),
                    "providers": data_manager.get_provider_status()
                },
                "strategies": {
                    "status": "running",
                    "active_strategies": len([s for s in strategy_manager.strategies.values() if s.enabled]),
                    "total_strategies": len(strategy_manager.strategies)
                },
                "risk_manager": {
                    "status": "running",
                    "monitoring_active": risk_manager.risk_monitor.is_running
                }
            }
        }
    except Exception as e:
        logger.error(f"获取系统状态失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# WebSocket端点
@app.websocket("/ws/{connection_id}")
async def websocket_endpoint(websocket: WebSocket, connection_id: str):
    """WebSocket连接端点"""
    await handle_websocket_connection(websocket, connection_id)


@app.websocket("/ws")
async def websocket_endpoint_auto():
    """自动生成连接ID的WebSocket端点"""
    connection_id = str(uuid.uuid4())
    await handle_websocket_connection(websocket, connection_id)


@app.on_event("startup")
async def startup_event():
    """应用启动事件"""
    # 启动实时数据流
    await data_streamer.start()
    logger.info("股票自动交易系统API已启动")


@app.on_event("shutdown")
async def shutdown_event():
    """应用关闭事件"""
    # 停止实时数据流
    await data_streamer.stop()
    logger.info("股票自动交易系统API已关闭")


if __name__ == "__main__":
    import uvicorn
    
    # 启动API服务
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")