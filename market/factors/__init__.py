#!/usr/bin/env python3
"""
因子模块 - 重构后的清晰接口
"""

# 新的抽象接口和实现
from .interfaces import IFactor, IFactorEngine
from .base import BaseFactor
from .engine import factor_engine

__all__ = [
    'IFactor', 'IFactorEngine',
    'BaseFactor',
    'factor_engine'
]