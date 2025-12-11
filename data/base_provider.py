from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
from datetime import datetime, date
from .models import StockInfo, StockPrice, RealTimeQuote, FinancialData


class BaseDataProvider(ABC):
    """数据提供者基类"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.name = self.__class__.__name__
    
    @abstractmethod
    async def get_stock_info(self, symbol: str) -> Optional[StockInfo]:
        """获取股票基本信息"""
        pass
    
    @abstractmethod
    async def get_historical_prices(
        self, 
        symbol: str, 
        start_date: date, 
        end_date: date,
        frequency: str = "daily"
    ) -> List[StockPrice]:
        """获取历史价格数据"""
        pass
    
    @abstractmethod
    async def get_realtime_quote(self, symbol: str) -> Optional[RealTimeQuote]:
        """获取实时行情"""
        pass
    
    @abstractmethod
    async def get_financial_data(self, symbol: str) -> List[FinancialData]:
        """获取财务数据"""
        pass
    
    @abstractmethod
    async def search_stocks(self, keyword: str) -> List[StockInfo]:
        """搜索股票"""
        pass
    
    def is_available(self) -> bool:
        """检查数据源是否可用"""
        return True
    
    def get_rate_limit(self) -> Dict[str, int]:
        """获取API限制信息"""
        return {"requests_per_minute": 60, "requests_per_day": 1000}