#!/usr/bin/env python3
"""
绩效模块 (Performance Module)

实时监控和评估策略表现

核心功能:
- 记录交易：将每笔成交记录到数据库
- 计算绩效指标：实时更新夏普比率、最大回撤、年化收益等
- 生成可视化报告：权益曲线、持仓分布等
- 账户快照：每日资产快照

事件流:
输入: FillEvent, MarketEvent
输出: ReportEvent (可选)
"""

from .performance_analyzer import PerformanceAnalyzer
from .trade_recorder import TradeRecorder
from .metrics_calculator import MetricsCalculator

__all__ = [
    'PerformanceAnalyzer',
    'TradeRecorder', 
    'MetricsCalculator'
]