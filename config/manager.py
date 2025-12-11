import os
import json
import yaml
from typing import Dict, Any, Optional, Union
from pathlib import Path
from loguru import logger
from dataclasses import dataclass, asdict


@dataclass
class DatabaseConfig:
    """数据库配置"""
    host: str = "localhost"
    port: int = 5432
    database: str = "quant_trading"
    username: str = "postgres"
    password: str = ""
    pool_size: int = 10
    max_overflow: int = 20
    pool_timeout: int = 30
    pool_recycle: int = 3600


@dataclass
class RedisConfig:
    """Redis配置"""
    host: str = "localhost"
    port: int = 6379
    database: int = 0
    password: Optional[str] = None
    max_connections: int = 20
    socket_timeout: int = 5
    socket_connect_timeout: int = 5


@dataclass
class DataSourceConfig:
    """数据源配置"""
    primary_source: str = "tushare"
    tushare_token: Optional[str] = None
    tushare_points_per_minute: int = 200
    baostock_enabled: bool = True
    yfinance_enabled: bool = True
    cache_enabled: bool = True
    cache_ttl: int = 3600


@dataclass
class TradingConfig:
    """交易配置"""
    enabled: bool = False
    commission_rate: float = 0.001
    slippage_rate: float = 0.001
    default_stop_loss: float = 0.05
    max_position_ratio: float = 0.3
    max_daily_trades: int = 10
    decision_mode: str = "balanced"
    auto_execute: bool = False
    paper_trading: bool = True


@dataclass
class RiskConfig:
    """风险配置"""
    max_portfolio_risk: float = 0.02
    max_position_risk: float = 0.01
    var_confidence: float = 0.95
    max_drawdown_threshold: float = 0.15
    position_sizing_method: str = "fixed_fractional"
    risk_free_rate: float = 0.03
    rebalance_threshold: float = 0.05


@dataclass
class MonitoringConfig:
    """监控配置"""
    enabled: bool = True
    log_level: str = "INFO"
    log_file: str = "logs/trading.log"
    metrics_enabled: bool = True
    alert_email: Optional[str] = None
    alert_webhook: Optional[str] = None
    health_check_interval: int = 60


@dataclass
class SystemConfig:
    """系统配置"""
    database: DatabaseConfig
    redis: RedisConfig
    data_source: DataSourceConfig
    trading: TradingConfig
    risk: RiskConfig
    monitoring: MonitoringConfig
    
    def __init__(self):
        self.database = DatabaseConfig()
        self.redis = RedisConfig()
        self.data_source = DataSourceConfig()
        self.trading = TradingConfig()
        self.risk = RiskConfig()
        self.monitoring = MonitoringConfig()


class ConfigManager:
    """配置管理器"""
    
    def __init__(self, config_dir: str = "config"):
        self.config_dir = Path(config_dir)
        self.config_file = self.config_dir / "system.yaml"
        self.config = SystemConfig()
        
        # 确保配置目录存在
        self.config_dir.mkdir(exist_ok=True)
        
        # 加载配置
        self.load_config()
    
    def load_config(self) -> None:
        """加载配置文件"""
        try:
            if self.config_file.exists():
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    config_data = yaml.safe_load(f)
                
                if config_data:
                    self._update_config_from_dict(config_data)
                    logger.info(f"配置文件加载成功: {self.config_file}")
            else:
                # 如果配置文件不存在，创建默认配置
                self.save_config()
                logger.info(f"创建默认配置文件: {self.config_file}")
                
        except Exception as e:
            logger.error(f"加载配置文件失败: {e}")
            logger.info("使用默认配置")
    
    def save_config(self) -> None:
        """保存配置文件"""
        try:
            config_dict = asdict(self.config)
            
            with open(self.config_file, 'w', encoding='utf-8') as f:
                yaml.dump(config_dict, f, default_flow_style=False, allow_unicode=True)
            
            logger.info(f"配置文件保存成功: {self.config_file}")
            
        except Exception as e:
            logger.error(f"保存配置文件失败: {e}")
    
    def _update_config_from_dict(self, config_data: Dict[str, Any]) -> None:
        """从字典更新配置"""
        if 'database' in config_data:
            db_config = config_data['database']
            for key, value in db_config.items():
                if hasattr(self.config.database, key):
                    setattr(self.config.database, key, value)
        
        if 'redis' in config_data:
            redis_config = config_data['redis']
            for key, value in redis_config.items():
                if hasattr(self.config.redis, key):
                    setattr(self.config.redis, key, value)
        
        if 'data_source' in config_data:
            ds_config = config_data['data_source']
            for key, value in ds_config.items():
                if hasattr(self.config.data_source, key):
                    setattr(self.config.data_source, key, value)
        
        if 'trading' in config_data:
            trading_config = config_data['trading']
            for key, value in trading_config.items():
                if hasattr(self.config.trading, key):
                    setattr(self.config.trading, key, value)
        
        if 'risk' in config_data:
            risk_config = config_data['risk']
            for key, value in risk_config.items():
                if hasattr(self.config.risk, key):
                    setattr(self.config.risk, key, value)
        
        if 'monitoring' in config_data:
            monitoring_config = config_data['monitoring']
            for key, value in monitoring_config.items():
                if hasattr(self.config.monitoring, key):
                    setattr(self.config.monitoring, key, value)
    
    def get_database_url(self) -> str:
        """获取数据库连接URL"""
        db = self.config.database
        return f"postgresql://{db.username}:{db.password}@{db.host}:{db.port}/{db.database}"
    
    def get_redis_url(self) -> str:
        """获取Redis连接URL"""
        redis = self.config.redis
        if redis.password:
            return f"redis://:{redis.password}@{redis.host}:{redis.port}/{redis.database}"
        return f"redis://{redis.host}:{redis.port}/{redis.database}"
    
    def update_config(self, section: str, key: str, value: Any) -> bool:
        """更新配置项"""
        try:
            config_section = getattr(self.config, section, None)
            if config_section is None:
                logger.error(f"配置节不存在: {section}")
                return False
            
            if not hasattr(config_section, key):
                logger.error(f"配置项不存在: {section}.{key}")
                return False
            
            setattr(config_section, key, value)
            self.save_config()
            logger.info(f"配置更新成功: {section}.{key} = {value}")
            return True
            
        except Exception as e:
            logger.error(f"更新配置失败: {e}")
            return False
    
    def get_config_value(self, section: str, key: str, default: Any = None) -> Any:
        """获取配置值"""
        try:
            config_section = getattr(self.config, section, None)
            if config_section is None:
                return default
            
            return getattr(config_section, key, default)
            
        except Exception as e:
            logger.error(f"获取配置值失败: {e}")
            return default
    
    def export_config(self, file_path: str, format: str = "yaml") -> bool:
        """导出配置到文件"""
        try:
            config_dict = asdict(self.config)
            
            with open(file_path, 'w', encoding='utf-8') as f:
                if format.lower() == "json":
                    json.dump(config_dict, f, indent=2, ensure_ascii=False)
                else:
                    yaml.dump(config_dict, f, default_flow_style=False, allow_unicode=True)
            
            logger.info(f"配置导出成功: {file_path}")
            return True
            
        except Exception as e:
            logger.error(f"导出配置失败: {e}")
            return False
    
    def import_config(self, file_path: str) -> bool:
        """从文件导入配置"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                if file_path.endswith('.json'):
                    config_data = json.load(f)
                else:
                    config_data = yaml.safe_load(f)
            
            if config_data:
                self._update_config_from_dict(config_data)
                self.save_config()
                logger.info(f"配置导入成功: {file_path}")
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"导入配置失败: {e}")
            return False
    
    def validate_config(self) -> Dict[str, Any]:
        """验证配置有效性"""
        errors = []
        warnings = []
        
        # 验证数据库配置
        db = self.config.database
        if not db.host:
            errors.append("数据库主机不能为空")
        if db.port <= 0 or db.port > 65535:
            errors.append("数据库端口无效")
        if not db.database:
            errors.append("数据库名不能为空")
        
        # 验证Redis配置
        redis = self.config.redis
        if not redis.host:
            errors.append("Redis主机不能为空")
        if redis.port <= 0 or redis.port > 65535:
            errors.append("Redis端口无效")
        
        # 验证交易配置
        trading = self.config.trading
        if trading.commission_rate < 0 or trading.commission_rate > 0.01:
            warnings.append("佣金率可能不合理")
        if trading.default_stop_loss <= 0 or trading.default_stop_loss > 0.5:
            warnings.append("默认止损比例可能不合适")
        if trading.max_position_ratio <= 0 or trading.max_position_ratio > 1:
            errors.append("最大仓位比例无效")
        
        # 验证风险配置
        risk = self.config.risk
        if risk.max_portfolio_risk <= 0 or risk.max_portfolio_risk > 0.1:
            warnings.append("最大组合风险可能不合适")
        if risk.var_confidence <= 0 or risk.var_confidence >= 1:
            errors.append("VaR置信度无效")
        
        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings
        }
    
    def get_config_summary(self) -> Dict[str, Any]:
        """获取配置摘要"""
        return {
            "database": {
                "host": self.config.database.host,
                "port": self.config.database.port,
                "database": self.config.database.database
            },
            "redis": {
                "host": self.config.redis.host,
                "port": self.config.redis.port,
                "database": self.config.redis.database
            },
            "data_source": {
                "primary_source": self.config.data_source.primary_source,
                "cache_enabled": self.config.data_source.cache_enabled
            },
            "trading": {
                "enabled": self.config.trading.enabled,
                "paper_trading": self.config.trading.paper_trading,
                "decision_mode": self.config.trading.decision_mode
            },
            "risk": {
                "max_portfolio_risk": self.config.risk.max_portfolio_risk,
                "max_position_risk": self.config.risk.max_position_risk
            },
            "monitoring": {
                "enabled": self.config.monitoring.enabled,
                "log_level": self.config.monitoring.log_level
            }
        }


# 全局配置管理器实例
config_manager = ConfigManager()


def get_config() -> SystemConfig:
    """获取系统配置"""
    return config_manager.config


def reload_config() -> None:
    """重新加载配置"""
    config_manager.load_config()


def save_config() -> None:
    """保存配置"""
    config_manager.save_config()