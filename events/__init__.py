#!/usr/bin/env python3
"""
事件系统 - 完整版本
"""

# 基础类
from .base import (
    Event,
    MarketEvent,
    TradingEvent,
    RiskEvent,
    SystemEvent,
    AnalysisEvent,
    # 事件处理器 - 为了兼容旧代码暂时保留
    IEventHandler,
    EventHandler,
    TypedEventHandler,
    LoggingEventHandler
)

# 市场事件
from .market import (
    MarketDataEvent,
    KlineEvent,
    TickEvent,
    FactorEvent,
    FactorUpdateEvent
)

# 交易事件
from .trading import (
    SignalEvent,
    DirectionalSignal,
    OrderEvent,
    ExecutionEvent,
    PositionTargetEvent,
    RebalanceEvent,
    FillEvent,
    PartialFillEvent,
    OrderCancelledEvent
)

# 风险事件
from .risk import (
    RiskCheckEvent,
    OrderDecisionEvent,
    PositionLimitCheckEvent,
    DrawdownCheckEvent,
    LiquidityCheckEvent,
    OrderApprovedEvent,
    OrderRejectedEvent
)

# 系统事件
from .system import (
    LifecycleEvent,
    ErrorEvent,
    PerformanceEvent,
    SystemStartEvent,
    SystemStopEvent,
    BacktestCompleteEvent,
    DataErrorEvent,
    ConnectionErrorEvent,
    HeartbeatEvent,
    LatencyEvent
)

# 分析事件
from .analysis import (
    MetricsEvent,
    ReportEvent,
    DailyMetricsEvent,
    TradeMetricsEvent,
    PortfolioMetricsEvent,
    ReportGeneratedEvent,
    BacktestReportEvent
)

# 事件总线
from .bus import EventBus, event_bus

__all__ = [
    # 基础
    'Event',
    'MarketEvent',
    'TradingEvent',
    'RiskEvent',
    'SystemEvent',
    'AnalysisEvent',
    'IEventHandler',
    'EventHandler',
    'TypedEventHandler',
    'LoggingEventHandler',
    
    # 市场
    'MarketDataEvent',
    'KlineEvent',
    'TickEvent',
    'FactorEvent',
    'FactorUpdateEvent',
    
    # 交易
    'SignalEvent',
    'DirectionalSignal',
    'OrderEvent',
    'ExecutionEvent',
    'PositionTargetEvent',
    'RebalanceEvent',
    'FillEvent',
    'PartialFillEvent',
    'OrderCancelledEvent',
    
    # 风险
    'RiskCheckEvent',
    'OrderDecisionEvent',
    'PositionLimitCheckEvent',
    'DrawdownCheckEvent',
    'LiquidityCheckEvent',
    'OrderApprovedEvent',
    'OrderRejectedEvent',
    
    # 系统
    'LifecycleEvent',
    'ErrorEvent',
    'PerformanceEvent',
    'SystemStartEvent',
    'SystemStopEvent',
    'BacktestCompleteEvent',
    'DataErrorEvent',
    'ConnectionErrorEvent',
    'HeartbeatEvent',
    'LatencyEvent',
    
    # 分析
    'MetricsEvent',
    'ReportEvent',
    'DailyMetricsEvent',
    'TradeMetricsEvent',
    'PortfolioMetricsEvent',
    'ReportGeneratedEvent',
    'BacktestReportEvent',
    
    # 事件总线
    'EventBus',
    'event_bus'
]