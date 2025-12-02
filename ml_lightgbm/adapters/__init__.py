#!/usr/bin/env python3
"""
适配器模块

专门用于集成现有的因子库和回测框架
"""

from .factor_library_adapter import FactorLibraryAdapter
from .clickhouse_data_adapter import ClickHouseDataAdapter
from .backtest_framework_adapter import BacktestFrameworkAdapter

__all__ = [
    'FactorLibraryAdapter',
    'ClickHouseDataAdapter', 
    'BacktestFrameworkAdapter'
]