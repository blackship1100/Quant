#!/usr/bin/env python3
"""
数据模块 - 重构后的清晰接口
"""

# 抽象接口
from .interfaces import IMarketData, IDataProvider, IDataProcessor, IDataEngine

# 基础实现
from .base import MarketData, BaseDataProvider, BaseDataProcessor

# 具体实现和全局实例
from .engine import DataEngine, data_engine

__all__ = [
    # 抽象接口
    'IMarketData', 'IDataProvider', 'IDataProcessor', 'IDataEngine',
    
    # 基础实现
    'MarketData', 'BaseDataProvider', 'BaseDataProcessor',
    
    # 具体实现
    'DataEngine', 'data_engine'
]