#!/usr/bin/env python3
"""
绩效模块抽象接口
"""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional
from events.base import EventHandler
from events.trading import FillEvent
from events import KlineEvent


class ITradeRecorder(EventHandler):
    """交易记录器抽象接口"""
    
    @abstractmethod
    def record_trade(self, fill: FillEvent):
        """记录交易"""
        pass
    
    @abstractmethod
    def get_trades_by_symbol(self, symbol: str) -> List:
        """获取指定股票的交易记录"""
        pass
    
    @abstractmethod
    def get_trading_summary(self) -> Dict:
        """获取交易摘要统计"""
        pass
    
    @abstractmethod
    def create_daily_snapshot(self, date_str: str, portfolio_summary: Dict):
        """创建每日快照"""
        pass


class IMetricsCalculator(ABC):
    """指标计算器抽象接口"""
    
    @abstractmethod
    def calculate_sharpe_ratio(self, returns: List[float], risk_free_rate: float = 0.02) -> float:
        """计算夏普比率"""
        pass
    
    @abstractmethod
    def calculate_max_drawdown(self, equity_curve: List[float]) -> Dict:
        """计算最大回撤"""
        pass
    
    @abstractmethod
    def calculate_volatility(self, returns: List[float], annualize: bool = True) -> float:
        """计算波动率"""
        pass
    
    @abstractmethod
    def calculate_win_rate(self, trades: List) -> Dict:
        """计算胜率相关指标"""
        pass
    
    @abstractmethod
    def calculate_gross_win_rate(self, trades: List) -> Dict:
        """计算毛胜率相关指标（不含手续费）"""
        pass


class IPerformanceAnalyzer(EventHandler):
    """绩效分析器抽象接口"""
    
    @abstractmethod
    def update_equity_curve(self, portfolio_value: float, timestamp: int) -> None:
        """更新权益曲线"""
        pass
    
    @abstractmethod
    def generate_performance_report(self) -> Dict:
        """生成绩效报告"""
        pass
    
    @abstractmethod
    def get_current_metrics(self) -> Dict:
        """获取当前绩效指标"""
        pass