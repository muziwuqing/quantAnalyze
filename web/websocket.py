import asyncio
import json
from typing import Dict, List, Set, Any, Optional
from datetime import datetime
from fastapi import WebSocket, WebSocketDisconnect
from loguru import logger
from data.data_manager import data_manager
from strategies.manager import strategy_manager
from risk.manager import risk_manager
from indicators.manager import technical_indicators


class ConnectionManager:
    """WebSocket连接管理器"""
    
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}
        self.subscriptions: Dict[str, Set[str]] = {}  # connection_id -> set of symbols
        self.connection_subscribers: Dict[str, Set[str]] = {}  # symbol -> set of connection_ids
    
    async def connect(self, websocket: WebSocket, connection_id: str):
        """接受WebSocket连接"""
        await websocket.accept()
        self.active_connections[connection_id] = websocket
        self.subscriptions[connection_id] = set()
        logger.info(f"WebSocket连接建立: {connection_id}")
    
    def disconnect(self, connection_id: str):
        """断开WebSocket连接"""
        if connection_id in self.active_connections:
            # 清理订阅
            for symbol in self.subscriptions.get(connection_id, set()):
                if symbol in self.connection_subscribers:
                    self.connection_subscribers[symbol].discard(connection_id)
                    if not self.connection_subscribers[symbol]:
                        del self.connection_subscribers[symbol]
            
            # 清理连接
            del self.active_connections[connection_id]
            del self.subscriptions[connection_id]
            logger.info(f"WebSocket连接断开: {connection_id}")
    
    async def send_personal_message(self, message: str, connection_id: str):
        """发送个人消息"""
        if connection_id in self.active_connections:
            websocket = self.active_connections[connection_id]
            try:
                await websocket.send_text(message)
            except Exception as e:
                logger.error(f"发送消息失败 {connection_id}: {e}")
                self.disconnect(connection_id)
    
    async def broadcast(self, message: str):
        """广播消息给所有连接"""
        disconnected = []
        for connection_id, websocket in self.active_connections.items():
            try:
                await websocket.send_text(message)
            except Exception as e:
                logger.error(f"广播消息失败 {connection_id}: {e}")
                disconnected.append(connection_id)
        
        # 清理断开的连接
        for connection_id in disconnected:
            self.disconnect(connection_id)
    
    async def broadcast_to_subscribers(self, symbol: str, message: str):
        """广播消息给特定股票的订阅者"""
        if symbol not in self.connection_subscribers:
            return
        
        disconnected = []
        for connection_id in self.connection_subscribers[symbol]:
            if connection_id in self.active_connections:
                try:
                    await self.active_connections[connection_id].send_text(message)
                except Exception as e:
                    logger.error(f"发送订阅消息失败 {connection_id}: {e}")
                    disconnected.append(connection_id)
        
        # 清理断开的连接
        for connection_id in disconnected:
            self.disconnect(connection_id)
    
    def subscribe(self, connection_id: str, symbol: str):
        """订阅股票数据"""
        if connection_id not in self.subscriptions:
            return
        
        self.subscriptions[connection_id].add(symbol)
        
        if symbol not in self.connection_subscribers:
            self.connection_subscribers[symbol] = set()
        self.connection_subscribers[symbol].add(connection_id)
        
        logger.info(f"连接 {connection_id} 订阅股票 {symbol}")
    
    def unsubscribe(self, connection_id: str, symbol: str):
        """取消订阅股票数据"""
        if connection_id not in self.subscriptions:
            return
        
        self.subscriptions[connection_id].discard(symbol)
        
        if symbol in self.connection_subscribers:
            self.connection_subscribers[symbol].discard(connection_id)
            if not self.connection_subscribers[symbol]:
                del self.connection_subscribers[symbol]
        
        logger.info(f"连接 {connection_id} 取消订阅股票 {symbol}")
    
    def get_subscriptions(self, connection_id: str) -> List[str]:
        """获取连接的订阅列表"""
        return list(self.subscriptions.get(connection_id, []))


# 全局连接管理器
manager = ConnectionManager()


class RealTimeDataStreamer:
    """实时数据流处理器"""
    
    def __init__(self):
        self.is_running = False
        self.update_interval = 5  # 更新间隔（秒）
        self.subscribed_symbols: Set[str] = set()
        self.task: Optional[asyncio.Task] = None
    
    async def start(self):
        """启动实时数据流"""
        if self.is_running:
            return
        
        self.is_running = True
        self.task = asyncio.create_task(self._stream_data())
        logger.info("实时数据流已启动")
    
    async def stop(self):
        """停止实时数据流"""
        self.is_running = False
        if self.task:
            self.task.cancel()
            try:
                await self.task
            except asyncio.CancelledError:
                pass
        logger.info("实时数据流已停止")
    
    async def _stream_data(self):
        """数据流处理循环"""
        while self.is_running:
            try:
                # 获取所有被订阅的股票
                self.subscribed_symbols = set()
                for symbol_subscribers in manager.connection_subscribers.values():
                    self.subscribed_symbols.update(symbol_subscribers)
                
                if self.subscribed_symbols:
                    # 并行获取所有订阅股票的数据
                    await self._update_symbols_data()
                
                await asyncio.sleep(self.update_interval)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"实时数据流错误: {e}")
                await asyncio.sleep(self.update_interval)
    
    async def _update_symbols_data(self):
        """更新股票数据"""
        tasks = []
        for symbol in self.subscribed_symbols:
            task = asyncio.create_task(self._get_symbol_data(symbol))
            tasks.append(task)
        
        if tasks:
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            for i, result in enumerate(results):
                symbol = list(self.subscribed_symbols)[i]
                if isinstance(result, Exception):
                    logger.error(f"获取股票数据失败 {symbol}: {result}")
                else:
                    await manager.broadcast_to_subscribers(symbol, json.dumps(result))
    
    async def _get_symbol_data(self, symbol: str) -> Dict[str, Any]:
        """获取单个股票的实时数据"""
        try:
            # 获取最新价格数据
            end_date = datetime.now()
            start_date = end_date.replace(hour=0, minute=0, second=0, microsecond=0)
            
            prices = await data_manager.get_historical_prices(symbol, start_date, end_date)
            
            if not prices:
                return {"error": f"未找到股票数据: {symbol}"}
            
            latest_price = prices[-1]
            
            # 获取技术指标
            indicators_data = {}
            try:
                # 计算基本指标
                if len(prices) >= 20:
                    sma_result = technical_indicators.calculate_sma(prices, 20)
                    if sma_result and sma_result.values:
                        indicators_data["sma_20"] = sma_result.values[-1]
                
                if len(prices) >= 14:
                    rsi_result = technical_indicators.calculate_rsi(prices, 14)
                    if rsi_result and rsi_result.values:
                        indicators_data["rsi_14"] = rsi_result.values[-1]
                
                if len(prices) >= 26:
                    macd_result = technical_indicators.calculate_macd(prices)
                    if macd_result and macd_result.values:
                        indicators_data["macd"] = macd_result.values[-1]
                
            except Exception as e:
                logger.error(f"计算技术指标失败 {symbol}: {e}")
            
            # 获取交易信号
            signals = []
            try:
                if len(prices) >= 30:
                    decision = strategy_manager.decision_engine.make_decision(symbol, prices)
                    if decision:
                        signals.append({
                            "action": decision.action.value,
                            "strength": decision.strength,
                            "price": decision.price,
                            "reason": decision.reason,
                            "strategy": decision.strategy_name,
                            "timestamp": decision.timestamp.isoformat()
                        })
            except Exception as e:
                logger.error(f"生成交易信号失败 {symbol}: {e}")
            
            # 计算价格变化
            price_change = 0
            price_change_percent = 0
            if len(prices) >= 2:
                prev_price = prices[-2].close
                price_change = latest_price.close - prev_price
                price_change_percent = (price_change / prev_price) * 100 if prev_price > 0 else 0
            
            return {
                "symbol": symbol,
                "timestamp": latest_price.datetime.isoformat(),
                "price": latest_price.close,
                "high": latest_price.high,
                "low": latest_price.low,
                "open": latest_price.open,
                "volume": latest_price.volume,
                "price_change": price_change,
                "price_change_percent": price_change_percent,
                "indicators": indicators_data,
                "signals": signals
            }
            
        except Exception as e:
            logger.error(f"获取股票数据失败 {symbol}: {e}")
            return {"error": f"获取股票数据失败: {symbol}"}


# 全局实时数据流处理器
data_streamer = RealTimeDataStreamer()


async def handle_websocket_connection(websocket: WebSocket, connection_id: str):
    """处理WebSocket连接"""
    await manager.connect(websocket, connection_id)
    
    try:
        while True:
            # 接收客户端消息
            data = await websocket.receive_text()
            message = json.loads(data)
            
            message_type = message.get("type")
            
            if message_type == "subscribe":
                symbol = message.get("symbol")
                if symbol:
                    manager.subscribe(connection_id, symbol)
                    # 立即发送一次数据
                    symbol_data = await data_streamer._get_symbol_data(symbol)
                    await manager.send_personal_message(json.dumps(symbol_data), connection_id)
            
            elif message_type == "unsubscribe":
                symbol = message.get("symbol")
                if symbol:
                    manager.unsubscribe(connection_id, symbol)
            
            elif message_type == "get_subscriptions":
                subscriptions = manager.get_subscriptions(connection_id)
                response = {
                    "type": "subscriptions",
                    "symbols": subscriptions
                }
                await manager.send_personal_message(json.dumps(response), connection_id)
            
            elif message_type == "ping":
                response = {"type": "pong", "timestamp": datetime.now().isoformat()}
                await manager.send_personal_message(json.dumps(response), connection_id)
            
    except WebSocketDisconnect:
        manager.disconnect(connection_id)
    except Exception as e:
        logger.error(f"WebSocket连接错误 {connection_id}: {e}")
        manager.disconnect(connection_id)


async def broadcast_system_status():
    """广播系统状态"""
    try:
        status = {
            "type": "system_status",
            "timestamp": datetime.now().isoformat(),
            "data": {
                "active_connections": len(manager.active_connections),
                "subscribed_symbols": len(data_streamer.subscribed_symbols),
                "data_streamer_running": data_streamer.is_running
            }
        }
        await manager.broadcast(json.dumps(status))
    except Exception as e:
        logger.error(f"广播系统状态失败: {e}")


async def broadcast_trading_signal(signal: Dict[str, Any]):
    """广播交易信号"""
    try:
        message = {
            "type": "trading_signal",
            "timestamp": datetime.now().isoformat(),
            "data": signal
        }
        await manager.broadcast(json.dumps(message))
    except Exception as e:
        logger.error(f"广播交易信号失败: {e}")


async def broadcast_risk_alert(alert: Dict[str, Any]):
    """广播风险警报"""
    try:
        message = {
            "type": "risk_alert",
            "timestamp": datetime.now().isoformat(),
            "data": alert
        }
        await manager.broadcast(json.dumps(message))
    except Exception as e:
        logger.error(f"广播风险警报失败: {e}")