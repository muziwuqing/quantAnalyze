from typing import List, Dict, Any, Optional, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass
import asyncio
from loguru import logger

from .base import BaseRiskManager, RiskAlert, AlertType, RiskLevel, RiskMetrics
from .stop_loss import StopLossManager
from .position_sizer import PositionSizingManager
from data.models import StockPrice


@dataclass
class MonitoringConfig:
    """监控配置"""
    check_interval: int = 60  # 检查间隔(秒)
    alert_thresholds: Dict[str, float] = None
    notification_methods: List[str] = None
    auto_actions: Dict[str, bool] = None
    
    def __post_init__(self):
        if self.alert_thresholds is None:
            self.alert_thresholds = {
                "max_drawdown": 0.15,
                "daily_loss": 0.05,
                "volatility_spike": 0.08,
                "correlation_high": 0.8
            }
        
        if self.notification_methods is None:
            self.notification_methods = ["log", "email"]
        
        if self.auto_actions is None:
            self.auto_actions = {
                "auto_stop_loss": True,
                "auto_position_reduce": False,
                "auto_emergency_close": False
            }


@dataclass
class MonitoringResult:
    """监控结果"""
    timestamp: datetime
    total_alerts: int
    alerts_by_level: Dict[str, int]
    alerts_by_type: Dict[str, int]
    critical_alerts: List[RiskAlert]
    actions_taken: List[str]
    system_health: str


class RiskMonitor:
    """风险监控器"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = MonitoringConfig(**config.get("monitoring", {}))
        self.stop_loss_manager = StopLossManager(config)
        self.position_sizer = PositionSizingManager(config)
        
        self.alert_handlers: Dict[AlertType, List[Callable]] = {}
        self.notification_handlers: Dict[str, Callable] = {}
        
        self.is_running = False
        self.monitoring_task: Optional[asyncio.Task] = None
        
        # 监控统计
        self.monitoring_history: List[MonitoringResult] = []
        self.alert_history: List[RiskAlert] = []
        
        # 注册默认处理器
        self._register_default_handlers()
    
    def _register_default_handlers(self):
        """注册默认处理器"""
        
        # 注册警报处理器
        self.register_alert_handler(AlertType.STOP_LOSS, [
            self._handle_stop_loss_alert,
            self._log_alert
        ])
        
        self.register_alert_handler(AlertType.POSITION_LIMIT, [
            self._handle_position_limit_alert,
            self._log_alert
        ])
        
        self.register_alert_handler(AlertType.DRAWDOWN_LIMIT, [
            self._handle_drawdown_alert,
            self._log_alert
        ])
        
        self.register_alert_handler(AlertType.VOLATILITY_SPIKE, [
            self._handle_volatility_alert,
            self._log_alert
        ])
        
        self.register_alert_handler(AlertType.CORRELATION_RISK, [
            self._handle_correlation_alert,
            self._log_alert
        ])
        
        # 注册通知处理器
        self.register_notification_handler("log", self._log_notification)
        # 可以添加更多通知方式：email, webhook, slack等
    
    def register_alert_handler(self, alert_type: AlertType, handlers: List[Callable]):
        """注册警报处理器"""
        if alert_type not in self.alert_handlers:
            self.alert_handlers[alert_type] = []
        self.alert_handlers[alert_type].extend(handlers)
    
    def register_notification_handler(self, method: str, handler: Callable):
        """注册通知处理器"""
        self.notification_handlers[method] = handler
    
    async def start_monitoring(self):
        """启动监控"""
        
        if self.is_running:
            logger.warning("监控已在运行中")
            return
        
        self.is_running = True
        self.monitoring_task = asyncio.create_task(self._monitoring_loop())
        logger.info("风险监控已启动")
    
    async def stop_monitoring(self):
        """停止监控"""
        
        if not self.is_running:
            return
        
        self.is_running = False
        
        if self.monitoring_task:
            self.monitoring_task.cancel()
            try:
                await self.monitoring_task
            except asyncio.CancelledError:
                pass
        
        logger.info("风险监控已停止")
    
    async def _monitoring_loop(self):
        """监控循环"""
        
        while self.is_running:
            try:
                # 执行监控检查
                result = await self._perform_monitoring_check()
                
                # 记录监控结果
                self.monitoring_history.append(result)
                if len(self.monitoring_history) > 1000:
                    self.monitoring_history = self.monitoring_history[-1000:]
                
                # 等待下次检查
                await asyncio.sleep(self.config.check_interval)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"监控循环错误: {e}")
                await asyncio.sleep(self.config.check_interval)
    
    async def _perform_monitoring_check(self) -> MonitoringResult:
        """执行监控检查"""
        
        timestamp = datetime.now()
        all_alerts = []
        actions_taken = []
        
        # 这里应该从实际系统获取数据
        # 简化实现，使用模拟数据
        positions = {}  # 从实际系统获取
        market_data = {}  # 从实际系统获取
        
        # 执行风险检查
        alerts = await self._check_all_risks(positions, market_data)
        all_alerts.extend(alerts)
        
        # 处理警报
        for alert in alerts:
            await self._process_alert(alert)
        
        # 统计警报
        alerts_by_level = {}
        alerts_by_type = {}
        critical_alerts = []
        
        for alert in all_alerts:
            level = alert.level.value
            alert_type = alert.alert_type.value
            
            alerts_by_level[level] = alerts_by_level.get(level, 0) + 1
            alerts_by_type[alert_type] = alerts_by_type.get(alert_type, 0) + 1
            
            if alert.level == RiskLevel.CRITICAL:
                critical_alerts.append(alert)
        
        # 评估系统健康状态
        system_health = self._assess_system_health(all_alerts)
        
        return MonitoringResult(
            timestamp=timestamp,
            total_alerts=len(all_alerts),
            alerts_by_level=alerts_by_level,
            alerts_by_type=alerts_by_type,
            critical_alerts=critical_alerts,
            actions_taken=actions_taken,
            system_health=system_health
        )
    
    async def _check_all_risks(
        self, 
        positions: Dict[str, Any],
        market_data: Dict[str, Any]
    ) -> List[RiskAlert]:
        """检查所有风险"""
        
        alerts = []
        
        # 检查止损风险
        stop_loss_alerts = self.stop_loss_manager.monitor_risk(positions, market_data)
        alerts.extend(stop_loss_alerts)
        
        # 检查仓位风险
        position_alerts = self.position_sizer.monitor_risk(positions, market_data)
        alerts.extend(position_alerts)
        
        # 检查组合风险
        portfolio_alerts = await self._check_portfolio_risks(positions, market_data)
        alerts.extend(portfolio_alerts)
        
        # 检查市场风险
        market_alerts = await self._check_market_risks(market_data)
        alerts.extend(market_alerts)
        
        return alerts
    
    async def _check_portfolio_risks(
        self, 
        positions: Dict[str, Any],
        market_data: Dict[str, Any]
    ) -> List[RiskAlert]:
        """检查组合风险"""
        
        alerts = []
        
        # 计算组合回撤
        total_value = sum(p.market_value for p in positions.values())
        if total_value > 0:
            current_drawdown = self._calculate_portfolio_drawdown(positions)
            
            if current_drawdown > self.config.alert_thresholds["max_drawdown"]:
                alerts.append(RiskAlert(
                    alert_type=AlertType.DRAWDOWN_LIMIT,
                    symbol="portfolio",
                    level=RiskLevel.HIGH,
                    message=f"组合回撤超限: {current_drawdown:.2%}",
                    current_value=current_drawdown,
                    threshold=self.config.alert_thresholds["max_drawdown"],
                    timestamp=datetime.now(),
                    action_required=True,
                    suggested_action="考虑减仓或止损"
                ))
        
        return alerts
    
    async def _check_market_risks(self, market_data: Dict[str, Any]) -> List[RiskAlert]:
        """检查市场风险"""
        
        alerts = []
        
        # 检查波动率突增
        for symbol, prices in market_data.items():
            if len(prices) >= 20:
                current_vol = self._calculate_volatility(prices[-20:])
                historical_vol = self._calculate_volatility(prices[-60:-20]) if len(prices) >= 60 else current_vol
                
                if historical_vol > 0 and current_vol / historical_vol > 2.0:
                    alerts.append(RiskAlert(
                        alert_type=AlertType.VOLATILITY_SPIKE,
                        symbol=symbol,
                        level=RiskLevel.MEDIUM,
                        message=f"波动率突增: {current_vol:.2%} (历史: {historical_vol:.2%})",
                        current_value=current_vol,
                        threshold=historical_vol * 2,
                        timestamp=datetime.now(),
                        action_required=False,
                        suggested_action="注意市场波动"
                    ))
        
        return alerts
    
    async def _process_alert(self, alert: RiskAlert):
        """处理警报"""
        
        # 记录警报
        self.alert_history.append(alert)
        if len(self.alert_history) > 10000:
            self.alert_history = self.alert_history[-10000:]
        
        # 获取处理器
        handlers = self.alert_handlers.get(alert.alert_type, [])
        
        # 执行处理器
        for handler in handlers:
            try:
                await handler(alert)
            except Exception as e:
                logger.error(f"警报处理器错误: {e}")
    
    async def _handle_stop_loss_alert(self, alert: RiskAlert):
        """处理止损警报"""
        
        if self.config.auto_actions.get("auto_stop_loss", False):
            # 自动执行止损
            logger.info(f"自动执行止损: {alert.symbol}")
            # 这里应该调用交易执行模块
            actions_taken = f"自动止损 {alert.symbol}"
        else:
            actions_taken = f"止损警报: {alert.symbol}"
    
    async def _handle_position_limit_alert(self, alert: RiskAlert):
        """处理仓位限制警报"""
        
        if alert.level == RiskLevel.CRITICAL:
            logger.warning(f"仓位限制严重超限: {alert.symbol}")
        
        # 可以添加自动减仓逻辑
        if self.config.auto_actions.get("auto_position_reduce", False):
            logger.info(f"自动减仓: {alert.symbol}")
    
    async def _handle_drawdown_alert(self, alert: RiskAlert):
        """处理回撤警报"""
        
        if alert.level == RiskLevel.CRITICAL:
            logger.critical(f"组合回撤严重: {alert.current_value:.2%}")
            
            if self.config.auto_actions.get("auto_emergency_close", False):
                logger.critical("执行紧急平仓")
    
    async def _handle_volatility_alert(self, alert: RiskAlert):
        """处理波动率警报"""
        
        logger.warning(f"波动率异常: {alert.symbol}")
    
    async def _handle_correlation_alert(self, alert: RiskAlert):
        """处理相关性警报"""
        
        logger.info(f"相关性风险: {alert.symbol}")
    
    async def _log_alert(self, alert: RiskAlert):
        """记录警报"""
        
        level_map = {
            RiskLevel.LOW: "INFO",
            RiskLevel.MEDIUM: "WARNING", 
            RiskLevel.HIGH: "ERROR",
            RiskLevel.CRITICAL: "CRITICAL"
        }
        
        log_level = level_map.get(alert.level, "INFO")
        
        logger.log(
            log_level,
            f"[{alert.alert_type.value.upper()}] {alert.symbol}: {alert.message}"
        )
    
    async def _log_notification(self, message: str):
        """日志通知"""
        logger.info(f"[通知] {message}")
    
    def _calculate_portfolio_drawdown(self, positions: Dict[str, Any]) -> float:
        """计算组合回撤"""
        
        # 简化实现
        # 实际应该从历史数据计算
        return 0.0
    
    def _calculate_volatility(self, prices: List[StockPrice]) -> float:
        """计算波动率"""
        
        if len(prices) < 2:
            return 0.0
        
        returns = []
        for i in range(1, len(prices)):
            ret = (prices[i].close - prices[i-1].close) / prices[i-1].close
            returns.append(ret)
        
        import numpy as np
        return np.std(returns) if returns else 0.0
    
    def _assess_system_health(self, alerts: List[RiskAlert]) -> str:
        """评估系统健康状态"""
        
        critical_count = len([a for a in alerts if a.level == RiskLevel.CRITICAL])
        high_count = len([a for a in alerts if a.level == RiskLevel.HIGH])
        
        if critical_count > 0:
            return "critical"
        elif high_count > 3:
            return "warning"
        elif high_count > 0:
            return "attention"
        else:
            return "healthy"
    
    def get_monitoring_summary(self) -> Dict[str, Any]:
        """获取监控摘要"""
        
        if not self.monitoring_history:
            return {"status": "no_data"}
        
        latest_result = self.monitoring_history[-1]
        recent_alerts = [
            alert for alert in self.alert_history
            if (datetime.now() - alert.timestamp).total_seconds() < 3600  # 最近1小时
        ]
        
        return {
            "is_running": self.is_running,
            "last_check": latest_result.timestamp.isoformat(),
            "system_health": latest_result.system_health,
            "total_alerts_1h": len(recent_alerts),
            "critical_alerts": len(latest_result.critical_alerts),
            "check_interval": self.config.check_interval,
            "alert_handlers": {
                alert_type.value: len(handlers)
                for alert_type, handlers in self.alert_handlers.items()
            },
            "notification_methods": list(self.notification_handlers.keys())
        }
    
    def get_alert_statistics(self, days: int = 7) -> Dict[str, Any]:
        """获取警报统计"""
        
        cutoff_time = datetime.now() - timedelta(days=days)
        recent_alerts = [
            alert for alert in self.alert_history
            if alert.timestamp > cutoff_time
        ]
        
        if not recent_alerts:
            return {"period_days": days, "total_alerts": 0}
        
        # 统计各类警报
        alerts_by_level = {}
        alerts_by_type = {}
        alerts_by_hour = {}
        
        for alert in recent_alerts:
            level = alert.level.value
            alert_type = alert.alert_type.value
            hour = alert.timestamp.hour
            
            alerts_by_level[level] = alerts_by_level.get(level, 0) + 1
            alerts_by_type[alert_type] = alerts_by_type.get(alert_type, 0) + 1
            alerts_by_hour[hour] = alerts_by_hour.get(hour, 0) + 1
        
        return {
            "period_days": days,
            "total_alerts": len(recent_alerts),
            "alerts_by_level": alerts_by_level,
            "alerts_by_type": alerts_by_type,
            "alerts_by_hour": alerts_by_hour,
            "peak_hour": max(alerts_by_hour.items(), key=lambda x: x[1])[0] if alerts_by_hour else None,
            "most_common_alert": max(alerts_by_type.items(), key=lambda x: x[1])[0] if alerts_by_type else None
        }