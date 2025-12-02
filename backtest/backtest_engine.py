#!/usr/bin/env python3
"""
事件驱动回测引擎 - 正确实现

核心设计：
1. 所有事件统一在队列中按时间戳排序
2. 处理事件时测量实际耗时，产生的新事件时间戳 = 当前时间 + 实际耗时
3. 形成自然的事件链和延迟
"""

import asyncio
import heapq
import time
import polars as pl
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from collections import defaultdict
from datetime import datetime

from .interfaces import IBacktestEngine
from events.base import Event
from events import KlineEvent
from events.trading import SignalEvent, OrderEvent, FillEvent
from events import OrderApprovedEvent, OrderRejectedEvent
from events import event_bus


@dataclass
class ScheduledEvent:
    """调度事件"""
    timestamp: float  # 逻辑时间戳（毫秒）
    event: Event
    source: str = ""
    event_id: int = 0
    parent_id: Optional[int] = None  # 父事件ID，用于追踪事件链
    
    def __lt__(self, other):
        # 时间戳相同时，按event_id排序保证稳定性
        if self.timestamp == other.timestamp:
            return self.event_id < other.event_id
        return self.timestamp < other.timestamp


class EventInterceptor:
    """
    事件拦截器 - 捕获系统产生的新事件并加入队列
    
    这是关键组件：拦截所有事件，测量处理时间，将新事件加入队列
    """
    
    def __init__(self, event_queue):
        self.event_queue = event_queue
        self.processing_stack = []  # 处理栈，记录当前处理的事件
        self.original_publish = None
        
    def start_processing(self, event: ScheduledEvent):
        """开始处理事件"""
        self.processing_stack.append({
            'event': event,
            'start_time': time.time(),
            'start_logical_time': event.timestamp
        })
        
    def end_processing(self):
        """结束处理事件"""
        if not self.processing_stack:
            return
            
        context = self.processing_stack.pop()
        processing_time = (time.time() - context['start_time']) * 1000  # 毫秒
        
        # 记录处理时间
        self.event_queue.record_processing_time(
            context['event'].source,
            processing_time
        )
        
        return processing_time
        
    def intercept_new_event(self, event: Event) -> float:
        """
        拦截新产生的事件
        
        Returns:
            新事件的逻辑时间戳
        """
        if not self.processing_stack:
            # 不在处理上下文中，使用当前逻辑时间
            return self.event_queue.current_time
            
        context = self.processing_stack[-1]
        # 计算已经过去的时间
        elapsed = (time.time() - context['start_time']) * 1000
        # 新事件的时间戳 = 父事件时间 + 已处理时间
        new_timestamp = context['start_logical_time'] + elapsed
        
        # 将新事件加入队列
        source = f"{context['event'].source}→{type(event).__name__}"
        self.event_queue.schedule_event(
            event, 
            new_timestamp, 
            source,
            parent_id=context['event'].event_id
        )
        
        return new_timestamp


class BacktestEngine(IBacktestEngine):
    """
    事件驱动回测引擎
    
    正确的实现：
    1. 预加载所有MarketData事件
    2. 拦截系统产生的新事件（Signal, Order等）
    3. 基于实际处理时间调度新事件
    4. 形成完整的事件链
    """
    
    def __init__(self):
        self.event_queue: List[ScheduledEvent] = []
        self.current_time: float = 0
        self.event_counter: int = 0

        # 事件拦截器
        self.interceptor = EventInterceptor(self)

        # 市场状态（每个时间点的快照）
        self.market_snapshots: Dict[float, Dict[str, Dict]] = {}

        # K线数据存储
        self.kline_data: Dict[str, List[Dict]] = {}

        # 统计
        self.stats = {
            'total_events': 0,
            'events_by_type': defaultdict(int),
            'processing_times': defaultdict(list),
            'event_chains': []  # 完整的事件链
        }

        # 状态
        self.is_initialized = False
        self.is_running = False

        # 原始的event_bus.publish方法
        self.original_publish = None
        
    def schedule_event(self, event: Event, timestamp: float, 
                      source: str = "", parent_id: Optional[int] = None):
        """调度事件"""
        scheduled_event = ScheduledEvent(
            timestamp=timestamp,
            event=event,
            source=source,
            event_id=self.event_counter,
            parent_id=parent_id
        )
        heapq.heappush(self.event_queue, scheduled_event)
        self.event_counter += 1
        return scheduled_event.event_id
        
    def record_processing_time(self, source: str, time_ms: float):
        """记录处理时间"""
        self.stats['processing_times'][source].append(time_ms)
        
    async def initialize(self, provider: Any, symbols: List[str],
                        start_time: str, end_time: str,
                        resolutions: List[str],
                        timezone: str = 'Asia/Shanghai') -> bool:
        """初始化回测"""
        print(f"🚀 初始化事件驱动回测引擎")
        print(f"   📅 时间: {start_time} ~ {end_time}")
        print(f"   📈 股票: {', '.join(symbols)}")
        print(f"   🔀 分辨率: {', '.join(resolutions)}")
        
        # 加载市场数据
        for resolution in resolutions:
            data = provider.get_data(
                symbols=symbols,
                start_time=start_time,
                end_time=end_time,
                resolution=resolution,
                timezone_str=timezone
            )
            
            if data is None or len(data) == 0:
                print(f"❌ {resolution} 数据为空")
                continue
                
            # 将数据转换为事件并加入队列
            self._load_market_events(data, resolution)
            
        if not self.event_queue:
            print("❌ 没有可用的事件数据")
            return False
            
        print(f"✅ 初始化完成: {len(self.event_queue)} 个市场数据事件")
        
        # 设置事件拦截
        self._setup_event_interception()
        
        self.is_initialized = True
        return True
        
    def _load_market_events(self, data: pl.DataFrame, resolution: str):
        """加载市场数据事件"""
        # 按时间分组
        grouped = data.group_by('timestamp').agg([
            pl.col('symbol'),
            pl.col('close'),
            pl.col('volume'),
            pl.col('open'),
            pl.col('high'),
            pl.col('low')
        ]).sort('timestamp')
        
        events_loaded = 0
        
        for row in grouped.iter_rows(named=True):
            timestamp = float(row['timestamp'])
            
            # 处理每个股票
            symbols = row['symbol'] if isinstance(row['symbol'], list) else [row['symbol']]
            closes = row['close'] if isinstance(row['close'], list) else [row['close']]
            volumes = row['volume'] if isinstance(row['volume'], list) else [row['volume']]
            opens = row['open'] if isinstance(row['open'], list) else [row['open']]
            highs = row['high'] if isinstance(row['high'], list) else [row['high']]
            lows = row['low'] if isinstance(row['low'], list) else [row['low']]
            
            for i in range(len(symbols)):
                event = KlineEvent(
                    symbol=symbols[i],
                    exchange='UNKNOWN',  # TODO: 从数据中获取
                    market='A',  # TODO: 从配置中获取
                    open=float(opens[i]),
                    high=float(highs[i]),
                    low=float(lows[i]),
                    close=float(closes[i]),
                    volume=int(volumes[i]),
                    resolution=resolution,
                    timestamp=int(timestamp)
                )

                # 调度事件
                self.schedule_event(event, timestamp, f"market_{resolution}")

                # 记录市场快照
                if timestamp not in self.market_snapshots:
                    self.market_snapshots[timestamp] = {}
                self.market_snapshots[timestamp][symbols[i]] = {
                    'price': float(closes[i]),
                    'volume': int(volumes[i])
                }

                # 保存K线数据
                if symbols[i] not in self.kline_data:
                    self.kline_data[symbols[i]] = []
                self.kline_data[symbols[i]].append({
                    'time': int(timestamp / 1000),  # 转换为秒级时间戳
                    'open': float(opens[i]),
                    'high': float(highs[i]),
                    'low': float(lows[i]),
                    'close': float(closes[i]),
                    'volume': int(volumes[i])
                })

                events_loaded += 1
                
        print(f"   📊 加载 {events_loaded} 个 {resolution} 事件")
        
    def _setup_event_interception(self):
        """设置事件拦截"""
        # 保存原始的publish方法
        self.original_publish = event_bus.publish
        
        # 创建拦截版本
        async def intercepted_publish(event: Event):
            """拦截的发布方法"""
            # 如果是KlineEvent，直接发布（已在队列中）
            from events import KlineEvent
            if isinstance(event, KlineEvent):
                return await self.original_publish(event)
                
            # 拦截所有其他事件（除了一些系统事件）
            from events import ErrorEvent
            from events.system import SystemEvent, PerformanceEvent
            from events.analysis import AnalysisEvent
            
            # 这些事件不需要拦截（系统监控、错误处理、分析等）
            if isinstance(event, (ErrorEvent, SystemEvent, PerformanceEvent, AnalysisEvent)):
                return await self.original_publish(event)
            
            # 修正事件的时间戳为当前逻辑时间
            # 如果事件没有正确的时间戳，使用当前逻辑时间
            if not hasattr(event, 'timestamp') or event.timestamp > self.current_time + 1000000:
                # 如果时间戳是未来时间（系统时间），替换为逻辑时间
                event.timestamp = int(self.current_time)
            
            # 其他所有事件都拦截并加入队列
            # 拦截新事件并获取其时间戳
            timestamp = self.interceptor.intercept_new_event(event)
            # 不立即发布，等轮到它的时间再发布
            return
            
        # 替换event_bus的publish方法
        event_bus.publish = intercepted_publish
        
    def _restore_event_bus(self):
        """恢复event_bus"""
        if self.original_publish:
            event_bus.publish = self.original_publish
            
    async def run(self, max_events: Optional[int] = None):
        """运行回测"""
        if not self.is_initialized:
            raise RuntimeError("引擎未初始化")
            
        self.is_running = True
        events_processed = 0
        start_time = time.time()
        
        print("\n" + "=" * 80)
        print("🔥 开始事件驱动回测")
        print("=" * 80)
        print(f"队列事件数: {len(self.event_queue)}")
        print("-" * 80)
        
        try:
            while self.event_queue and self.is_running:
                if max_events and events_processed >= max_events:
                    break
                    
                # 取出下一个事件
                scheduled_event = heapq.heappop(self.event_queue)
                
                # 更新当前时间
                self.current_time = scheduled_event.timestamp
                
                # 更新统计
                self.stats['total_events'] += 1
                self.stats['events_by_type'][type(scheduled_event.event).__name__] += 1
                
                # 开始处理
                self.interceptor.start_processing(scheduled_event)
                
                # 发布事件到事件总线
                await self.original_publish(scheduled_event.event)
                
                # 结束处理
                processing_time = self.interceptor.end_processing()
                
                events_processed += 1
                
                # 定期报告进度
                if events_processed % 1000 == 0:
                    self._report_progress(events_processed, start_time)
                    
        finally:
            # 恢复event_bus
            self._restore_event_bus()
            
        # 最终统计
        elapsed = time.time() - start_time
        print(f"\n✅ 回测完成")
        print(f"   ⏱️ 耗时: {elapsed:.2f}秒")
        print(f"   📊 处理事件: {events_processed}")
        print(f"   🚀 速率: {events_processed/elapsed:.1f} 事件/秒")
        
        self._show_statistics()
        self.is_running = False
        
    def _report_progress(self, events_processed: int, start_time: float):
        """报告进度"""
        dt = datetime.fromtimestamp(self.current_time / 1000)
        elapsed = time.time() - start_time
        rate = events_processed / elapsed if elapsed > 0 else 0
        
        print(f"⏰ {dt.strftime('%H:%M:%S')} | "
              f"已处理: {events_processed} | "
              f"队列: {len(self.event_queue)} | "
              f"速率: {rate:.1f}/秒")
              
    def _show_statistics(self):
        """显示统计信息"""
        print("\n📊 回测统计:")
        print("=" * 60)
        
        # 事件类型分布
        print("事件类型:")
        for event_type, count in self.stats['events_by_type'].items():
            print(f"  {event_type:<30} {count:>10}")
            
        # 处理时间统计
        print("\n组件处理延迟（毫秒）:")
        for source, times in self.stats['processing_times'].items():
            if times:
                avg_time = sum(times) / len(times)
                min_time = min(times)
                max_time = max(times)
                print(f"  {source:<30} 平均: {avg_time:>6.2f} | "
                      f"最小: {min_time:>6.2f} | 最大: {max_time:>6.2f}")
                      
    def get_kline_data(self) -> Dict[str, List[Dict]]:
        """获取K线数据"""
        return self.kline_data

    def stop(self):
        """停止回测"""
        self.is_running = False
        self._restore_event_bus()
        print("⏹️ 停止回测引擎")
        
    def get_market_state(self, symbol: str) -> Optional[Dict]:
        """获取当前市场状态"""
        # 找到不晚于当前时间的最新市场数据
        for timestamp in sorted(self.market_snapshots.keys(), reverse=True):
            if timestamp <= self.current_time:
                return self.market_snapshots[timestamp].get(symbol)
        return None
        
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            'total_events': self.stats['total_events'],
            'events_by_type': dict(self.stats['events_by_type']),
            'processing_times': dict(self.stats['processing_times']),
            'current_time': self.current_time,
            'queue_size': len(self.event_queue)
        }