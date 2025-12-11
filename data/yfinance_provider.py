import yfinance as yf
import pandas as pd
from typing import List, Optional, Dict, Any
from datetime import datetime, date, timedelta
from .base_provider import BaseDataProvider
from .models import StockInfo, StockPrice, RealTimeQuote, FinancialData
from loguru import logger


class YfinanceProvider(BaseDataProvider):
    """Yahoo Finance数据提供者"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
    
    def is_available(self) -> bool:
        return True
    
    async def get_stock_info(self, symbol: str) -> Optional[StockInfo]:
        """获取股票基本信息"""
        try:
            # 转换为Yahoo Finance格式
            yf_symbol = self._convert_symbol(symbol)
            ticker = yf.Ticker(yf_symbol)
            info = ticker.info
            
            if not info or 'symbol' not in info:
                return None
            
            return StockInfo(
                symbol=info.get('symbol', yf_symbol),
                name=info.get('longName', info.get('shortName', '')),
                market=self._get_market_from_symbol(yf_symbol),
                industry=info.get('industry'),
                sector=info.get('sector'),
                list_date=None,  # Yahoo Finance通常不提供上市日期
                is_st=False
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
        try:
            yf_symbol = self._convert_symbol(symbol)
            ticker = yf.Ticker(yf_symbol)
            
            # 转换频率参数
            interval = self._convert_frequency(frequency)
            
            # 获取历史数据
            df = ticker.history(
                start=start_date,
                end=end_date,
                interval=interval
            )
            
            if df.empty:
                return []
            
            prices = []
            for date, row in df.iterrows():
                price = StockPrice(
                    symbol=yf_symbol,
                    datetime=date.to_pydatetime(),
                    open=float(row['Open']),
                    high=float(row['High']),
                    low=float(row['Low']),
                    close=float(row['Close']),
                    volume=int(row['Volume']),
                    amount=float(row['Volume'] * row['Close']),  # 估算成交额
                    turnover=None
                )
                prices.append(price)
            
            return sorted(prices, key=lambda x: x.datetime)
        except Exception as e:
            logger.error(f"获取历史价格失败 {symbol}: {e}")
            return []
    
    async def get_realtime_quote(self, symbol: str) -> Optional[RealTimeQuote]:
        """获取实时行情"""
        try:
            yf_symbol = self._convert_symbol(symbol)
            ticker = yf.Ticker(yf_symbol)
            
            # 获取最新数据
            info = ticker.info
            history = ticker.history(period="1d", interval="1m")
            
            if history.empty:
                return None
            
            latest = history.iloc[-1]
            
            return RealTimeQuote(
                symbol=yf_symbol,
                name=info.get('longName', info.get('shortName', '')),
                current_price=float(latest['Close']),
                open_price=float(latest['Open']),
                high_price=float(latest['High']),
                low_price=float(latest['Low']),
                volume=int(latest['Volume']),
                amount=float(latest['Volume'] * latest['Close']),
                bid_price=[],  # Yahoo Finance不提供详细买卖盘
                bid_volume=[],
                ask_price=[],
                ask_volume=[],
                update_time=datetime.now()
            )
        except Exception as e:
            logger.error(f"获取实时行情失败 {symbol}: {e}")
            return None
    
    async def get_financial_data(self, symbol: str) -> List[FinancialData]:
        """获取财务数据"""
        try:
            yf_symbol = self._convert_symbol(symbol)
            ticker = yf.Ticker(yf_symbol)
            
            info = ticker.info
            financial_data = []
            
            # 获取最新财务指标
            data = FinancialData(
                symbol=yf_symbol,
                report_date=datetime.now(),
                revenue=info.get('totalRevenue'),
                net_profit=info.get('netIncomeToCommon'),
                total_assets=info.get('totalAssets'),
                total_liabilities=info.get('totalLiab'),
                eps=info.get('trailingEps'),
                pe_ratio=info.get('trailingPE'),
                pb_ratio=info.get('priceToBook'),
                roe=info.get('returnOnEquity')
            )
            financial_data.append(data)
            
            return financial_data
        except Exception as e:
            logger.error(f"获取财务数据失败 {symbol}: {e}")
            return []
    
    async def search_stocks(self, keyword: str) -> List[StockInfo]:
        """搜索股票"""
        # Yahoo Finance的搜索功能有限，这里返回空
        logger.warning("Yahoo Finance搜索功能有限")
        return []
    
    def _convert_symbol(self, symbol: str) -> str:
        """转换为Yahoo Finance格式"""
        if '.' in symbol:
            # 600000.SS (上海), 000001.SZ (深圳)
            if symbol.endswith('.SH') or symbol.endswith('.SZ'):
                base = symbol.split('.')[0]
                if symbol.endswith('.SH'):
                    return f"{base}.SS"
                else:
                    return f"{base}.SZ"
        
        # 如果是纯数字，根据首位判断
        elif symbol.isdigit():
            if symbol.startswith('6'):
                return f"{symbol}.SS"
            elif symbol.startswith(('0', '3')):
                return f"{symbol}.SZ"
        
        return symbol
    
    def _convert_frequency(self, frequency: str) -> str:
        """转换频率参数"""
        freq_map = {
            "daily": "1d",
            "weekly": "1wk",
            "monthly": "1mo",
            "hourly": "1h",
            "minute": "1m"
        }
        return freq_map.get(frequency, "1d")
    
    def _get_market_from_symbol(self, symbol: str) -> str:
        """从股票代码获取市场信息"""
        if symbol.endswith('.SS'):
            return 'SH'
        elif symbol.endswith('.SZ'):
            return 'SZ'
        elif symbol.endswith('.HK'):
            return 'HK'
        else:
            return 'US'
    
    def get_rate_limit(self) -> Dict[str, int]:
        return {"requests_per_minute": 2000, "requests_per_day": 100000}