from typing import List, Optional, Dict, Any, Union
from datetime import datetime, date
from enum import Enum
from loguru import logger

from .base_provider import BaseDataProvider
from .tushare_provider import TushareProvider
from .baostock_provider import BaostockProvider
from .yfinance_provider import YfinanceProvider
from .models import StockInfo, StockPrice, RealTimeQuote, FinancialData
from config.settings import settings


class DataSource(Enum):
    TUSHARE = "tushare"
    BAOSTOCK = "baostock"
    YFINANCE = "yfinance"


class DataManager:
    """数据管理器 - 统一管理多个数据源"""
    
    def __init__(self):
        self.providers: Dict[DataSource, BaseDataProvider] = {}
        self._initialize_providers()
    
    def _initialize_providers(self):
        """初始化数据提供者"""
        config = {
            "tushare_token": settings.tushare_token,
            "baostock_session_id": settings.baostock_session_id
        }
        
        # 初始化各个数据提供者
        try:
            self.providers[DataSource.TUSHARE] = TushareProvider(config)
            logger.info("Tushare提供者初始化成功")
        except Exception as e:
            logger.error(f"Tushare提供者初始化失败: {e}")
        
        try:
            self.providers[DataSource.BAOSTOCK] = BaostockProvider(config)
            logger.info("BaoStock提供者初始化成功")
        except Exception as e:
            logger.error(f"BaoStock提供者初始化失败: {e}")
        
        try:
            self.providers[DataSource.YFINANCE] = YfinanceProvider(config)
            logger.info("Yahoo Finance提供者初始化成功")
        except Exception as e:
            logger.error(f"Yahoo Finance提供者初始化失败: {e}")
    
    def get_available_providers(self) -> List[DataSource]:
        """获取可用的数据提供者"""
        available = []
        for source, provider in self.providers.items():
            if provider.is_available():
                available.append(source)
        return available
    
    async def get_stock_info(
        self, 
        symbol: str, 
        preferred_source: Optional[DataSource] = None
    ) -> Optional[StockInfo]:
        """获取股票基本信息"""
        providers = self._get_providers_in_order(preferred_source)
        
        for source in providers:
            try:
                provider = self.providers[source]
                if provider.is_available():
                    result = await provider.get_stock_info(symbol)
                    if result:
                        logger.info(f"从{source.value}获取股票信息成功: {symbol}")
                        return result
            except Exception as e:
                logger.error(f"从{source.value}获取股票信息失败: {e}")
        
        logger.warning(f"无法获取股票信息: {symbol}")
        return None
    
    async def get_historical_prices(
        self, 
        symbol: str, 
        start_date: date, 
        end_date: date,
        frequency: str = "daily",
        preferred_source: Optional[DataSource] = None
    ) -> List[StockPrice]:
        """获取历史价格数据"""
        providers = self._get_providers_in_order(preferred_source)
        
        for source in providers:
            try:
                provider = self.providers[source]
                if provider.is_available():
                    result = await provider.get_historical_prices(
                        symbol, start_date, end_date, frequency
                    )
                    if result:
                        logger.info(f"从{source.value}获取历史价格成功: {symbol}, {len(result)}条记录")
                        return result
            except Exception as e:
                logger.error(f"从{source.value}获取历史价格失败: {e}")
        
        logger.warning(f"无法获取历史价格: {symbol}")
        return []
    
    async def get_realtime_quote(
        self, 
        symbol: str, 
        preferred_source: Optional[DataSource] = None
    ) -> Optional[RealTimeQuote]:
        """获取实时行情"""
        providers = self._get_providers_in_order(preferred_source)
        
        for source in providers:
            try:
                provider = self.providers[source]
                if provider.is_available():
                    result = await provider.get_realtime_quote(symbol)
                    if result:
                        logger.info(f"从{source.value}获取实时行情成功: {symbol}")
                        return result
            except Exception as e:
                logger.error(f"从{source.value}获取实时行情失败: {e}")
        
        logger.warning(f"无法获取实时行情: {symbol}")
        return None
    
    async def get_financial_data(
        self, 
        symbol: str, 
        preferred_source: Optional[DataSource] = None
    ) -> List[FinancialData]:
        """获取财务数据"""
        providers = self._get_providers_in_order(preferred_source)
        
        for source in providers:
            try:
                provider = self.providers[source]
                if provider.is_available():
                    result = await provider.get_financial_data(symbol)
                    if result:
                        logger.info(f"从{source.value}获取财务数据成功: {symbol}, {len(result)}条记录")
                        return result
            except Exception as e:
                logger.error(f"从{source.value}获取财务数据失败: {e}")
        
        logger.warning(f"无法获取财务数据: {symbol}")
        return []
    
    async def search_stocks(
        self, 
        keyword: str, 
        preferred_source: Optional[DataSource] = None
    ) -> List[StockInfo]:
        """搜索股票"""
        providers = self._get_providers_in_order(preferred_source)
        
        for source in providers:
            try:
                provider = self.providers[source]
                if provider.is_available():
                    result = await provider.search_stocks(keyword)
                    if result:
                        logger.info(f"从{source.value}搜索股票成功: {keyword}, {len(result)}条记录")
                        return result
            except Exception as e:
                logger.error(f"从{source.value}搜索股票失败: {e}")
        
        logger.warning(f"搜索股票无结果: {keyword}")
        return []
    
    def _get_providers_in_order(
        self, 
        preferred_source: Optional[DataSource] = None
    ) -> List[DataSource]:
        """获取按优先级排序的提供者列表"""
        if preferred_source and preferred_source in self.providers:
            return [preferred_source] + [s for s in self.providers if s != preferred_source]
        
        # 默认优先级顺序
        priority_order = [
            DataSource.TUSHARE,
            DataSource.BAOSTOCK,
            DataSource.YFINANCE
        ]
        
        available = self.get_available_providers()
        return [s for s in priority_order if s in available]
    
    def get_provider_status(self) -> Dict[str, Dict[str, Any]]:
        """获取所有提供者的状态"""
        status = {}
        for source, provider in self.providers.items():
            status[source.value] = {
                "available": provider.is_available(),
                "rate_limit": provider.get_rate_limit()
            }
        return status
    
    async def initialize(self):
        """初始化数据管理器"""
        logger.info("数据管理器初始化中...")
        # 重新初始化提供者以确保连接正常
        self._initialize_providers()
        logger.info("数据管理器初始化完成")


# 全局数据管理器实例
data_manager = DataManager()