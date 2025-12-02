#!/usr/bin/env python3
"""
券商/交易接口模块 (Brokers Module)

统一各类交易接口的抽象层，支持：
- 数字货币交易所 (CCXT)
- 港美股券商 (IB, 富途, 老虎等)
- 国内券商 (未来扩展)

核心功能:
- 账户查询：余额、持仓
- 订单管理：下单、撤单、查询
- 市场数据：实时价格（私有接口）
"""

from .base import BaseBroker
from .ccxt import CCXTBroker

__all__ = [
    'BaseBroker',
    'CCXTBroker',
]