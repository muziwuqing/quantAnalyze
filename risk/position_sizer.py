from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
from dataclasses import dataclass
import numpy as np
from loguru import logger

from .base import BaseRiskManager, RiskAlert, AlertType, RiskLevel, Position
from data.models import StockPrice


@dataclass
class PositionSizingConfig:
    """仓位配置"""
    method: str = "fixed"  # fixed, kelly, volatility, risk_parity
    fixed_size: float = 0.1  # 固定仓位比例
    max_position_size: float = 0.3  # 最大单个仓位比例
    min_position_size: float = 0.01  # 最小仓位比例
    kelly_fraction: float = 0.25  # Kelly公式分数
    risk_per_trade: float = 0.02  # 每笔交易风险
    max_portfolio_risk: float = 0.15  # 最大组合风险
    volatility_target: float = 0.15  # 目标波动率
    correlation_adjustment: bool = True  # 相关性调整


@dataclass
class PositionSizingResult:
    """仓位计算结果"""
    symbol: str
    suggested_size: float  # 建议仓位比例
    quantity: int  # 建议股数
    position_value: float  # 建议仓位价值
    risk_amount: float  # 风险金额
    reason: str  # 计算原因
    confidence: float  # 置信度
    adjustments: List[str]  # 调整说明


class PositionSizingManager(BaseRiskManager):
    """仓位管理器"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.sizing_config = PositionSizingConfig(**config.get("position_sizing", {}))
        self.position_history: List[PositionSizingResult] = []
        
    def calculate_position_size(
        self,
        symbol: str,
        signal_strength: float,
        current_price: float,
        total_capital: float,
        stop_loss_price: Optional[float] = None,
        volatility: Optional[float] = None,
        portfolio_positions: Optional[Dict[str, Position]] = None
    ) -> PositionSizingResult:
        """计算仓位大小"""
        
        config = self.sizing_config
        
        if config.method == "fixed":
            result = self._fixed_position_sizing(
                symbol, signal_strength, current_price, total_capital
            )
        elif config.method == "kelly":
            result = self._kelly_position_sizing(
                symbol, signal_strength, current_price, total_capital, stop_loss_price
            )
        elif config.method == "volatility":
            result = self._volatility_position_sizing(
                symbol, signal_strength, current_price, total_capital, volatility
            )
        elif config.method == "risk_parity":
            result = self._risk_parity_sizing(
                symbol, signal_strength, current_price, total_capital, 
                portfolio_positions
            )
        else:
            result = self._fixed_position_sizing(
                symbol, signal_strength, current_price, total_capital
            )
        
        # 应用最大最小限制
        result.suggested_size = max(
            config.min_position_size,
            min(result.suggested_size, config.max_position_size)
        )
        
        # 重新计算股数和价值
        result.quantity = int(result.suggested_size * total_capital / current_price)
        result.position_value = result.quantity * current_price
        
        # 相关性调整
        if config.correlation_adjustment and portfolio_positions:
            result = self._apply_correlation_adjustment(result, portfolio_positions)
        
        # 记录历史
        self.position_history.append(result)
        if len(self.position_history) > 1000:
            self.position_history = self.position_history[-1000:]
        
        return result
    
    def _fixed_position_sizing(
        self,
        symbol: str,
        signal_strength: float,
        current_price: float,
        total_capital: float
    ) -> PositionSizingResult:
        """固定仓位大小"""
        
        base_size = self.sizing_config.fixed_size
        
        # 根据信号强度调整
        adjusted_size = base_size * (0.5 + signal_strength * 0.5)
        
        position_value = adjusted_size * total_capital
        quantity = int(position_value / current_price)
        
        return PositionSizingResult(
            symbol=symbol,
            suggested_size=adjusted_size,
            quantity=quantity,
            position_value=position_value,
            risk_amount=position_value * 0.05,  # 假设5%风险
            reason=f"固定仓位: {base_size:.1%} × 信号强度调整: {signal_strength:.2f}",
            confidence=0.7,
            adjustments=[]
        )
    
    def _kelly_position_sizing(
        self,
        symbol: str,
        signal_strength: float,
        current_price: float,
        total_capital: float,
        stop_loss_price: Optional[float]
    ) -> PositionSizingResult:
        """Kelly公式仓位大小"""
        
        if stop_loss_price is None:
            # 没有止损价格时使用默认5%止损
            stop_loss_price = current_price * 0.95
        
        # 计算胜率和盈亏比（简化版）
        win_rate = 0.5 + signal_strength * 0.3  # 假设胜率与信号强度相关
        win_rate = max(0.1, min(0.9, win_rate))
        
        lose_rate = 1 - win_rate
        avg_win = current_price - stop_loss_price
        avg_loss = stop_loss_price - current_price
        
        if avg_loss <= 0:
            avg_loss = current_price * 0.05
        
        win_loss_ratio = avg_win / avg_loss
        
        # Kelly公式
        kelly_fraction = (win_rate * win_loss_ratio - lose_rate) / win_loss_ratio
        kelly_fraction = max(0, min(kelly_fraction, 0.25))  # 限制在0-25%
        
        # 应用保守调整
        adjusted_fraction = kelly_fraction * self.sizing_config.kelly_fraction
        
        suggested_size = adjusted_fraction
        position_value = suggested_size * total_capital
        quantity = int(position_value / current_price)
        
        risk_amount = quantity * abs(current_price - stop_loss_price)
        
        return PositionSizingResult(
            symbol=symbol,
            suggested_size=suggested_size,
            quantity=quantity,
            position_value=position_value,
            risk_amount=risk_amount,
            reason=f"Kelly公式: {kelly_fraction:.3f} × 保守调整: {self.sizing_config.kelly_fraction:.2f}",
            confidence=0.8,
            adjustments=[f"胜率: {win_rate:.2f}, 盈亏比: {win_loss_ratio:.2f}"]
        )
    
    def _volatility_position_sizing(
        self,
        symbol: str,
        signal_strength: float,
        current_price: float,
        total_capital: float,
        volatility: Optional[float]
    ) -> PositionSizingResult:
        """波动率调整仓位大小"""
        
        if volatility is None:
            volatility = 0.02  # 默认2%波动率
        
        # 目标波动率下的仓位大小
        target_volatility = self.sizing_config.volatility_target
        volatility_adjustment = target_volatility / volatility
        
        # 限制调整幅度
        volatility_adjustment = max(0.2, min(2.0, volatility_adjustment))
        
        base_size = self.sizing_config.fixed_size
        adjusted_size = base_size * volatility_adjustment * signal_strength
        
        position_value = adjusted_size * total_capital
        quantity = int(position_value / current_price)
        
        return PositionSizingResult(
            symbol=symbol,
            suggested_size=adjusted_size,
            quantity=quantity,
            position_value=position_value,
            risk_amount=position_value * volatility,
            reason=f"波动率调整: {volatility_adjustment:.2f} × 信号强度: {signal_strength:.2f}",
            confidence=0.75,
            adjustments=[f"当前波动率: {volatility:.2%}, 目标: {target_volatility:.2%}"]
        )
    
    def _risk_parity_sizing(
        self,
        symbol: str,
        signal_strength: float,
        current_price: float,
        total_capital: float,
        portfolio_positions: Optional[Dict[str, Position]]
    ) -> PositionSizingResult:
        """风险平价仓位大小"""
        
        if not portfolio_positions:
            # 没有其他持仓时使用固定仓位
            return self._fixed_position_sizing(symbol, signal_strength, current_price, total_capital)
        
        # 计算现有组合风险
        total_risk = sum(abs(p.return_rate) for p in portfolio_positions.values())
        
        # 目标均分风险
        target_risk_per_position = self.sizing_config.max_portfolio_risk / (len(portfolio_positions) + 1)
        
        # 根据信号强度调整
        risk_adjustment = signal_strength
        suggested_risk = target_risk_per_position * risk_adjustment
        
        # 转换为仓位大小
        suggested_size = suggested_risk / 0.15  # 假设15%风险对应100%仓位
        
        position_value = suggested_size * total_capital
        quantity = int(position_value / current_price)
        
        return PositionSizingResult(
            symbol=symbol,
            suggested_size=suggested_size,
            quantity=quantity,
            position_value=position_value,
            risk_amount=position_value * 0.15,
            reason=f"风险平价: 目标风险 {target_risk_per_position:.2%} × 信号调整: {risk_adjustment:.2f}",
            confidence=0.85,
            adjustments=[f"当前组合风险: {total_risk:.2%}, 持仓数: {len(portfolio_positions)}"]
        )
    
    def _apply_correlation_adjustment(
        self,
        result: PositionSizingResult,
        portfolio_positions: Dict[str, Position]
    ) -> PositionSizingResult:
        """应用相关性调整"""
        
        # 简化的相关性检查
        # 实际应该计算与现有持仓的相关性
        
        correlation_penalty = 0.0
        for symbol, position in portfolio_positions.items():
            # 假设相关性 penalty
            correlation_penalty += 0.05
        
        # 调整仓位大小
        adjusted_size = result.suggested_size * (1 - correlation_penalty)
        adjusted_size = max(self.sizing_config.min_position_size, adjusted_size)
        
        result.suggested_size = adjusted_size
        result.quantity = int(adjusted_size * result.position_value / result.position_value)
        result.position_value = result.quantity * result.position_value
        
        result.adjustments.append(f"相关性调整: {-correlation_penalty:.2%}")
        
        return result
    
    def validate_position_size(
        self,
        symbol: str,
        suggested_size: float,
        total_capital: float,
        current_positions: Dict[str, Position]
    ) -> List[RiskAlert]:
        """验证仓位大小"""
        
        alerts = []
        config = self.sizing_config
        
        # 检查单个仓位限制
        if suggested_size > config.max_position_size:
            alerts.append(RiskAlert(
                alert_type=AlertType.POSITION_LIMIT,
                symbol=symbol,
                level=RiskLevel.HIGH,
                message=f"建议仓位过大: {suggested_size:.1%} > {config.max_position_size:.1%}",
                current_value=suggested_size,
                threshold=config.max_position_size,
                timestamp=datetime.now(),
                action_required=True,
                suggested_action=f"减少仓位至 {config.max_position_size:.1%}"
            ))
        
        # 检查最小仓位
        if suggested_size < config.min_position_size:
            alerts.append(RiskAlert(
                alert_type=AlertType.POSITION_LIMIT,
                symbol=symbol,
                level=RiskLevel.LOW,
                message=f"建议仓位过小: {suggested_size:.1%} < {config.min_position_size:.1%}",
                current_value=suggested_size,
                threshold=config.min_position_size,
                timestamp=datetime.now(),
                action_required=False,
                suggested_action="考虑是否值得交易"
            ))
        
        # 检查组合总仓位
        current_total_size = sum(
            p.market_value / total_capital for p in current_positions.values()
        )
        new_total_size = current_total_size + suggested_size
        
        if new_total_size > 0.9:  # 总仓位不超过90%
            alerts.append(RiskAlert(
                alert_type=AlertType.POSITION_LIMIT,
                symbol="portfolio",
                level=RiskLevel.MEDIUM,
                message=f"组合总仓位过高: {new_total_size:.1%}",
                current_value=new_total_size,
                threshold=0.9,
                timestamp=datetime.now(),
                action_required=True,
                suggested_action="减少其他仓位或降低新仓位"
            ))
        
        return alerts
    
    def get_position_sizing_statistics(self) -> Dict[str, Any]:
        """获取仓位统计"""
        
        if not self.position_history:
            return {"status": "no_data"}
        
        recent_sizing = self.position_history[-100:]  # 最近100次
        
        avg_size = np.mean([s.suggested_size for s in recent_sizing])
        avg_quantity = np.mean([s.quantity for s in recent_sizing])
        avg_value = np.mean([s.position_value for s in recent_sizing])
        
        method_distribution = {}
        for sizing in recent_sizing:
            method = sizing.reason.split(":")[0]
            method_distribution[method] = method_distribution.get(method, 0) + 1
        
        return {
            "total_calculations": len(self.position_history),
            "recent_count": len(recent_sizing),
            "avg_size": avg_size,
            "avg_quantity": avg_quantity,
            "avg_value": avg_value,
            "method_distribution": method_distribution,
            "config": {
                "method": self.sizing_config.method,
                "max_position_size": self.sizing_config.max_position_size,
                "min_position_size": self.sizing_config.min_position_size
            }
        }
    
    def calculate_risk_metrics(
        self, 
        symbol: str, 
        prices: List[StockPrice],
        positions: Dict[str, Position]
    ) -> 'RiskMetrics':
        """计算风险指标"""
        
        # 基础风险指标计算
        if not prices:
            return RiskMetrics(
                symbol=symbol,
                timestamp=datetime.now(),
                volatility=0.0,
                max_drawdown=0.0,
                current_drawdown=0.0,
                var_95=0.0,
                var_99=0.0,
                beta=1.0,
                correlation={},
                position_risk=0.0,
                portfolio_risk=0.0
            )
        
        # 计算收益率
        returns = []
        for i in range(1, len(prices)):
            ret = (prices[i].close - prices[i-1].close) / prices[i-1].close
            returns.append(ret)
        
        volatility = np.std(returns) if returns else 0.0
        
        # 计算最大回撤
        max_price = max(p.close for p in prices)
        current_price = prices[-1].close
        max_drawdown = (max_price - min(p.close for p in prices)) / max_price
        current_drawdown = (max_price - current_price) / max_price
        
        # 计算VaR
        if returns:
            var_95 = np.percentile(returns, 5)
            var_99 = np.percentile(returns, 1)
        else:
            var_95 = var_99 = 0.0
        
        # 计算持仓风险
        position_risk = 0.0
        if symbol in positions:
            position = positions[symbol]
            position_risk = abs(position.return_rate) * volatility
        
        portfolio_risk = position_risk  # 简化版
        
        metrics = RiskMetrics(
            symbol=symbol,
            timestamp=datetime.now(),
            volatility=volatility,
            max_drawdown=max_drawdown,
            current_drawdown=current_drawdown,
            var_95=var_95,
            var_99=var_99,
            beta=1.0,
            correlation={},
            position_risk=position_risk,
            portfolio_risk=portfolio_risk
        )
        
        return metrics
    
    def monitor_risk(
        self, 
        positions: Dict[str, Position],
        market_data: Dict[str, List[StockPrice]]
    ) -> List[RiskAlert]:
        """监控风险"""
        
        alerts = []
        
        # 检查仓位限制
        total_assets = self.get_total_assets()
        for position in positions.values():
            position_alerts = self.risk_limits.validate_position(position, total_assets)
            alerts.extend(position_alerts)
        
        # 检查相关性风险
        correlation_alerts = self.check_correlation_risk(positions, market_data)
        alerts.extend(correlation_alerts)
        
        return alerts