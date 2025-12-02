#!/usr/bin/env python3
"""
因子引擎实现 - 管理所有因子的计算和事件处理
"""

from typing import Dict, Optional, List, Any
import concurrent.futures
import asyncio
from events import event_bus, KlineEvent, FactorUpdateEvent
from .interfaces import IFactor, IFactorEngine


class FactorEngine(IFactorEngine):
    """
    因子引擎具体实现
    
    职责：
    1. 管理因子注册
    2. 监听市场数据事件
    3. 触发因子计算  
    4. 发布因子更新事件
    """
    
    def __init__(self, max_workers: int = 4):
        self._factors: Dict[str, IFactor] = {}
        self._factor_values: Dict[str, Dict[str, float]] = {}  # {factor_name: {symbol: value}}
        self._factor_resolutions: Dict[str, str] = {}  # {factor_name: resolution}
        self._subscribed_events = set()  # 已订阅的事件类型
        
        # 🚀 性能优化：按分辨率预分组因子，避免每次事件都过滤
        self._factors_by_resolution: Dict[str, Dict[str, IFactor]] = {}  # {resolution: {factor_name: factor}}
        
        # FactorEvent对象池优化
        self._factor_event_pool = []  # FactorEvent对象池
        self._pool_size = 1000  # 对象池大小
        
        # 线程池用于并行因子计算
        self._thread_pool = concurrent.futures.ThreadPoolExecutor(max_workers=max_workers)
        self._enable_parallel = False  # 默认关闭，因子数量多时启用
        
        print(f"📊 因子引擎初始化完成 (最大工作线程: {max_workers})")
        
        # 预填充对象池
        self._init_event_pool()
    
    def _init_event_pool(self) -> None:
        """初始化FactorEvent对象池"""
        from events import FactorUpdateEvent
        for _ in range(self._pool_size):
            # 创建空的FactorUpdateEvent对象供复用
            event = FactorUpdateEvent(
                factor_name='',
                factor_type='technical',
                symbol='',
                value=0.0,
                timestamp=0
            )
            self._factor_event_pool.append(event)
    
    def _get_factor_event(self, factor_type: str, factor_name: str, symbol: str, value: float, timestamp: int) -> 'FactorUpdateEvent':
        """创建FactorUpdateEvent"""
        from events import FactorUpdateEvent
        # 获取旧值用于计算变化
        old_value = self._factor_values.get(factor_name, {}).get(symbol)
        event = FactorUpdateEvent(
            factor_name=factor_name,
            factor_type=factor_type,
            symbol=symbol,
            prev_value=old_value,
            value=value,
            timestamp=timestamp
        )
        return event
    
    def _return_factor_event(self, event) -> None:
        """将FactorEvent对象返回到池中"""
        if len(self._factor_event_pool) < self._pool_size:
            # 清理数据 - FactorUpdateEvent 没有 data 属性，暂时不使用对象池
            pass
    
    def register_factor(self, factor: IFactor, resolution: str) -> None:
        """注册因子 - 必须指定分辨率"""
        self._factors[factor.name] = factor
        self._factor_values[factor.name] = {}
        self._factor_resolutions[factor.name] = resolution
        
        # 🚀 性能优化：将因子按分辨率分组，实现O(1)查找
        if resolution not in self._factors_by_resolution:
            self._factors_by_resolution[resolution] = {}
            # 首次注册该分辨率时，订阅对应的事件
            from events import KlineEvent
            event_bus.subscribe(
                event_type=KlineEvent,
                handler=self
            )
            print(f"📡 订阅事件: KlineEvent -> FactorEngine (resolution: {resolution})")
        
        self._factors_by_resolution[resolution][factor.name] = factor
    
    def get_factor_value(self, factor_name: str, symbol: str) -> Optional[float]:
        """获取因子的当前值"""
        return self._factor_values.get(factor_name, {}).get(symbol)
    
    def get_registered_factors(self, resolution: str = None) -> Dict[str, IFactor]:
        """获取注册的因子列表"""
        if resolution:
            return self._factors_by_resolution.get(resolution, {})
        return self._factors.copy()
    
    def unregister_factor(self, factor_name: str) -> None:
        """注销因子"""
        if factor_name in self._factors:
            factor = self._factors[factor_name]
            resolution = self._factor_resolutions[factor_name]
            
            # 从主字典删除
            del self._factors[factor_name]
            del self._factor_values[factor_name]
            del self._factor_resolutions[factor_name]
            
            # 从分辨率字典删除
            if resolution in self._factors_by_resolution:
                if factor_name in self._factors_by_resolution[resolution]:
                    del self._factors_by_resolution[resolution][factor_name]
                    
                # 如果该分辨率下没有因子了，删除空字典
                if not self._factors_by_resolution[resolution]:
                    del self._factors_by_resolution[resolution]
            
            print(f"📊 注销因子: {factor_name}")
    
    def get_all_factors(self, symbol: str) -> Dict[str, float]:
        """获取某股票的所有因子值"""
        result = {}
        for factor_name, symbol_values in self._factor_values.items():
            if symbol in symbol_values:
                result[factor_name] = symbol_values[symbol]
        return result
    
    def can_handle(self, event) -> bool:
        """检查是否能处理该事件"""
        from events import KlineEvent
        # 检查是否是KlineEvent并且resolution匹配
        if not isinstance(event, KlineEvent):
            return False
        # 检查resolution是否匹配
        if hasattr(event, 'resolution'):
            # 如果没有注册该resolution的因子，则不处理
            if event.resolution not in self._factors_by_resolution:
                return False
        return True
    
    async def handle(self, event: KlineEvent) -> None:
        """处理市场数据事件"""
        # EventBus已经根据元数据过滤，这里直接处理
        if not self.can_handle(event):
            return
            
        # 直接处理事件
        await self._handle_single_event(event)
    
    async def _handle_single_event(self, event: KlineEvent) -> None:
        """处理单个事件"""
        # 从事件属性中获取分辨率信息
        event_resolution = getattr(event, 'resolution', None)
        if not event_resolution:
            return  # 没有分辨率信息，跳过
            
        symbol = event.symbol
        
        # 🚀 性能优化：O(1)查找匹配分辨率的因子
        matching_factors = self._factors_by_resolution.get(event_resolution, {})
        
        if not matching_factors:
            return  # 没有匹配的因子
        
        if self._enable_parallel and len(matching_factors) > 3:
            # 并行计算匹配的因子
            await self._calculate_factors_parallel(symbol, event, matching_factors)
        else:
            # 串行计算匹配的因子
            await self._calculate_factors_sequential(symbol, event, matching_factors)
    
    async def _calculate_factors_sequential(self, symbol: str, event: KlineEvent, factors: Dict[str, IFactor] = None) -> None:
        """串行计算因子"""
        factors_to_calc = factors or self._factors
        for factor_name, factor in factors_to_calc.items():
            value = factor.calculate(symbol, event)
            
            if value is not None:
                # 更新因子值缓存
                self._factor_values[factor_name][symbol] = value
                
                # 推断因子类型（从因子名称中提取，如 rsi_14 -> rsi）
                factor_type = factor_name.split('_')[0] if '_' in factor_name else factor_name
                
                # 🚀 使用对象池获取FactorValueUpdateEvent对象
                factor_event = self._get_factor_event(
                    factor_type=factor_type,
                    factor_name=factor_name,
                    symbol=symbol,
                    value=value,
                    timestamp=event.timestamp
                )
                await event_bus.publish(factor_event)
                
                # 发布后返回到对象池
                self._return_factor_event(factor_event)
            else:
                # 调试：记录因子计算返回None的情况
                if hasattr(self, '_factor_debug_count'):
                    self._factor_debug_count += 1
                else:
                    self._factor_debug_count = 1
                    
                if self._factor_debug_count <= 3:  # 只打印前几次
                    print(f"🔍 [因子引擎] {factor_name} 返回 None (symbol={symbol}) - 可能在预热期")
    
    async def _calculate_factors_parallel(self, symbol: str, event: KlineEvent, factors: Dict[str, IFactor] = None) -> None:
        """并行计算因子 - 每个因子计算完立即发布，不等待其他因子"""
        factors_to_calc = factors or self._factors
        loop = asyncio.get_event_loop()
        
        # 创建因子计算和发布任务
        async def calculate_and_publish_factor(factor_name: str, factor):
            """计算单个因子并立即发布事件"""
            try:
                # 在线程池中计算因子
                value = await loop.run_in_executor(
                    self._thread_pool,
                    factor.calculate,
                    symbol,
                    event
                )
                
                if value is not None:
                    # 更新因子值缓存
                    self._factor_values[factor_name][symbol] = value
                    
                    # 推断因子类型（从因子名称中提取，如 rsi_14 -> rsi）
                    factor_type = factor_name.split('_')[0] if '_' in factor_name else factor_name
                    
                    # 🚀 使用对象池获取FactorEvent对象
                    factor_event = self._get_factor_event(
                        factor_type=factor_type,
                        factor_name=factor_name,
                        symbol=symbol,
                        value=value,
                        timestamp=event.timestamp
                    )
                    await event_bus.publish(factor_event)
                    
                    # 发布后返回到对象池
                    self._return_factor_event(factor_event)
            except Exception as e:
                print(f"❌ 因子计算失败 {factor_name}({symbol}): {e}")
        
        # 为每个因子创建独立的并发任务，不等待完成
        for factor_name, factor in factors_to_calc.items():
            asyncio.create_task(calculate_and_publish_factor(factor_name, factor))
    
    def reset_all(self) -> None:
        """重置所有因子状态"""
        for factor in self._factors.values():
            factor.reset()
        self._factor_values.clear()
        print("🔄 因子引擎状态已重置")

    def clear_all_states(self) -> None:
        """清理所有因子状态，释放内存"""
        total_cleared = 0

        # 清理每个因子的状态
        for factor_name, factor in self._factors.items():
            if hasattr(factor, 'clear_states'):
                factor.clear_states()
            elif hasattr(factor, 'reset'):
                factor.reset()
                print(f"🧹 {factor_name} 已重置（无clear_states方法）")
            total_cleared += 1

        # 清理因子值缓存
        values_cleared = len(self._factor_values)
        self._factor_values.clear()

        # 清理事件池（如果有）
        if hasattr(self, '_factor_event_pool'):
            pool_cleared = len(self._factor_event_pool)
            self._factor_event_pool.clear()
            print(f"🧹 因子事件池已清理：{pool_cleared}个事件")

        print(f"🧹 因子引擎已清理：{total_cleared}个因子，{values_cleared}个缓存值")

    def get_memory_usage(self) -> dict:
        """获取内存使用情况"""
        factor_memory = {}
        total_memory = 0

        for factor_name, factor in self._factors.items():
            if hasattr(factor, 'get_memory_usage'):
                usage = factor.get_memory_usage()
                factor_memory[factor_name] = usage
                total_memory += usage.get('estimated_memory_kb', 0)

        return {
            'registered_factors': len(self._factors),
            'cached_values': len(self._factor_values),
            'factor_details': factor_memory,
            'total_estimated_memory_kb': total_memory
        }


# 全局因子引擎实例
factor_engine = FactorEngine()