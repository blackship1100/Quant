#!/usr/bin/env python3
"""
投资组合模块抽象接口
"""

from abc import ABC, abstractmethod
from typing import Dict, Optional
from events.base import EventHandler
from events import SignalEvent
from events import OrderEvent, FillEvent
from events import MarketDataEvent


class IPositionTracker(EventHandler):
    """持仓跟踪器抽象接口"""
    
    @abstractmethod
    def update_position(self, fill: FillEvent) -> None:
        """根据成交更新持仓"""
        pass
    
    @abstractmethod
    def get_position_quantity(self, symbol: str) -> int:
        """获取持仓数量"""
        pass
    
    @abstractmethod
    def get_position_value(self, symbol: str, current_price: float) -> float:
        """获取持仓市值"""
        pass
    
    @abstractmethod
    def get_unrealized_pnl(self, symbol: str, current_price: float) -> float:
        """获取未实现盈亏"""
        pass


class ICashManager(EventHandler):
    """现金管理器抽象接口"""
    
    @abstractmethod
    def get_cash_balance(self) -> float:
        """获取现金余额"""
        pass
    
    @abstractmethod
    def get_available_cash(self, reserved_ratio: float = 0.05) -> float:
        """获取可用现金"""
        pass
    
    @abstractmethod
    def can_afford(self, amount: float) -> bool:
        """检查是否有足够现金"""
        pass
    
    @abstractmethod
    def process_fill(self, fill: FillEvent) -> None:
        """处理成交事件，更新现金"""
        pass


class IPositionSizer(ABC):
    """头寸计算器抽象接口"""
    
    @abstractmethod
    def calculate_position_size(self, symbol: str, signal_strength: float,
                               current_price: float, available_cash: float,
                               current_position: int = 0, **kwargs) -> int:
        """计算建议的交易数量"""
        pass


class IPortfolioManager(EventHandler):
    """投资组合管理器抽象接口"""
    
    @abstractmethod
    async def process_signal(self, signal: SignalEvent) -> None:
        """处理交易信号，生成订单"""
        pass
    
    @abstractmethod
    def get_total_portfolio_value(self) -> float:
        """计算总资产价值"""
        pass
    
    @abstractmethod
    def get_portfolio_summary(self) -> Dict:
        """获取组合摘要"""
        pass
    
    @abstractmethod
    def get_performance_metrics(self) -> Dict:
        """获取业绩指标"""
        pass
    
    
