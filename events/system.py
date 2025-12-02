#!/usr/bin/env python3
"""
系统事件 - 生命周期、错误、性能相关
"""

from typing import Optional, Dict
from .base import SystemEvent


# L2层：功能分类
class LifecycleEvent(SystemEvent):
    """生命周期事件"""
    pass


class ErrorEvent(SystemEvent):
    """错误事件"""
    
    def __init__(self, error_type: str, message: str, 
                 details: Optional[Dict] = None,
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        super().__init__(parent_id, timestamp)
        self.error_type = error_type
        self.message = message
        self.details = details or {}


class PerformanceEvent(SystemEvent):
    """性能事件"""
    pass


# L3层：具体实现
class SystemStartEvent(LifecycleEvent):
    """系统启动"""
    
    def __init__(self, mode: str, config: Optional[Dict] = None,
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        super().__init__(parent_id, timestamp)
        self.mode = mode  # backtest, paper, live
        self.config = config or {}


class SystemStopEvent(LifecycleEvent):
    """系统停止"""
    
    def __init__(self, reason: str = 'normal', stats: Optional[Dict] = None,
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        super().__init__(parent_id, timestamp)
        self.reason = reason
        self.stats = stats  # 运行统计


class BacktestCompleteEvent(LifecycleEvent):
    """回测完成"""
    
    def __init__(self, metrics: Dict,
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        super().__init__(parent_id, timestamp)
        self.metrics = metrics


class DataErrorEvent(ErrorEvent):
    """数据错误"""
    
    def __init__(self, symbol: str, message: str, error_code: Optional[str] = None,
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        details = {'symbol': symbol, 'code': error_code}
        super().__init__('data_error', message, details, parent_id, timestamp)
        self.symbol = symbol
        self.error_code = error_code


class ConnectionErrorEvent(ErrorEvent):
    """连接错误"""
    
    def __init__(self, service: str, message: str, retry_count: int = 0,
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        details = {'service': service, 'retry_count': retry_count}
        super().__init__('connection_error', message, details, parent_id, timestamp)
        self.service = service
        self.retry_count = retry_count


class HeartbeatEvent(PerformanceEvent):
    """心跳事件"""
    
    def __init__(self, module: str, status: str = 'alive',
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        super().__init__(parent_id, timestamp)
        self.module = module
        self.status = status


class LatencyEvent(PerformanceEvent):
    """延迟监控事件"""
    
    def __init__(self, stage: str, latency_ms: float,
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        super().__init__(parent_id, timestamp)
        self.stage = stage  # signal_to_order, order_to_fill等
        self.latency_ms = latency_ms