#!/usr/bin/env python3
"""
事件总线具体实现
"""

import asyncio
from typing import Dict, List, Any, Optional, Union, Type
from collections import defaultdict, deque
from inspect import isclass

from .base import Event, IEventHandler
from abc import ABC


class EventBus:
    """
    事件总线具体实现 - 支持元数据路由
    
    功能：
    1. 事件发布/订阅管理
    2. 异步事件处理  
    3. 事件历史记录和统计
    4. 性能监控
    5. 元数据路由优化
    """
    
    def __init__(self, max_history: int = None):
        self._handlers: Dict[Type[Event], List[Dict]] = defaultdict(list)  # 事件类 -> 处理器列表
        # 不限制历史大小，避免丢失数据
        self._event_history: List[Event] = []
        self._max_history = max_history
        self._stats = {
            'total_events': 0,
            'events_by_type': defaultdict(int),
            'handler_errors': 0
        }
    
    def subscribe(self, event_type: Type[Event], handler: IEventHandler, 
                  metadata_filter: Dict[str, Any] = None) -> None:
        """订阅事件类型"""
        if not (isclass(event_type) and issubclass(event_type, Event)):
            raise TypeError(f"event_type must be a subclass of Event, got {event_type}")
        
        subscription = {
            'handler': handler,
            'filter': metadata_filter or {},
            'filter_func': self._compile_filter(metadata_filter) if metadata_filter else None
        }
        
        self._handlers[event_type].append(subscription)
        
        filter_desc = ""
        if metadata_filter:
            filter_desc = f" (filter: {metadata_filter})"
        print(f"📡 订阅事件: {event_type.__name__} -> {handler.__class__.__name__}{filter_desc}")
    
    def _compile_filter(self, metadata_filter: Dict[str, Any]):
        """编译元数据过滤器为快速匹配函数"""
        def filter_func(event_metadata: Dict[str, Any]) -> bool:
            for key, expected_value in metadata_filter.items():
                actual_value = event_metadata.get(key)
                
                # 支持callable过滤器
                if callable(expected_value):
                    if not expected_value(actual_value):
                        return False
                # 支持列表匹配（OR逻辑）
                elif isinstance(expected_value, list):
                    if actual_value not in expected_value:
                        return False
                # 精确匹配
                else:
                    if actual_value != expected_value:
                        return False
            return True
        return filter_func
    
    def unsubscribe(self, event_type: Type[Event], handler: IEventHandler) -> None:
        """取消订阅"""
        if not (isclass(event_type) and issubclass(event_type, Event)):
            raise TypeError(f"event_type must be a subclass of Event, got {event_type}")
        
        self._handlers[event_type] = [
            sub for sub in self._handlers[event_type] 
            if sub['handler'] != handler
        ]
        print(f"📡 取消订阅: {event_type.__name__} -> {handler.__class__.__name__}")
    
    async def publish(self, event: Event) -> None:
        """异步发布事件 - 基于类型路由"""
        # 更新统计
        self._stats['total_events'] += 1
        event_type_key = event.__class__.__name__
        self._stats['events_by_type'][event_type_key] += 1
        
        # 记录事件历史
        self._event_history.append(event)
        
        tasks = []
        
        # 类型订阅路由：匹配事件类及其父类
        for event_class, subscriptions in self._handlers.items():
            if isinstance(event, event_class):  # 支持继承
                for subscription in subscriptions:
                    # 新事件没有metadata，暂时跳过filter_func
                    if subscription['filter_func'] is None:
                        handler = subscription['handler']
                        if handler.can_handle(event):
                            tasks.append(self._safe_handle(handler, event))
        
        # 并发执行匹配的处理器
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
    
    def publish_sync(self, event: Event) -> None:
        """同步发布事件"""
        asyncio.run(self.publish(event))
    
    
    async def _safe_handle(self, handler: IEventHandler, event: Event) -> None:
        """安全的事件处理 - 捕获异常"""
        try:
            await handler.handle(event)
        except Exception as e:
            self._stats['handler_errors'] += 1
            # 增强错误日志，包含事件类型信息
            if handler.__class__.__name__ in ['RiskManager', 'SimulatedExecutionEngine']:
                print(f"❌ 事件处理器 {handler.__class__.__name__} 处理 {event.__class__.__name__} 失败: {e}")
                print(f"   事件数据: {getattr(event, 'data', {})}")
                print(f"   事件属性: symbol={getattr(event, 'symbol', None)}")
            elif handler.__class__.__name__ == 'FactorEngine':
                # 打印详细的错误信息
                if not hasattr(self, '_factor_error_printed'):
                    import traceback
                    print(f"❌ 事件处理器 {handler.__class__.__name__} 处理失败: {e}")
                    print("   堆栈跟踪:")
                    traceback.print_exc()
                    self._factor_error_printed = True
                else:
                    print(f"❌ 事件处理器 {handler.__class__.__name__} 处理失败: {e}")
            else:
                print(f"❌ 事件处理器 {handler.__class__.__name__} 处理失败: {e}")
    
    def get_event_history(self, event_type: Type[Event] = None, 
                         last_n: int = None) -> List[Event]:
        """获取事件历史"""
        history = self._event_history
        
        if event_type:
            history = [e for e in history if isinstance(e, event_type)]
        
        if last_n:
            history = history[-last_n:]
            
        return history
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            'total_events': self._stats['total_events'],
            'events_by_type': dict(self._stats['events_by_type']),
            'handler_errors': self._stats['handler_errors'],
            'active_handlers': {
                event_type: len(handlers) 
                for event_type, handlers in self._handlers.items()
                if handlers
            },
            'history_size': len(self._event_history)
        }
    
    def clear_history(self) -> None:
        """清空事件历史"""
        self._event_history.clear()
        self._stats = {
            'total_events': 0, 
            'events_by_type': defaultdict(int),
            'handler_errors': 0
        }
        print("🧹 事件历史已清空")
    
    def get_handler_count(self, event_type: Type[Event] = None) -> int:
        """获取处理器数量"""
        if event_type:
            return len(self._handlers.get(event_type, []))
        return sum(len(handlers) for handlers in self._handlers.values())
    
    def list_event_types(self) -> List[str]:
        """列出所有事件类型"""
        return [cls.__name__ for cls in self._handlers.keys()]


# 全局事件总线实例
event_bus = EventBus()