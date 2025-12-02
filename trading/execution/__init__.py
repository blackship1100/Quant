#!/usr/bin/env python3
"""
执行模块 (Execution Module) - 统一架构

与外部经纪商API交互，执行订单并监控状态

统一架构:
- ExecutionEngine: 统一执行引擎，使用Handler模式支持不同执行模式
- BacktestHandler: 回测执行处理器，基于历史数据模拟执行
- LiveHandler: 实盘执行处理器，连接真实券商API
- 模块化手续费计算: 可插拔的手续费模型

事件流:
输入: OrderEvent (来自风险模块)
输出: FillEvent (成交回报)
"""

# 执行引擎 - 直接继承模式
from .execution_engine import (
    ExecutionEngine,
    BacktestExecutionEngine, LiveExecutionEngine, CCXTExecutionEngine
)
from .execution_handlers import ExecutionHandler, BacktestHandler, LiveHandler

# 尝试导入CCXTHandler，如果ccxt未安装则跳过（仅回测时可用）
try:
    from .ccxt_handler import CCXTHandler
except ImportError:
    CCXTHandler = None  # 回测模式不需要ccxt

# 订单管理
from .order_manager import OrderManager, OrderStatus

# 手续费模型
from .commission_models import (
    ICommissionModel, PercentageCommissionModel, TieredCommissionModel
)

# 接口
from .interfaces import IExecutionEngine, IOrderManager

__all__ = [
    # 执行引擎 - 继承模式
    'ExecutionEngine',
    'BacktestExecutionEngine',
    'LiveExecutionEngine',
    'CCXTExecutionEngine',

    # 执行处理器
    'ExecutionHandler',
    'BacktestHandler',
    'LiveHandler',
    'CCXTHandler',

    # 订单管理
    'OrderManager',
    'OrderStatus',

    # 手续费模型
    'ICommissionModel',
    'PercentageCommissionModel',
    'TieredCommissionModel',

    # 接口
    'IExecutionEngine',
    'IOrderManager'
]