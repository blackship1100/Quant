#!/usr/bin/env python3
"""
策略基础实现类 - 事件驱动策略基类
"""

from typing import Dict, Any, Optional
from events import FactorUpdateEvent, SignalEvent
from .interfaces import IStrategy


class BaseStrategy(IStrategy):
    """
    事件驱动策略基础实现类
    
    提供通用功能：
    1. 因子数据缓存和管理
    2. 事件处理框架  
    3. 信号生成辅助方法
    4. 状态管理
    """
    
    def __init__(self, name: str):
        self._name = name
        self.is_initialized = False
        
        # 因子数据缓存 - 按股票和因子类型组织
        self._factor_cache: Dict[str, Dict[str, float]] = {}  # {symbol: {factor_type: value}}
        
        # 状态管理
        self._last_signals: Dict[str, SignalEvent] = {}  # 最后发出的信号
        
    @property
    def name(self) -> str:
        return self._name
    
    def initialize(self) -> None:
        """策略初始化 - 子类可重写"""
        self.is_initialized = True
        print(f"🎯 策略初始化: {self.name}")
    
    def on_factor_update(self, event: FactorUpdateEvent) -> Optional[SignalEvent]:
        """
        处理因子更新事件 - 基类提供缓存更新，子类实现具体逻辑
        """
        # 更新因子缓存
        symbol = event.symbol
        factor_type = event.factor_type  # 使用factor_type而不是factor_name
        value = event.value
        
        if symbol not in self._factor_cache:
            self._factor_cache[symbol] = {}
        
        self._factor_cache[symbol][factor_type] = value
        
        # Debug: 打印因子缓存更新（暂时关闭）
        # if not hasattr(self, '_debug_count'):
        #     self._debug_count = 0
        # self._debug_count += 1
        # if self._debug_count <= 10:  # 只打印前10次
        #     print(f"📊 [策略{self.name}] 更新因子缓存: symbol={symbol}, factor_type={factor_type}, value={value:.2f}, cache={self._factor_cache[symbol]}")
        
        # 调用子类的具体处理逻辑
        return self._on_factor_update(event)
    
    def _on_factor_update(self, event: FactorUpdateEvent) -> Optional[SignalEvent]:
        """
        子类需要实现的具体因子处理逻辑
        
        Args:
            event: 因子更新事件
            
        Returns:
            如果触发信号生成，返回StrategySignalEvent；否则返回None
        """
        raise NotImplementedError("子类必须实现 _on_factor_update 方法")
    
    def get_current_factors(self, symbol: str) -> Dict[str, float]:
        """获取指定股票的当前所有因子值"""
        return self._factor_cache.get(symbol, {}).copy()
    
    def get_factor_value(self, symbol: str, factor_type: str) -> Optional[float]:
        """获取指定因子的当前值"""
        return self._factor_cache.get(symbol, {}).get(factor_type)
    
    def has_sufficient_data(self, symbol: str) -> bool:
        """
        检查是否有足够的因子数据进行决策
        
        默认实现：检查所需的因子类型是否都有值
        子类可以重写以实现更复杂的逻辑
        """
        required_factors = self.get_required_factors()
        current_factors = self._factor_cache.get(symbol, {})
        
        for factor_type in required_factors.keys():
            if factor_type not in current_factors:
                return False
        
        return True
    
    def create_signal(self, symbol: str, direction: str, strength: float = 1.0, 
                     reason: str = "", timestamp: int = None) -> SignalEvent:
        """
        创建交易信号的辅助方法
        
        Args:
            symbol: 股票代码
            direction: 信号方向 ('long', 'short', 'close_long', 'close_short')
            strength: 信号强度 (0.0-1.0)
            reason: 信号原因
            timestamp: 时间戳
            
        Returns:
            创建的信号事件
        """
        signal = SignalEvent(
            strategy_id=self.name,
            symbol=symbol,
            direction=direction,
            strength=strength,
            timestamp=timestamp
        )
        # TODO: 可以考虑将reason存储在别的地方
        
        # 缓存最后的信号
        self._last_signals[symbol] = signal
        
        return signal
    
    def get_last_signal(self, symbol: str) -> Optional[SignalEvent]:
        """获取指定股票的最后信号"""
        return self._last_signals.get(symbol)
    
    def should_avoid_duplicate_signal(self, symbol: str, direction: str) -> bool:
        """
        检查是否应该避免重复信号
        
        Args:
            symbol: 股票代码
            direction: 信号方向
            
        Returns:
            True表示应该避免（已有相同方向的信号）
        """
        last_signal = self.get_last_signal(symbol)
        if last_signal and last_signal.direction == direction:
            return True
        return False
    
    def reset(self, symbol: str = None) -> None:
        """
        重置策略状态
        
        Args:
            symbol: 指定股票，None表示重置所有
        """
        if symbol:
            self._factor_cache.pop(symbol, None)
            self._last_signals.pop(symbol, None)
        else:
            self._factor_cache.clear()
            self._last_signals.clear()
    
    def get_required_factors(self) -> Dict[str, Dict[str, Any]]:
        """
        子类必须实现：声明需要的因子类型
        """
        raise NotImplementedError("子类必须实现 get_required_factors 方法")
    
    def clear_states(self) -> None:
        """清理策略状态，释放内存"""
        factor_cache_count = sum(len(factors) for factors in self._factor_cache.values())
        signals_count = len(self._last_signals)

        # 清理因子缓存
        self._factor_cache.clear()

        # 清理信号缓存
        self._last_signals.clear()

        # 如果子类有特定的状态字典，也清理掉
        for attr_name in dir(self):
            if (attr_name.endswith('_states') or attr_name.endswith('_history') or
                attr_name.endswith('_cache')) and hasattr(self, attr_name):
                attr = getattr(self, attr_name)
                if isinstance(attr, (dict, list)) and attr_name not in ['_factor_cache', '_last_signals']:
                    cleared = len(attr)
                    if hasattr(attr, 'clear'):
                        attr.clear()
                        print(f"🧹 {self.__class__.__name__} 清理了 {attr_name}: {cleared}个项目")

        print(f"🧹 {self.__class__.__name__} 基础状态已清理：{factor_cache_count}个因子缓存，{signals_count}个信号")

    def get_memory_usage(self) -> dict:
        """获取内存使用情况"""
        total_factor_cache = sum(len(factors) for factors in self._factor_cache.values())
        states_count = 0

        # 统计所有状态容器
        for attr_name in dir(self):
            if (attr_name.endswith('_states') or attr_name.endswith('_history') or
                attr_name.endswith('_cache')) and hasattr(self, attr_name):
                attr = getattr(self, attr_name)
                if isinstance(attr, (dict, list)):
                    states_count += len(attr)

        return {
            'strategy_name': self.name,
            'symbols_count': len(self._factor_cache),
            'factor_cache_entries': total_factor_cache,
            'signal_cache_count': len(self._last_signals),
            'state_objects': states_count,
            'estimated_memory_kb': (total_factor_cache * 32 + states_count * 64) / 1024
        }

    def __str__(self) -> str:
        return f"{self.__class__.__name__}({self.name})"