from typing import List, Dict, Any, Optional
from datetime import datetime
from loguru import logger

from .base import BaseStrategy, StrategyConfig
from .ma_cross_strategy import MACrossStrategy, EMAcrossStrategy
from .rsi_strategy import RSIStrategy
from .decision_engine import DecisionEngine, DecisionMode, DecisionCriteria
from .backtest import BacktestEngine, BacktestConfig
from data.models import StockPrice


class StrategyManager:
    """策略管理器"""
    
    def __init__(self):
        self.strategies: Dict[str, BaseStrategy] = {}
        self.decision_engine: Optional[DecisionEngine] = None
        self.backtest_engine: Optional[BacktestEngine] = None
        
        # 默认策略配置
        self.default_strategy_configs = {
            "ma_cross_10_30": {
                "name": "MA_Cross_10_30",
                "parameters": {
                    "fast_period": 10,
                    "slow_period": 30,
                    "signal_threshold": 0.02,
                    "volume_confirmation": True,
                    "trend_confirmation": True
                },
                "enabled": True,
                "max_position_size": 100000.0,
                "risk_level": "medium"
            },
            "ema_cross_12_26": {
                "name": "EMA_Cross_12_26",
                "parameters": {
                    "fast_period": 12,
                    "slow_period": 26,
                    "signal_period": 9
                },
                "enabled": True,
                "max_position_size": 100000.0,
                "risk_level": "medium"
            },
            "rsi_14": {
                "name": "RSI_14",
                "parameters": {
                    "rsi_period": 14,
                    "overbought_level": 70,
                    "oversold_level": 30,
                    "confirmation_period": 3,
                    "trend_filter": True,
                    "volume_filter": True
                },
                "enabled": True,
                "max_position_size": 100000.0,
                "risk_level": "medium"
            }
        }
        
        self._initialize_default_strategies()
    
    def _initialize_default_strategies(self):
        """初始化默认策略"""
        
        for config_key, config_data in self.default_strategy_configs.items():
            config = StrategyConfig(**config_data)
            
            if config_key == "ma_cross_10_30":
                strategy = MACrossStrategy(config)
            elif config_key == "ema_cross_12_26":
                strategy = EMAcrossStrategy(config)
            elif config_key == "rsi_14":
                strategy = RSIStrategy(config)
            else:
                continue
            
            self.strategies[config_key] = strategy
            logger.info(f"默认策略已初始化: {config_key}")
    
    def initialize_decision_engine(self, config: Dict[str, Any]):
        """初始化决策引擎"""
        
        engine_config = {
            "mode": config.get("mode", "balanced"),
            "decision_criteria": config.get("decision_criteria", {}),
            "signal_composer": config.get("signal_composer", {
                "combination_method": "weighted_average",
                "confidence_threshold": 0.6,
                "contradiction_handling": "priority"
            })
        }
        
        self.decision_engine = DecisionEngine(engine_config)
        
        # 注册策略到决策引擎
        for strategy in self.strategies.values():
            self.decision_engine.register_strategy(strategy)
        
        logger.info("决策引擎已初始化")
    
    def add_strategy(self, strategy: BaseStrategy):
        """添加策略"""
        self.strategies[strategy.name] = strategy
        
        if self.decision_engine:
            self.decision_engine.register_strategy(strategy)
        
        logger.info(f"策略已添加: {strategy.name}")
    
    def remove_strategy(self, strategy_name: str):
        """移除策略"""
        if strategy_name in self.strategies:
            del self.strategies[strategy_name]
            
            if self.decision_engine:
                self.decision_engine.unregister_strategy(strategy_name)
            
            logger.info(f"策略已移除: {strategy_name}")
    
    def update_strategy_config(self, strategy_name: str, new_config: StrategyConfig):
        """更新策略配置"""
        if strategy_name not in self.strategies:
            logger.error(f"策略不存在: {strategy_name}")
            return
        
        strategy = self.strategies[strategy_name]
        strategy.update_config(new_config)
        
        logger.info(f"策略配置已更新: {strategy_name}")
    
    def get_strategy(self, strategy_name: str) -> Optional[BaseStrategy]:
        """获取策略"""
        return self.strategies.get(strategy_name)
    
    def list_strategies(self) -> List[Dict[str, Any]]:
        """列出所有策略"""
        
        strategy_list = []
        for name, strategy in self.strategies.items():
            strategy_list.append({
                "name": name,
                "enabled": strategy.enabled,
                "performance": strategy.get_performance_summary()
            })
        
        return strategy_list
    
    def run_backtest(
        self,
        symbols: List[str],
        price_data: Dict[str, List[StockPrice]],
        backtest_config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """运行回测"""
        
        if not self.decision_engine:
            logger.error("决策引擎未初始化")
            return {"error": "决策引擎未初始化"}
        
        # 创建回测配置
        config = BacktestConfig(
            start_date=backtest_config["start_date"],
            end_date=backtest_config["end_date"],
            initial_capital=backtest_config.get("initial_capital", 100000.0),
            commission_rate=backtest_config.get("commission_rate", 0.001),
            slippage=backtest_config.get("slippage", 0.001),
            position_size=backtest_config.get("position_size", 0.3),
            max_positions=backtest_config.get("max_positions", 5),
            stop_loss=backtest_config.get("stop_loss", 0.05),
            take_profit=backtest_config.get("take_profit", 0.10)
        )
        
        # 创建回测引擎
        self.backtest_engine = BacktestEngine(config, self.decision_engine)
        
        # 运行回测
        results = self.backtest_engine.run_backtest(symbols, price_data)
        
        return results
    
    def get_decision_statistics(self) -> Dict[str, Any]:
        """获取决策统计"""
        
        if not self.decision_engine:
            return {"error": "决策引擎未初始化"}
        
        return self.decision_engine.get_decision_statistics()
    
    def optimize_strategy_parameters(
        self,
        strategy_name: str,
        parameter_ranges: Dict[str, List[Any]],
        optimization_data: Dict[str, List[StockPrice]],
        optimization_target: str = "sharpe_ratio"
    ) -> Dict[str, Any]:
        """策略参数优化"""
        
        if strategy_name not in self.strategies:
            logger.error(f"策略不存在: {strategy_name}")
            return {"error": "策略不存在"}
        
        logger.info(f"开始优化策略参数: {strategy_name}")
        
        best_config = None
        best_score = float('-inf')
        optimization_results = []
        
        # 生成参数组合
        parameter_combinations = self._generate_parameter_combinations(parameter_ranges)
        
        for i, params in enumerate(parameter_combinations):
            logger.info(f"测试参数组合 {i+1}/{len(parameter_combinations)}: {params}")
            
            # 更新策略配置
            strategy = self.strategies[strategy_name]
            original_params = strategy.config.parameters.copy()
            strategy.config.parameters.update(params)
            
            try:
                # 运行回测
                backtest_config = {
                    "start_date": optimization_data["start_date"],
                    "end_date": optimization_data["end_date"],
                    "initial_capital": 100000.0
                }
                
                results = self.run_backtest(
                    optimization_data["symbols"],
                    optimization_data["price_data"],
                    backtest_config
                )
                
                if "error" not in results:
                    score = results.get(optimization_target, 0)
                    
                    optimization_results.append({
                        "parameters": params.copy(),
                        "score": score,
                        "results": results
                    })
                    
                    if score > best_score:
                        best_score = score
                        best_config = params.copy()
                
            except Exception as e:
                logger.error(f"参数组合测试失败: {e}")
            
            finally:
                # 恢复原始参数
                strategy.config.parameters = original_params
        
        # 应用最佳参数
        if best_config:
            strategy = self.strategies[strategy_name]
            strategy.config.parameters.update(best_config)
            logger.info(f"最佳参数已应用: {best_config}")
        
        return {
            "best_parameters": best_config,
            "best_score": best_score,
            "optimization_results": optimization_results
        }
    
    def _generate_parameter_combinations(
        self, 
        parameter_ranges: Dict[str, List[Any]]
    ) -> List[Dict[str, Any]]:
        """生成参数组合"""
        
        import itertools
        
        keys = list(parameter_ranges.keys())
        values = list(parameter_ranges.values())
        
        combinations = []
        for combination in itertools.product(*values):
            param_dict = dict(zip(keys, combination))
            combinations.append(param_dict)
        
        return combinations
    
    def export_strategy_config(self, strategy_name: str) -> Optional[Dict[str, Any]]:
        """导出策略配置"""
        
        if strategy_name not in self.strategies:
            return None
        
        strategy = self.strategies[strategy_name]
        
        return {
            "name": strategy.name,
            "config": {
                "parameters": strategy.config.parameters,
                "enabled": strategy.config.enabled,
                "max_position_size": strategy.config.max_position_size,
                "risk_level": strategy.config.risk_level
            },
            "performance": strategy.get_performance_summary()
        }
    
    def import_strategy_config(self, config_data: Dict[str, Any]) -> bool:
        """导入策略配置"""
        
        try:
            name = config_data["name"]
            config = StrategyConfig(**config_data["config"])
            
            if name in self.strategies:
                # 更新现有策略
                self.strategies[name].update_config(config)
            else:
                # 创建新策略
                if "ma_cross" in name.lower():
                    strategy = MACrossStrategy(config)
                elif "ema_cross" in name.lower():
                    strategy = EMAcrossStrategy(config)
                elif "rsi" in name.lower():
                    strategy = RSIStrategy(config)
                else:
                    logger.error(f"无法识别策略类型: {name}")
                    return False
                
                self.add_strategy(strategy)
            
            logger.info(f"策略配置已导入: {name}")
            return True
            
        except Exception as e:
            logger.error(f"策略配置导入失败: {e}")
            return False
    
    def initialize(self):
        """初始化策略管理器"""
        logger.info("策略管理器初始化中...")
        
        # 初始化决策引擎
        default_decision_config = {
            "mode": "balanced",
            "decision_criteria": {
                "min_confidence": 0.6,
                "max_risk_level": "high"
            },
            "signal_composer": {
                "combination_method": "weighted_average",
                "confidence_threshold": 0.6,
                "contradiction_handling": "priority"
            }
        }
        self.initialize_decision_engine(default_decision_config)
        
        logger.info("策略管理器初始化完成")


# 全局策略管理器实例
strategy_manager = StrategyManager()