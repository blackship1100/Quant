#!/usr/bin/env python3
"""
策略模块 - 重构后的清晰接口
"""

# 新的抽象接口和实现
from .interfaces import IStrategy, IStrategyEngine
from .base import BaseStrategy
from .engine import strategy_engine

__all__ = [
    'IStrategy', 'IStrategyEngine',
    'BaseStrategy', 
    'strategy_engine'
]