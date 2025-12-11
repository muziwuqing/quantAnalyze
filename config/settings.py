from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # 数据库配置
    database_url: str = "postgresql://username:password@localhost:5432/quantanalyze"
    redis_url: str = "redis://localhost:6379/0"
    
    # API配置
    tushare_token: Optional[str] = None
    baostock_session_id: Optional[str] = None
    
    # 应用配置
    debug: bool = True
    log_level: str = "INFO"
    cache_ttl: int = 300
    
    # 交易配置
    max_position_size: float = 100000.0
    risk_level: str = "medium"
    
    # 数据源配置
    data_sources: list = ["tushare", "baostock", "yfinance"]
    
    class Config:
        env_file = ".env"


settings = Settings()