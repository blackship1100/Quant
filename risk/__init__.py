#!/usr/bin/env python3
"""
风险模块 (Risk Module)

订单执行前的最后一道安全网

核心功能:
- 单笔风险控制：订单金额限制
- 总风险控制：持仓集中度控制
- 流动性风险：成交量检查
- 合规风险：黑名单检查
- 模型风险：信号频率限制

事件流:
输入: OrderEvent
输出: OrderEvent (通过检查) 或 ErrorEvent (拒绝)
"""

from .risk_manager import RiskManager
from .risk_rules import (
    IRiskRule,
    SingleOrderRiskRule,
    PositionConcentrationRule,
    LiquidityRiskRule,
    ComplianceRule,
    SignalFrequencyRule
)

__all__ = [
    'RiskManager',
    'IRiskRule',
    'SingleOrderRiskRule',
    'PositionConcentrationRule', 
    'LiquidityRiskRule',
    'ComplianceRule',
    'SignalFrequencyRule'
]