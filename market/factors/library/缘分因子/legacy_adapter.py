#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
旧因子适配器 - 让函数式因子可以在新系统中使用

此适配器将旧的pandas函数式因子包装成新的类因子接口
允许在不重写所有因子的情况下使用这些因子
"""

from typing import Optional, Dict, Any, Callable
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class LegacyFactorAdapter(BaseFactor):
    """
    旧因子适配器

    将函数式因子(def signal)适配为类因子接口
    使用滑动窗口累积数据，定期调用原函数计算因子值
    """

    def __init__(
        self,
        name: str,
        signal_function: Callable,
        period: int = 14,
        window_size: int = 200,
        update_interval: int = 1,
        **params
    ):
        """
        初始化适配器

        Args:
            name: 因子名称
            signal_function: 原始的signal函数
            period: 因子计算周期（传给signal函数的n参数）
            window_size: 数据窗口大小（保留多少条K线数据）
            update_interval: 更新间隔（每N个事件重新计算一次）
            **params: 其他参数
        """
        super().__init__(name, period=period, **params)
        self.signal_function = signal_function
        self.period = period
        self.window_size = window_size
        self.update_interval = update_interval

        # 为每个symbol维护数据窗口
        self._data_windows: Dict[str, deque] = {}
        self._update_counters: Dict[str, int] = {}
        self._last_values: Dict[str, float] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        适配器计算方法

        1. 累积K线数据到窗口
        2. 每update_interval个事件，将窗口数据转换为DataFrame
        3. 调用原signal函数计算
        4. 返回最新的因子值
        """
        # 初始化
        if symbol not in self._data_windows:
            self._data_windows[symbol] = deque(maxlen=self.window_size)
            self._update_counters[symbol] = 0
            self._last_values[symbol] = None

        # 构建K线数据点（不使用pandas，使用dict）
        kline_data = {
            'timestamp': getattr(market_data, 'timestamp', None),
            'open': getattr(market_data, 'open', market_data.close),
            'high': getattr(market_data, 'high', market_data.close),
            'low': getattr(market_data, 'low', market_data.close),
            'close': market_data.close,
            'volume': getattr(market_data, 'volume', 0),
        }

        # 添加到窗口
        self._data_windows[symbol].append(kline_data)

        # 检查是否需要更新计算
        self._update_counters[symbol] += 1

        # 数据不足
        if len(self._data_windows[symbol]) < self.period:
            return None

        # 达到更新间隔或首次计算
        if (self._update_counters[symbol] >= self.update_interval or
            self._last_values[symbol] is None):

            try:
                # 将窗口数据转换为简单数据结构（不用pandas）
                # 创建自定义DataFrame模拟对象
                df_data = self._create_dataframe_simulator(symbol)

                # 调用原signal函数
                factor_name = f"{self.name}_{self.period}"
                result = self.signal_function(df_data, self.period, 0, factor_name)

                # 提取最新因子值
                if hasattr(result, 'iloc'):
                    # 如果返回的是pandas DataFrame
                    latest_value = result[factor_name].iloc[-1]
                elif isinstance(result, dict) and factor_name in result:
                    # 如果返回dict且包含因子值列表
                    latest_value = result[factor_name][-1]
                else:
                    # 假设result是处理后的df_data
                    latest_value = result[factor_name][-1]

                # 检查是否为有效数字
                if latest_value is not None and not (
                    isinstance(latest_value, float) and (
                        latest_value != latest_value or  # NaN
                        latest_value == float('inf') or
                        latest_value == float('-inf')
                    )
                ):
                    self._last_values[symbol] = float(latest_value)
                    self._update_counters[symbol] = 0

            except Exception as e:
                print(f"[LegacyAdapter] {self.name} 计算失败: {e}")
                # 保持上一个值
                pass

        return self._last_values[symbol]

    def _create_dataframe_simulator(self, symbol: str) -> 'DataFrameSimulator':
        """
        创建DataFrame模拟器

        不使用pandas，而是创建一个兼容的数据结构
        """
        return DataFrameSimulator(self._data_windows[symbol])


class DataFrameSimulator:
    """
    DataFrame模拟器 - 提供类似pandas的接口但不依赖pandas

    用于欺骗旧因子函数，让它们以为接收到的是pandas DataFrame
    """

    def __init__(self, data_window: deque):
        """
        Args:
            data_window: deque of dicts, 每个dict包含 {timestamp, open, high, low, close, volume}
        """
        # 将deque转换为列表以支持索引
        self.data = list(data_window)
        self.length = len(self.data)

        # 预计算列数据（模拟pandas的列访问）
        self._columns_cache = {}

    def __getitem__(self, key):
        """模拟 df['column'] 访问"""
        if isinstance(key, str):
            # 返回列数据（模拟Series）
            return self._get_column(key)
        elif isinstance(key, list):
            # 返回多列（返回新的模拟器）
            return self
        else:
            return None

    def _get_column(self, column_name: str) -> 'SeriesSimulator':
        """获取列数据"""
        if column_name not in self._columns_cache:
            values = [row.get(column_name) for row in self.data]
            self._columns_cache[column_name] = SeriesSimulator(values, column_name)
        return self._columns_cache[column_name]

    def __setitem__(self, key, value):
        """模拟 df['column'] = value 赋值"""
        # 为新列创建缓存
        if isinstance(value, (list, SeriesSimulator)):
            self._columns_cache[key] = SeriesSimulator(value if isinstance(value, list) else value.values, key)
        else:
            # 标量值，广播到所有行
            self._columns_cache[key] = SeriesSimulator([value] * self.length, key)

    def __delitem__(self, key):
        """模拟 del df['column']"""
        if key in self._columns_cache:
            del self._columns_cache[key]

    def __len__(self):
        return self.length

    @property
    def columns(self):
        """返回列名列表"""
        base_cols = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
        return base_cols + list(self._columns_cache.keys())

    @property
    def iloc(self):
        """模拟iloc访问"""
        return IlocAccessor(self)

    def copy(self):
        """创建副本"""
        new_sim = DataFrameSimulator(deque(self.data))
        new_sim._columns_cache = dict(self._columns_cache)
        return new_sim


class SeriesSimulator:
    """Series模拟器 - 提供类似pandas Series的接口"""

    def __init__(self, values: list, name: str = None):
        self.values = values
        self.name = name
        self.length = len(values)

    def __getitem__(self, index):
        """支持索引访问"""
        if isinstance(index, int):
            return self.values[index] if -self.length <= index < self.length else None
        elif isinstance(index, slice):
            return SeriesSimulator(self.values[index], self.name)
        else:
            # 布尔索引等
            return self

    def __len__(self):
        return self.length

    def shift(self, periods: int = 1):
        """模拟shift操作"""
        if periods == 0:
            return SeriesSimulator(self.values[:], self.name)

        if periods > 0:
            # 向下移动
            shifted = [None] * periods + self.values[:-periods]
        else:
            # 向上移动
            shifted = self.values[-periods:] + [None] * (-periods)

        return SeriesSimulator(shifted, self.name)

    def diff(self, periods: int = 1):
        """模拟diff操作"""
        result = [None] * periods
        for i in range(periods, self.length):
            curr = self.values[i]
            prev = self.values[i - periods]
            if curr is not None and prev is not None:
                result.append(curr - prev)
            else:
                result.append(None)
        return SeriesSimulator(result, self.name)

    def rolling(self, window: int, min_periods: int = 1):
        """模拟rolling操作"""
        return RollingSimulator(self.values, window, min_periods)

    def ewm(self, span: int, adjust: bool = True):
        """模拟ewm操作"""
        return EWMSimulator(self.values, span, adjust)

    @property
    def iloc(self):
        """支持iloc访问"""
        return self

    def __add__(self, other):
        """加法"""
        return self._binary_op(other, lambda a, b: a + b)

    def __sub__(self, other):
        """减法"""
        return self._binary_op(other, lambda a, b: a - b)

    def __mul__(self, other):
        """乘法"""
        return self._binary_op(other, lambda a, b: a * b)

    def __truediv__(self, other):
        """除法"""
        return self._binary_op(other, lambda a, b: a / b if b != 0 else None)

    def _binary_op(self, other, op):
        """二元操作"""
        if isinstance(other, SeriesSimulator):
            result = [op(a, b) if a is not None and b is not None else None
                     for a, b in zip(self.values, other.values)]
        else:
            result = [op(a, other) if a is not None else None for a in self.values]
        return SeriesSimulator(result, self.name)


class RollingSimulator:
    """Rolling操作模拟器"""

    def __init__(self, values: list, window: int, min_periods: int = 1):
        self.values = values
        self.window = window
        self.min_periods = min_periods

    def sum(self):
        """滚动求和"""
        result = []
        for i in range(len(self.values)):
            start = max(0, i - self.window + 1)
            window_values = [v for v in self.values[start:i+1] if v is not None]
            if len(window_values) >= self.min_periods:
                result.append(sum(window_values))
            else:
                result.append(None)
        return SeriesSimulator(result)

    def mean(self):
        """滚动平均"""
        result = []
        for i in range(len(self.values)):
            start = max(0, i - self.window + 1)
            window_values = [v for v in self.values[start:i+1] if v is not None]
            if len(window_values) >= self.min_periods:
                result.append(sum(window_values) / len(window_values))
            else:
                result.append(None)
        return SeriesSimulator(result)


class EWMSimulator:
    """指数加权移动平均模拟器"""

    def __init__(self, values: list, span: int, adjust: bool = True):
        self.values = values
        self.span = span
        self.adjust = adjust
        self.alpha = 2.0 / (span + 1)

    def mean(self):
        """计算EMA"""
        result = []
        ema = None

        for value in self.values:
            if value is None:
                result.append(None)
                continue

            if ema is None:
                ema = value
            else:
                ema = self.alpha * value + (1 - self.alpha) * ema

            result.append(ema)

        return SeriesSimulator(result)


class IlocAccessor:
    """iloc访问器"""

    def __init__(self, df_sim):
        self.df_sim = df_sim

    def __getitem__(self, index):
        """支持iloc[index]"""
        if isinstance(index, int):
            return self.df_sim.data[index]
        elif isinstance(index, slice):
            return DataFrameSimulator(deque(self.df_sim.data[index]))
        else:
            return None


def create_legacy_factor(factor_name: str, period: int = 14, **kwargs) -> LegacyFactorAdapter:
    """
    创建旧因子适配器的便捷函数

    Args:
        factor_name: 因子名称（如 'Rsi', 'Macd', 'Adx'）
        period: 计算周期
        **kwargs: 其他参数

    Returns:
        LegacyFactorAdapter实例

    Example:
        >>> rsi_factor = create_legacy_factor('Rsi', period=14)
        >>> macd_factor = create_legacy_factor('Macd', period=20)
    """
    # 动态导入因子模块
    try:
        module = __import__(f'market.factors.library.缘分因子.{factor_name}',
                           fromlist=['signal'])
        signal_func = module.signal

        return LegacyFactorAdapter(
            name=factor_name,
            signal_function=signal_func,
            period=period,
            **kwargs
        )
    except ImportError as e:
        raise ImportError(f"无法导入因子 {factor_name}: {e}")


# 使用示例
if __name__ == '__main__':
    print("旧因子适配器示例:")
    print("="  * 50)
    print()
    print("# 方法1: 直接创建适配器")
    print("from market.factors.library.缘分因子.Rsi import signal as rsi_signal")
    print("rsi_factor = LegacyFactorAdapter('RSI', rsi_signal, period=14)")
    print()
    print("# 方法2: 使用便捷函数")
    print("rsi_factor = create_legacy_factor('Rsi', period=14)")
    print()
    print("# 使用")
    print("value = rsi_factor.calculate(symbol='BTCUSDT', market_data=kline_event)")
