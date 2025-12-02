#!/usr/bin/env python3
"""
事件系统基础类 - 极简设计
"""

import uuid
import time
from abc import ABC, abstractmethod
from typing import Optional, List, Type


class Event(ABC):
    """极简基类 - 只包含必要属性"""
    
    def __init__(self, parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        self.id = str(uuid.uuid4())
        self.parent_id = parent_id  # 追踪事件因果链
        self.timestamp = timestamp or int(time.time() * 1000)
    
    @classmethod
    def event_name(cls) -> str:
        """返回事件名称，用于日志和调试"""
        return cls.__name__
    
    def __repr__(self):
        return f"{self.__class__.__name__}(id={self.id[:8]}...)"


# L1层：领域分类
class MarketEvent(Event):
    """市场事件基类"""
    pass


class TradingEvent(Event):
    """交易事件基类"""
    pass


class RiskEvent(Event):
    """风险事件基类"""
    pass


class SystemEvent(Event):
    """系统事件基类"""
    pass


class AnalysisEvent(Event):
    """分析事件基类"""
    pass


# 事件处理器接口和基类 - 兼容旧代码
class IEventHandler(ABC):
    """事件处理器接口"""
    
    @abstractmethod
    async def handle(self, event: Event) -> None:
        """处理事件"""
        pass
    
    def can_handle(self, event: Event) -> bool:
        """检查是否能处理该事件"""
        return True


class EventHandler(IEventHandler):
    """事件处理器基础实现类"""
    
    @abstractmethod
    async def handle(self, event: Event) -> None:
        """处理事件 - 子类必须实现"""
        pass
    
    def can_handle(self, event: Event) -> bool:
        """检查是否能处理该事件 - 子类可重写"""
        return True
    
    def __str__(self) -> str:
        return f"{self.__class__.__name__}()"


class TypedEventHandler(EventHandler):
    """支持事件类型过滤的处理器基类"""
    
    def __init__(self, accepted_event_types: List[Type[Event]] = None):
        self.accepted_event_types = set(accepted_event_types or [])
    
    def can_handle(self, event: Event) -> bool:
        """根据事件类型过滤"""
        if not self.accepted_event_types:
            return True
        return any(isinstance(event, event_type) for event_type in self.accepted_event_types)
    
    @abstractmethod
    async def handle(self, event: Event) -> None:
        """处理事件 - 子类实现具体逻辑"""
        pass


class LoggingEventHandler(EventHandler):
    """日志记录事件处理器"""
    
    def __init__(self, log_prefix: str = "📝"):
        self.log_prefix = log_prefix
    
    async def handle(self, event: Event) -> None:
        """记录事件信息"""
        print(f"{self.log_prefix} Event: {event.__class__.__name__} "
              f"at {event.timestamp}")
    
    def can_handle(self, event: Event) -> bool:
        """接受所有事件"""
        return True