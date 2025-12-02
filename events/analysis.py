#!/usr/bin/env python3
"""
分析事件 - 指标计算和报告相关
"""

from typing import Optional, Dict, Any
from .base import AnalysisEvent


# L2层：功能分类
class MetricsEvent(AnalysisEvent):
    """指标事件"""
    
    def __init__(self, metrics: Dict[str, Any],
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        super().__init__(parent_id, timestamp)
        self.metrics = metrics


class ReportEvent(AnalysisEvent):
    """报告事件"""
    pass


# L3层：具体实现
class DailyMetricsEvent(MetricsEvent):
    """日度指标"""
    
    def __init__(self, date: str, pnl: float, returns: float, positions: Dict,
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        metrics = {
            'date': date,
            'pnl': pnl,
            'returns': returns,
            'positions': positions
        }
        super().__init__(metrics, parent_id, timestamp)
        self.date = date
        self.pnl = pnl
        self.returns = returns
        self.positions = positions


class TradeMetricsEvent(MetricsEvent):
    """交易指标"""
    
    def __init__(self, symbol: str, entry_price: float, exit_price: float,
                 pnl: float, holding_period: int,
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        metrics = {
            'symbol': symbol,
            'entry_price': entry_price,
            'exit_price': exit_price,
            'pnl': pnl,
            'holding_period': holding_period,
            'return': (exit_price - entry_price) / entry_price if entry_price != 0 else 0
        }
        super().__init__(metrics, parent_id, timestamp)
        self.symbol = symbol
        self.entry_price = entry_price
        self.exit_price = exit_price
        self.pnl = pnl
        self.holding_period = holding_period


class PortfolioMetricsEvent(MetricsEvent):
    """组合指标"""
    
    def __init__(self, total_value: float, cash: float, positions_value: float,
                 returns: float, drawdown: float,
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        metrics = {
            'total_value': total_value,
            'cash': cash,
            'positions_value': positions_value,
            'returns': returns,
            'drawdown': drawdown
        }
        super().__init__(metrics, parent_id, timestamp)
        self.total_value = total_value
        self.cash = cash
        self.positions_value = positions_value
        self.returns = returns
        self.drawdown = drawdown


class ReportGeneratedEvent(ReportEvent):
    """报告生成完成"""
    
    def __init__(self, report_type: str, file_path: str,
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        super().__init__(parent_id, timestamp)
        self.report_type = report_type  # html, pdf, csv
        self.file_path = file_path


class BacktestReportEvent(ReportEvent):
    """回测报告"""
    
    def __init__(self, summary: Dict, trades: list, equity_curve: list,
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        super().__init__(parent_id, timestamp)
        self.summary = summary
        self.trades = trades
        self.equity_curve = equity_curve