from typing import List, Optional, Dict, Any
from datetime import datetime, date
from sqlalchemy.orm import Session
from sqlalchemy import and_, desc, asc, func, text
from loguru import logger

from .models import (
    StockInfoTable, StockPriceTable, FinancialDataTable,
    TradingSignalTable, TradingRecordTable, StrategyConfigTable, SystemLogTable
)
from ..data.models import StockInfo, StockPrice, FinancialData


class BaseRepository:
    """基础仓储类"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def _commit(self):
        """提交事务"""
        try:
            self.db.commit()
        except Exception as e:
            self.db.rollback()
            logger.error(f"数据库提交失败: {e}")
            raise


class StockRepository(BaseRepository):
    """股票数据仓储"""
    
    def save_stock_info(self, stock_info: StockInfo) -> bool:
        """保存股票基本信息"""
        try:
            db_stock = self.db.query(StockInfoTable).filter(
                StockInfoTable.symbol == stock_info.symbol
            ).first()
            
            if db_stock:
                # 更新现有记录
                db_stock.name = stock_info.name
                db_stock.market = stock_info.market
                db_stock.industry = stock_info.industry
                db_stock.sector = stock_info.sector
                db_stock.list_date = stock_info.list_date
                db_stock.is_st = stock_info.is_st
                db_stock.market_cap = stock_info.market_cap
                db_stock.updated_at = datetime.now()
            else:
                # 创建新记录
                db_stock = StockInfoTable(
                    symbol=stock_info.symbol,
                    name=stock_info.name,
                    market=stock_info.market,
                    industry=stock_info.industry,
                    sector=stock_info.sector,
                    list_date=stock_info.list_date,
                    is_st=stock_info.is_st,
                    market_cap=stock_info.market_cap
                )
                self.db.add(db_stock)
            
            self._commit()
            return True
        except Exception as e:
            logger.error(f"保存股票信息失败 {stock_info.symbol}: {e}")
            return False
    
    def get_stock_info(self, symbol: str) -> Optional[StockInfo]:
        """获取股票基本信息"""
        try:
            db_stock = self.db.query(StockInfoTable).filter(
                StockInfoTable.symbol == symbol
            ).first()
            
            if db_stock:
                return StockInfo(
                    symbol=db_stock.symbol,
                    name=db_stock.name,
                    market=db_stock.market,
                    industry=db_stock.industry,
                    sector=db_stock.sector,
                    list_date=db_stock.list_date,
                    is_st=db_stock.is_st,
                    market_cap=db_stock.market_cap
                )
            return None
        except Exception as e:
            logger.error(f"获取股票信息失败 {symbol}: {e}")
            return None
    
    def save_stock_prices(self, prices: List[StockPrice]) -> bool:
        """批量保存股票价格数据"""
        try:
            for price in prices:
                # 检查是否已存在
                existing = self.db.query(StockPriceTable).filter(
                    and_(
                        StockPriceTable.symbol == price.symbol,
                        StockPriceTable.datetime == price.datetime
                    )
                ).first()
                
                if not existing:
                    db_price = StockPriceTable(
                        symbol=price.symbol,
                        datetime=price.datetime,
                        open=price.open,
                        high=price.high,
                        low=price.low,
                        close=price.close,
                        volume=price.volume,
                        amount=price.amount,
                        turnover=price.turnover
                    )
                    self.db.add(db_price)
            
            self._commit()
            return True
        except Exception as e:
            logger.error(f"保存股票价格数据失败: {e}")
            return False
    
    def get_stock_prices(
        self, 
        symbol: str, 
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        limit: Optional[int] = None
    ) -> List[StockPrice]:
        """获取股票价格数据"""
        try:
            query = self.db.query(StockPriceTable).filter(
                StockPriceTable.symbol == symbol
            )
            
            if start_date:
                query = query.filter(StockPriceTable.datetime >= start_date)
            if end_date:
                query = query.filter(StockPriceTable.datetime <= end_date)
            
            query = query.order_by(desc(StockPriceTable.datetime))
            
            if limit:
                query = query.limit(limit)
            
            prices = []
            for db_price in query.all():
                price = StockPrice(
                    symbol=db_price.symbol,
                    datetime=db_price.datetime,
                    open=db_price.open,
                    high=db_price.high,
                    low=db_price.low,
                    close=db_price.close,
                    volume=db_price.volume,
                    amount=db_price.amount,
                    turnover=db_price.turnover
                )
                prices.append(price)
            
            return prices
        except Exception as e:
            logger.error(f"获取股票价格数据失败 {symbol}: {e}")
            return []
    
    def get_latest_price(self, symbol: str) -> Optional[StockPrice]:
        """获取最新价格"""
        try:
            db_price = self.db.query(StockPriceTable).filter(
                StockPriceTable.symbol == symbol
            ).order_by(desc(StockPriceTable.datetime)).first()
            
            if db_price:
                return StockPrice(
                    symbol=db_price.symbol,
                    datetime=db_price.datetime,
                    open=db_price.open,
                    high=db_price.high,
                    low=db_price.low,
                    close=db_price.close,
                    volume=db_price.volume,
                    amount=db_price.amount,
                    turnover=db_price.turnover
                )
            return None
        except Exception as e:
            logger.error(f"获取最新价格失败 {symbol}: {e}")
            return None
    
    def save_financial_data(self, financial_data: List[FinancialData]) -> bool:
        """保存财务数据"""
        try:
            for data in financial_data:
                # 检查是否已存在
                existing = self.db.query(FinancialDataTable).filter(
                    and_(
                        FinancialDataTable.symbol == data.symbol,
                        FinancialDataTable.report_date == data.report_date
                    )
                ).first()
                
                if not existing:
                    db_data = FinancialDataTable(
                        symbol=data.symbol,
                        report_date=data.report_date,
                        revenue=data.revenue,
                        net_profit=data.net_profit,
                        total_assets=data.total_assets,
                        total_liabilities=data.total_liabilities,
                        eps=data.eps,
                        pe_ratio=data.pe_ratio,
                        pb_ratio=data.pb_ratio,
                        roe=data.roe
                    )
                    self.db.add(db_data)
            
            self._commit()
            return True
        except Exception as e:
            logger.error(f"保存财务数据失败: {e}")
            return False
    
    def get_financial_data(self, symbol: str) -> List[FinancialData]:
        """获取财务数据"""
        try:
            db_data_list = self.db.query(FinancialDataTable).filter(
                FinancialDataTable.symbol == symbol
            ).order_by(desc(FinancialDataTable.report_date)).all()
            
            financial_data = []
            for db_data in db_data_list:
                data = FinancialData(
                    symbol=db_data.symbol,
                    report_date=db_data.report_date,
                    revenue=db_data.revenue,
                    net_profit=db_data.net_profit,
                    total_assets=db_data.total_assets,
                    total_liabilities=db_data.total_liabilities,
                    eps=db_data.eps,
                    pe_ratio=db_data.pe_ratio,
                    pb_ratio=db_data.pb_ratio,
                    roe=db_data.roe
                )
                financial_data.append(data)
            
            return financial_data
        except Exception as e:
            logger.error(f"获取财务数据失败 {symbol}: {e}")
            return []


class TradingRepository(BaseRepository):
    """交易数据仓储"""
    
    def save_trading_signal(
        self, 
        symbol: str, 
        signal_type: str, 
        signal_strength: float,
        price: float,
        strategy_name: str,
        reason: str
    ) -> bool:
        """保存交易信号"""
        try:
            signal = TradingSignalTable(
                symbol=symbol,
                signal_type=signal_type,
                signal_strength=signal_strength,
                price=price,
                strategy_name=strategy_name,
                reason=reason
            )
            self.db.add(signal)
            self._commit()
            return True
        except Exception as e:
            logger.error(f"保存交易信号失败 {symbol}: {e}")
            return False
    
    def get_latest_signals(
        self, 
        symbol: Optional[str] = None,
        signal_type: Optional[str] = None,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """获取最新交易信号"""
        try:
            query = self.db.query(TradingSignalTable)
            
            if symbol:
                query = query.filter(TradingSignalTable.symbol == symbol)
            if signal_type:
                query = query.filter(TradingSignalTable.signal_type == signal_type)
            
            signals = query.order_by(desc(TradingSignalTable.created_at)).limit(limit).all()
            
            result = []
            for signal in signals:
                result.append({
                    "symbol": signal.symbol,
                    "signal_type": signal.signal_type,
                    "signal_strength": signal.signal_strength,
                    "price": signal.price,
                    "strategy_name": signal.strategy_name,
                    "reason": signal.reason,
                    "created_at": signal.created_at
                })
            
            return result
        except Exception as e:
            logger.error(f"获取交易信号失败: {e}")
            return []


class SystemRepository(BaseRepository):
    """系统数据仓储"""
    
    def save_log(
        self, 
        level: str, 
        module: str, 
        message: str, 
        details: Optional[str] = None
    ) -> bool:
        """保存系统日志"""
        try:
            log = SystemLogTable(
                level=level,
                module=module,
                message=message,
                details=details
            )
            self.db.add(log)
            self._commit()
            return True
        except Exception as e:
            logger.error(f"保存系统日志失败: {e}")
            return False
    
    def get_logs(
        self, 
        level: Optional[str] = None,
        module: Optional[str] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """获取系统日志"""
        try:
            query = self.db.query(SystemLogTable)
            
            if level:
                query = query.filter(SystemLogTable.level == level)
            if module:
                query = query.filter(SystemLogTable.module == module)
            if start_time:
                query = query.filter(SystemLogTable.created_at >= start_time)
            if end_time:
                query = query.filter(SystemLogTable.created_at <= end_time)
            
            logs = query.order_by(desc(SystemLogTable.created_at)).limit(limit).all()
            
            result = []
            for log in logs:
                result.append({
                    "level": log.level,
                    "module": log.module,
                    "message": log.message,
                    "details": log.details,
                    "created_at": log.created_at
                })
            
            return result
        except Exception as e:
            logger.error(f"获取系统日志失败: {e}")
            return []