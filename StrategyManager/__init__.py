"""
策略管理器模块 v1.0
- 量化策略基类和管理框架
- 支持多种策略类型：因子选股、择时、配对交易等
- 高性能回测和实盘交易支持
- 风险管理和资金管理
"""

from .base import BaseStrategy, StrategyType, SignalType, TradingSignal, Position, StrategyConfig
from .strategy_manager import StrategyManager

__version__ = "1.0.0"
__all__ = ['BaseStrategy', 'StrategyType', 'SignalType', 'TradingSignal', 'Position', 'StrategyConfig', 'StrategyManager']