import baostock as bs
import pandas as pd
from typing import List, Optional, Dict, Any
from datetime import datetime, date, timedelta
from .base_provider import BaseDataProvider
from .models import StockInfo, StockPrice, RealTimeQuote, FinancialData
from loguru import logger


class BaostockProvider(BaseDataProvider):
    """BaoStock数据提供者"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.session_id = config.get("baostock_session_id")
        self.is_connected = False
    
    def _connect(self):
        """连接BaoStock"""
        if not self.is_connected:
            login_result = bs.login()
            if login_result.error_code == '0':
                self.is_connected = True
                logger.info("BaoStock连接成功")
            else:
                logger.error(f"BaoStock连接失败: {login_result.error_msg}")
    
    def is_available(self) -> bool:
        self._connect()
        return self.is_connected
    
    async def get_stock_info(self, symbol: str) -> Optional[StockInfo]:
        """获取股票基本信息"""
        if not self.is_available():
            return None
        
        try:
            # 转换股票代码格式
            bs_symbol = self._convert_symbol(symbol)
            
            # 获取证券信息
            rs = bs.query_stock_basic()
            if rs.error_code != '0':
                return None
            
            # 查找对应股票
            stock_list = []
            while (rs.error_code == '0') & rs.next():
                row = rs.get_row_data()
                if row[0] == bs_symbol:  # code
                    return StockInfo(
                        symbol=row[0],
                        name=row[1],  # code_name
                        market=row[2][0],  # market: sh/sz -> S/Z
                        industry=row[3] if len(row) > 3 else None,
                        sector=None,
                        list_date=datetime.strptime(row[4], '%Y-%m-%d') if len(row) > 4 and row[4] else None,
                        is_st='ST' in row[1]
                    )
            
            return None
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
            bs_symbol = self._convert_symbol(symbol)
            start_str = start_date.strftime('%Y-%m-%d')
            end_str = end_date.strftime('%Y-%m-%d')
            
            # 获取K线数据
            fields = "date,code,open,high,low,close,volume,amount,turn,pctChg"
            rs = bs.query_history_k_data_plus(
                bs_symbol,
                start_date=start_str,
                end_date=end_str,
                frequency="d" if frequency == "daily" else frequency,
                fields=fields
            )
            
            if rs.error_code != '0':
                logger.error(f"获取历史数据失败: {rs.error_msg}")
                return []
            
            prices = []
            while (rs.error_code == '0') & rs.next():
                row = rs.get_row_data()
                if row[0]:  # date不为空
                    price = StockPrice(
                        symbol=row[1],  # code
                        datetime=datetime.strptime(row[0], '%Y-%m-%d'),  # date
                        open=float(row[2]) if row[2] else 0.0,  # open
                        high=float(row[3]) if row[3] else 0.0,  # high
                        low=float(row[4]) if row[4] else 0.0,  # low
                        close=float(row[5]) if row[5] else 0.0,  # close
                        volume=int(float(row[6])) if row[6] else 0,  # volume
                        amount=float(row[7]) if row[7] else 0.0,  # amount
                        turnover=float(row[8]) if row[8] else None  # turn
                    )
                    prices.append(price)
            
            return sorted(prices, key=lambda x: x.datetime)
        except Exception as e:
            logger.error(f"获取历史价格失败 {symbol}: {e}")
            return []
    
    async def get_realtime_quote(self, symbol: str) -> Optional[RealTimeQuote]:
        """获取实时行情"""
        # BaoStock不提供实时行情
        logger.warning("BaoStock不提供实时行情数据")
        return None
    
    async def get_financial_data(self, symbol: str) -> List[FinancialData]:
        """获取财务数据"""
        if not self.is_available():
            return []
        
        try:
            bs_symbol = self._convert_symbol(symbol)
            
            # 获取盈利能力数据
            rs_profit = bs.query_profit_data(code=bs_symbol, year=2023, quarter=3)
            financial_data = []
            
            if rs_profit.error_code == '0':
                while rs_profit.next():
                    row = rs_profit.get_row_data()
                    if row[1]:  # roeAvg不为空
                        data = FinancialData(
                            symbol=symbol,
                            report_date=datetime.strptime(f"{row[0]}-{row[2]}", '%Y-%m'),  # year-quarter
                            revenue=float(row[3]) if row[3] else None,  # netProfit
                            net_profit=float(row[3]) if row[3] else None,
                            eps=None,
                            roe=float(row[1]) if row[1] else None  # roeAvg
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
            rs = bs.query_stock_basic()
            if rs.error_code != '0':
                return []
            
            stocks = []
            while (rs.error_code == '0') & rs.next():
                row = rs.get_row_data()
                if (keyword.lower() in row[0].lower() or 
                    keyword.lower() in row[1].lower()):
                    stock = StockInfo(
                        symbol=row[0],
                        name=row[1],
                        market=row[2][0] if row[2] else None,
                        industry=row[3] if len(row) > 3 else None,
                        sector=None,
                        list_date=datetime.strptime(row[4], '%Y-%m-%d') if len(row) > 4 and row[4] else None,
                        is_st='ST' in row[1]
                    )
                    stocks.append(stock)
                    if len(stocks) >= 20:  # 限制返回数量
                        break
            
            return stocks
        except Exception as e:
            logger.error(f"搜索股票失败 {keyword}: {e}")
            return []
    
    def _convert_symbol(self, symbol: str) -> str:
        """转换股票代码格式"""
        if '.' in symbol:
            # sh.600000 -> 600000
            return symbol.split('.')[1]
        elif symbol.startswith(('6', '0', '3')):
            return symbol
        return symbol
    
    def get_rate_limit(self) -> Dict[str, int]:
        return {"requests_per_minute": 100, "requests_per_day": 1000}