#!/usr/bin/env python3
"""
投资组合模块 (Portfolio Module)

系统的"大脑" - 负责头寸管理和资金管理

核心功能:
- 头寸管理：根据新信号和当前持仓，计算目标头寸
- 资金管理：根据总资金、风险敞口计算可投金额
- 生成订单：将目标头寸转化为具体订单指令

事件流:
输入: SignalEvent, FillEvent, MarketEvent
输出: OrderEvent
"""

from .position_tracker import PositionTracker
from .cash_manager import CashManager
from .position_sizer import PositionSizer, SizingMethod
from .portfolio_managers import (
    BasePortfolioManager,
    BacktestPortfolioManager,
    LivePortfolioManager,
    create_portfolio_manager
)

# 直接使用新的架构
PortfolioManager = BacktestPortfolioManager

__all__ = [
    # 通用组件 - 回测和实盘都使用
    'PositionTracker',
    'CashManager',
    'PositionSizer',
    'SizingMethod',

    # Portfolio管理器
    'PortfolioManager',
    'BasePortfolioManager',
    'BacktestPortfolioManager',
    'LivePortfolioManager',
    'create_portfolio_manager'
]