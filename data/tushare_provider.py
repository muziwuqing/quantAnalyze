import tushare as ts
import pandas as pd
from typing import List, Optional, Dict, Any
from datetime import datetime, date, timedelta
from .base_provider import BaseDataProvider
from .models import StockInfo, StockPrice, RealTimeQuote, FinancialData
from loguru import logger


class TushareProvider(BaseDataProvider):
    """Tushare数据提供者"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.token = config.get("tushare_token")
        if self.token:
            ts.set_token(self.token)
            self.pro = ts.pro_api()
        else:
            logger.warning("Tushare token not provided")
            self.pro = None
    
    def is_available(self) -> bool:
        return self.pro is not None and self.token is not None
    
    async def get_stock_info(self, symbol: str) -> Optional[StockInfo]:
        """获取股票基本信息"""
        if not self.is_available():
            return None
        
        try:
            # 转换股票代码格式
            ts_symbol = self._convert_symbol(symbol)
            
            # 获取基本信息
            df = self.pro.stock_basic(ts_code=ts_symbol)
            if df.empty:
                return None
            
            row = df.iloc[0]
            return StockInfo(
                symbol=row['ts_code'],
                name=row['name'],
                market=row['market'],
                industry=row.get('industry'),
                sector=row.get('area'),
                list_date=datetime.strptime(row['list_date'], '%Y%m%d') if row.get('list_date') else None,
                is_st='ST' in row['name']
            )
        except Exception as e:
            logger.error(f"获取股票信息失败 {symbol}: {e}")
            return None
    
    async def get_historical_prices(
        self, 
        symbol: str, 
        start_date: date, 
        end_date: date,
        frequency: str = "daily"
    ) -> List[StockPrice]:
        """获取历史价格数据"""
        if not self.is_available():
            return []
        
        try:
            ts_symbol = self._convert_symbol(symbol)
            start_str = start_date.strftime('%Y%m%d')
            end_str = end_date.strftime('%Y%m%d')
            
            # 获取日线数据
            df = self.pro.daily(
                ts_code=ts_symbol,
                start_date=start_str,
                end_date=end_str
            )
            
            if df.empty:
                return []
            
            prices = []
            for _, row in df.iterrows():
                price = StockPrice(
                    symbol=row['ts_code'],
                    datetime=datetime.strptime(row['trade_date'], '%Y%m%d'),
                    open=float(row['open']),
                    high=float(row['high']),
                    low=float(row['low']),
                    close=float(row['close']),
                    volume=int(row['vol']),
                    amount=float(row['amount']) * 1000  # tushare单位是千元
                )
                prices.append(price)
            
            return sorted(prices, key=lambda x: x.datetime)
        except Exception as e:
            logger.error(f"获取历史价格失败 {symbol}: {e}")
            return []
    
    async def get_realtime_quote(self, symbol: str) -> Optional[RealTimeQuote]:
        """获取实时行情"""
        # Tushare实时行情需要高级权限，这里返回模拟数据
        logger.warning("Tushare实时行情需要高级权限")
        return None
    
    async def get_financial_data(self, symbol: str) -> List[FinancialData]:
        """获取财务数据"""
        if not self.is_available():
            return []
        
        try:
            ts_symbol = self._convert_symbol(symbol)
            
            # 获取最新财务指标
            df = self.pro.fina_indicator(ts_code=ts_symbol, limit=4)
            
            if df.empty:
                return []
            
            financial_data = []
            for _, row in df.iterrows():
                data = FinancialData(
                    symbol=row['ts_code'],
                    report_date=datetime.strptime(row['end_date'], '%Y%m%d'),
                    revenue=float(row.get('revenue', 0)),
                    net_profit=float(row.get('n_income', 0)),
                    total_assets=float(row.get('total_assets', 0)),
                    total_liabilities=float(row.get('total_liab', 0)),
                    eps=float(row.get('basic_eps', 0)),
                    pe_ratio=float(row.get('pe', 0)) if row.get('pe') else None,
                    pb_ratio=float(row.get('pb', 0)) if row.get('pb') else None,
                    roe=float(row.get('roe', 0)) if row.get('roe') else None
                )
                financial_data.append(data)
            
            return financial_data
        except Exception as e:
            logger.error(f"获取财务数据失败 {symbol}: {e}")
            return []
    
    async def search_stocks(self, keyword: str) -> List[StockInfo]:
        """搜索股票"""
        if not self.is_available():
            return []
        
        try:
            # 获取所有股票基本信息
            df = self.pro.stock_basic()
            
            # 按名称或代码搜索
            filtered = df[
                df['name'].str.contains(keyword, case=False, na=False) |
                df['ts_code'].str.contains(keyword, case=False, na=False)
            ]
            
            stocks = []
            for _, row in filtered.iterrows():
                stock = StockInfo(
                    symbol=row['ts_code'],
                    name=row['name'],
                    market=row['market'],
                    industry=row.get('industry'),
                    sector=row.get('area'),
                    list_date=datetime.strptime(row['list_date'], '%Y%m%d') if row.get('list_date') else None,
                    is_st='ST' in row['name']
                )
                stocks.append(stock)
            
            return stocks[:20]  # 限制返回数量
        except Exception as e:
            logger.error(f"搜索股票失败 {keyword}: {e}")
            return []
    
    def _convert_symbol(self, symbol: str) -> str:
        """转换股票代码格式"""
        if '.' not in symbol:
            # 如果没有后缀，根据数字判断市场
            if symbol.startswith('6'):
                return f"{symbol}.SH"
            elif symbol.startswith(('0', '3')):
                return f"{symbol}.SZ"
            else:
                return symbol
        return symbol.upper()
    
    def get_rate_limit(self) -> Dict[str, int]:
        return {"requests_per_minute": 200, "requests_per_day": 2000}