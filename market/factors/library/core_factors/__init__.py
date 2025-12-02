#!/usr/bin/env python3
"""
核心因子库 - 手动实现的正确增量计算因子

所有因子都经过仔细验证，实现了正确的增量计算逻辑。
与自动转换的因子不同，这些因子的计算逻辑都是根据原始公式手动实现的。
"""

from .rsi import RSIFactor
from .macd import MACDFactor
from .kdj import KDJFactor, KDJKFactor, KDJDFactor, KDJJFactor
from .cci import CCIFactor
from .bollinger import BollingerFactor, BollingerBandwidthFactor
from .atr import ATRFactor
from .bias import BiasFactor
from .obv import OBVFactor
from .vwap import VWAPFactor
from .adx import ADXFactor, ADXDIPlusFactor, ADXDIMinusFactor

__all__ = [
    # RSI因子
    'RSIFactor',

    # MACD因子
    'MACDFactor',

    # KDJ因子
    'KDJFactor',
    'KDJKFactor',
    'KDJDFactor',
    'KDJJFactor',

    # CCI因子
    'CCIFactor',

    # Bollinger因子
    'BollingerFactor',
    'BollingerBandwidthFactor',

    # ATR因子
    'ATRFactor',

    # Bias因子
    'BiasFactor',

    # OBV因子
    'OBVFactor',

    # VWAP因子
    'VWAPFactor',

    # ADX因子
    'ADXFactor',
    'ADXDIPlusFactor',
    'ADXDIMinusFactor',
]
