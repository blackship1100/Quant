#!/usr/bin/env python3
"""
因子基础实现类 - 提供通用的因子计算框架
"""

from abc import abstractmethod
from typing import Dict, Any, Optional, List
from collections import deque
from events import KlineEvent
from .interfaces import IFactor


class BaseFactor(IFactor):
    """
    因子基础实现类
    
    🚨 重要要求：所有继承的因子都必须实现O(1)增量计算！
    
    增量计算原则：
    1. 每次_calculate()调用只能使用当前价格
    2. 维护自己的计算状态，不依赖历史价格数组
    3. 禁止使用talib等全量计算库
    4. 时间复杂度必须是O(1)，与历史数据量无关
    
    提供的通用功能：
    1. 参数管理  
    2. 历史数据窗口管理（仅用于初始化和验证）
    3. 状态管理接口
    4. 预热检查
    """
    
    def __init__(self, name: str, **params):
        self._name = name
        self.params = params
        
        # 状态管理
        self._history_windows: Dict[str, deque] = {}
        self._last_values: Dict[str, float] = {}
        self._is_warmed_up: Dict[str, bool] = {}
    
    @property
    def name(self) -> str:
        return self._name
    
    def calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        统一的计算入口
        """
        # 更新历史数据
        self._update_history(symbol, market_data)
        
        # 检查是否可以计算
        if not self.is_ready(symbol):
            return None
        
        # 调用具体的计算逻辑
        value = self._calculate(symbol, market_data)
        
        if value is not None:
            self._last_values[symbol] = value
        
        return value
    
    @abstractmethod  
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量因子计算 - 子类必须实现O(1)增量算法
        
        🚨 增量计算要求：
        1. 时间复杂度：必须是O(1)，不能依赖历史数据量
        2. 状态管理：维护自己的计算状态变量
        3. 只用当前数据：market_data.close等当前值
        4. 禁用全量计算：不能使用talib、pandas rolling等
        
        Args:
            symbol: 股票代码
            market_data: 当前市场数据（只能使用当前价格！）
            
        Returns:
            Optional[float]: 因子值，None表示数据不足
            
        实现示例:
            # ✅ 正确的增量计算
            current_price = market_data.close 
            state = self._get_state(symbol)
            return self._update_state_and_calculate(state, current_price)
            
            # ❌ 错误的全量计算  
            prices = self._get_history_prices(symbol)  # 违反增量原则！
            return talib.SMA(prices, period)           # 违反增量原则！
        """
        pass
    
    def is_ready(self, symbol: str) -> bool:
        """检查是否有足够数据"""
        return self._is_warmed_up.get(symbol, False)
    
    def reset(self, symbol: str = None) -> None:
        """重置状态"""
        if symbol:
            self._history_windows.pop(symbol, None)
            self._last_values.pop(symbol, None)
            self._is_warmed_up.pop(symbol, None)
        else:
            self._history_windows.clear()
            self._last_values.clear()
            self._is_warmed_up.clear()
    
    def get_required_history_length(self) -> int:
        """获取所需历史数据长度 - 子类可重写"""
        return self.params.get('period', 20)
    
    def _update_history(self, symbol: str, market_data: KlineEvent) -> None:
        """更新历史数据窗口"""
        if symbol not in self._history_windows:
            max_len = self.get_required_history_length() + 5  # 多保留一些数据
            self._history_windows[symbol] = deque(maxlen=max_len)
            self._is_warmed_up[symbol] = False
        
        # 添加数据点
        data_point = {
            'timestamp': market_data.timestamp,
            'price': market_data.close,
            'volume': market_data.volume,
            'open': getattr(market_data, 'open', None),
            'high': getattr(market_data, 'high', None), 
            'low': getattr(market_data, 'low', None)
        }
        
        self._history_windows[symbol].append(data_point)
        
        # 检查是否已预热
        required_len = self.get_required_history_length()
        if len(self._history_windows[symbol]) >= required_len:
            self._is_warmed_up[symbol] = True
    
    def _get_history_prices(self, symbol: str, count: int = None) -> List[float]:
        """获取历史价格序列"""
        if symbol not in self._history_windows:
            return []
        
        window = self._history_windows[symbol]
        prices = [point['price'] for point in window]
        
        if count:
            return prices[-count:]
        return prices
    
    def _get_last_price(self, symbol: str) -> Optional[float]:
        """获取最新价格"""
        if symbol not in self._history_windows or not self._history_windows[symbol]:
            return None
        return self._history_windows[symbol][-1]['price']
    
    def _get_last_value(self, symbol: str) -> Optional[float]:
        """获取上次计算结果"""
        return self._last_values.get(symbol)
    
    def clear_states(self) -> None:
        """清理因子状态，释放内存"""
        history_count = sum(len(window) for window in self._history_windows.values())
        symbols_count = len(self._last_values)

        # 清理历史窗口数据
        self._history_windows.clear()

        # 清理最后计算值
        self._last_values.clear()

        # 如果子类有特定的状态字典，也清理掉
        for attr_name in dir(self):
            if attr_name.endswith('_states') and hasattr(self, attr_name):
                attr = getattr(self, attr_name)
                if isinstance(attr, dict):
                    cleared = len(attr)
                    attr.clear()
                    print(f"🧹 {self.__class__.__name__} 清理了 {attr_name}: {cleared}个状态")

        print(f"🧹 {self.__class__.__name__} 基础状态已清理：{symbols_count}个股票，{history_count}个历史数据点")

    def get_memory_usage(self) -> dict:
        """获取内存使用情况"""
        total_history_points = sum(len(window) for window in self._history_windows.values())
        states_count = 0

        # 统计所有以_states结尾的字典
        for attr_name in dir(self):
            if attr_name.endswith('_states') and hasattr(self, attr_name):
                attr = getattr(self, attr_name)
                if isinstance(attr, dict):
                    states_count += len(attr)

        return {
            'factor_name': self.name,
            'symbols_count': len(self._last_values),
            'history_points': total_history_points,
            'state_objects': states_count,
            'estimated_memory_kb': (total_history_points * 64 + states_count * 128) / 1024
        }

    def __str__(self) -> str:
        return f"{self.__class__.__name__}({self.name})"