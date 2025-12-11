from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Dict, Any


@dataclass
class StockInfo:
    """股票基本信息"""
    symbol: str
    name: str
    market: str  # SH, SZ, BJ
    industry: Optional[str] = None
    sector: Optional[str] = None
    list_date: Optional[datetime] = None
    is_st: bool = False
    market_cap: Optional[float] = None


@dataclass
class StockPrice:
    """股票价格数据"""
    symbol: str
    datetime: datetime
    open: float
    high: float
    low: float
    close: float
    volume: int
    amount: float  # 成交额
    turnover: Optional[float] = None  # 换手率


@dataclass
class RealTimeQuote:
    """实时行情数据"""
    symbol: str
    name: str
    current_price: float
    open_price: float
    high_price: float
    low_price: float
    volume: int
    amount: float
    bid_price: list  # 买盘价格 [买一, 买二, ...]
    bid_volume: list  # 买盘数量
    ask_price: list  # 卖盘价格
    ask_volume: list  # 卖盘数量
    update_time: datetime


@dataclass
class FinancialData:
    """财务数据"""
    symbol: str
    report_date: datetime
    revenue: Optional[float] = None
    net_profit: Optional[float] = None
    total_assets: Optional[float] = None
    total_liabilities: Optional[float] = None
    eps: Optional[float] = None  # 每股收益
    pe_ratio: Optional[float] = None  # 市盈率
    pb_ratio: Optional[float] = None  # 市净率
    roe: Optional[float] = None  # 净资产收益率