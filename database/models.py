from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, Text, Index
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.sql import func
from datetime import datetime

Base = declarative_base()


class StockInfoTable(Base):
    """股票基本信息表"""
    __tablename__ = 'stock_info'
    
    symbol = Column(String(20), primary_key=True)
    name = Column(String(100), nullable=False)
    market = Column(String(10), nullable=False)
    industry = Column(String(100))
    sector = Column(String(100))
    list_date = Column(DateTime)
    is_st = Column(Boolean, default=False)
    market_cap = Column(Float)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())


class StockPriceTable(Base):
    """股票价格数据表"""
    __tablename__ = 'stock_prices'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(20), nullable=False)
    datetime = Column(DateTime, nullable=False)
    open = Column(Float, nullable=False)
    high = Column(Float, nullable=False)
    low = Column(Float, nullable=False)
    close = Column(Float, nullable=False)
    volume = Column(Integer, nullable=False)
    amount = Column(Float)
    turnover = Column(Float)
    created_at = Column(DateTime, default=func.now())
    
    # 复合索引
    __table_args__ = (
        Index('idx_symbol_datetime', 'symbol', 'datetime'),
        Index('idx_datetime', 'datetime'),
    )


class FinancialDataTable(Base):
    """财务数据表"""
    __tablename__ = 'financial_data'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(20), nullable=False)
    report_date = Column(DateTime, nullable=False)
    revenue = Column(Float)
    net_profit = Column(Float)
    total_assets = Column(Float)
    total_liabilities = Column(Float)
    eps = Column(Float)
    pe_ratio = Column(Float)
    pb_ratio = Column(Float)
    roe = Column(Float)
    created_at = Column(DateTime, default=func.now())
    
    # 复合索引
    __table_args__ = (
        Index('idx_symbol_report_date', 'symbol', 'report_date'),
    )


class TradingSignalTable(Base):
    """交易信号表"""
    __tablename__ = 'trading_signals'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(20), nullable=False)
    signal_type = Column(String(20), nullable=False)  # BUY, SELL, HOLD
    signal_strength = Column(Float)  # 信号强度 0-1
    price = Column(Float)  # 信号价格
    strategy_name = Column(String(100))  # 策略名称
    reason = Column(Text)  # 信号原因
    created_at = Column(DateTime, default=func.now())
    
    # 索引
    __table_args__ = (
        Index('idx_symbol_signal_time', 'symbol', 'created_at'),
    )


class TradingRecordTable(Base):
    """交易记录表"""
    __tablename__ = 'trading_records'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(String(50), unique=True, nullable=False)
    symbol = Column(String(20), nullable=False)
    action = Column(String(20), nullable=False)  # BUY, SELL
    quantity = Column(Integer, nullable=False)
    price = Column(Float, nullable=False)
    amount = Column(Float, nullable=False)
    commission = Column(Float)
    status = Column(String(20), default='PENDING')  # PENDING, FILLED, CANCELLED
    created_at = Column(DateTime, default=func.now())
    filled_at = Column(DateTime)
    
    # 索引
    __table_args__ = (
        Index('idx_symbol_action_time', 'symbol', 'action', 'created_at'),
    )


class StrategyConfigTable(Base):
    """策略配置表"""
    __tablename__ = 'strategy_configs'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), unique=True, nullable=False)
    config = Column(Text, nullable=False)  # JSON配置
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())


class SystemLogTable(Base):
    """系统日志表"""
    __tablename__ = 'system_logs'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    level = Column(String(20), nullable=False)  # INFO, WARNING, ERROR
    module = Column(String(100))
    message = Column(Text, nullable=False)
    details = Column(Text)  # 详细信息(JSON)
    created_at = Column(DateTime, default=func.now())
    
    # 索引
    __table_args__ = (
        Index('idx_level_time', 'level', 'created_at'),
        Index('idx_module_time', 'module', 'created_at'),
    )