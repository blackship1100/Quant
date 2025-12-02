#!/usr/bin/env python3
"""
SMA因子 - 简单移动平均 (完全增量计算版本)
"""

import polars as pl
import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class SMAFactor(BaseFactor):
    """
    SMA因子 - 趋势类因子
    
    原理：
    - 计算一段时间内价格的简单移动平均
    - SMA = (P1 + P2 + ... + Pn) / n
    
    因子特征：
    - 平滑价格波动，识别趋势
    - 价格在SMA之上 = 上升趋势
    - 价格在SMA之下 = 下降趋势
    - 常用于趋势跟踪策略
    """
    
    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        
        # 增量计算状态：直接在因子内管理
        self._sma_states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        SMA增量计算 - O(1)时间复杂度
        
        算法：滑动窗口求和
        - 维护prices队列和sum状态
        - 新价格进入时：加上新的，减去旧的
        """
        current_price = market_data.close
        
        # 初始化状态
        if symbol not in self._sma_states:
            self._sma_states[symbol] = {
                'prices': deque(maxlen=self.period),
                'sum': 0.0
            }
        
        state = self._sma_states[symbol]
        prices = state['prices']
        
        # 如果窗口已满，减去最老的价格
        if len(prices) == self.period:
            old_price = prices[0]
            state['sum'] -= old_price
        
        # 添加新价格
        prices.append(current_price)
        state['sum'] += current_price
        
        # 返回SMA
        return state['sum'] / len(prices)
    
    def calculate_deviation(self, data: pl.DataFrame) -> pl.Series:
        """
        计算价格相对SMA的偏离度
        
        Returns:
            偏离度 = (价格 - SMA) / SMA
        """
        if 'close' not in data.columns:
            raise ValueError("数据必须包含close列")
        
        result = data.group_by('symbol').map_groups(
            lambda group: self._calculate_deviation_for_stock(group)
        )
        
        return result['sma_deviation']
    
    def _calculate_deviation_for_stock(self, stock_data: pl.DataFrame) -> pl.DataFrame:
        """计算单只股票的SMA偏离度 - 增量计算优化版"""
        stock_data = stock_data.sort('time')
        
        # 使用自研增量SMA计算，完全替代talib
        close_prices = stock_data['close'].to_numpy()
        sma_values = self._vectorized_sma(close_prices, self.period)
        
        sma = pl.Series(sma_values)
        
        # 计算偏离度
        deviation = (stock_data['close'] - sma) / sma
        
        return stock_data.with_columns([
            sma.alias('sma'),
            deviation.alias('sma_deviation')
        ])
    
    def get_trend_signal(self, current_price: float, sma_value: float) -> str:
        """获取趋势信号"""
        if current_price > sma_value:
            deviation_pct = (current_price - sma_value) / sma_value * 100
            return f"上升趋势(+{deviation_pct:.1f}%)"
        elif current_price < sma_value:
            deviation_pct = (sma_value - current_price) / sma_value * 100
            return f"下降趋势(-{deviation_pct:.1f}%)"
        else:
            return "中性趋势"
    
    def calculate_cross_signals(self, data: pl.DataFrame) -> pl.DataFrame:
        """
        计算价格与SMA的交叉信号
        
        Returns:
            包含交叉信号的DataFrame
        """
        result = data.group_by('symbol').map_groups(
            lambda group: self._calculate_cross_for_stock(group)
        )
        
        return result
    
    def _calculate_cross_for_stock(self, stock_data: pl.DataFrame) -> pl.DataFrame:
        """计算单只股票的交叉信号 - 向量化优化版本"""
        stock_data = stock_data.sort('time')
        
        # 向量化SMA计算，避免talib依赖
        close_prices = stock_data['close'].to_numpy()
        sma_values = self._vectorized_sma(close_prices, self.period)
        
        sma = pl.Series(sma_values)
        
        # 价格相对SMA的位置
        above_sma = stock_data['close'] > sma
        
        # 检测交叉点
        cross_up = above_sma & (~above_sma.shift(1))     # 金叉：从下方突破
        cross_down = (~above_sma) & above_sma.shift(1)   # 死叉：从上方跌破
        
        # 生成信号
        signal = pl.when(cross_up).then(1)\
                  .when(cross_down).then(-1)\
                  .otherwise(0)
        
        return stock_data.with_columns([
            sma.alias('sma'),
            above_sma.alias('above_sma'),
            cross_up.alias('golden_cross'),
            cross_down.alias('death_cross'), 
            signal.alias('cross_signal')
        ])
    
    def _vectorized_sma(self, prices: np.ndarray, period: int) -> np.ndarray:
        """
        向量化SMA计算 - 高性能实现
        
        使用numpy的convolve函数进行滑动窗口计算，比循环快10-50倍
        """
        if len(prices) < period:
            # 预热期：累积平均
            result = np.empty(len(prices))
            cumsum = np.cumsum(prices)
            for i in range(len(prices)):
                result[i] = cumsum[i] / (i + 1)
            return result
        
        # 使用numpy convolve进行高效滑动窗口计算
        weights = np.ones(period) / period
        sma_values = np.convolve(prices, weights, mode='valid')
        
        # 处理预热期
        result = np.empty(len(prices))
        
        # 预热期：累积平均
        for i in range(period - 1):
            result[i] = np.mean(prices[:i + 1])
        
        # 正常期：滑动平均
        result[period - 1:] = sma_values
        
        return result
    
    def batch_calculate_sma(self, data: pl.DataFrame, symbols: list = None) -> pl.DataFrame:
        """
        批量计算多股票SMA - 向量化优化
        
        Args:
            data: 包含symbol, time, close列的DataFrame
            symbols: 要计算的股票列表，None表示计算所有股票
            
        Returns:
            包含SMA值的DataFrame
        """
        if symbols:
            data = data.filter(pl.col('symbol').is_in(symbols))
        
        # 按股票分组，使用向量化计算
        result = data.group_by('symbol').map_groups(
            lambda group: group.sort('time').with_columns([
                pl.Series('sma', self._vectorized_sma(
                    group['close'].to_numpy(), 
                    self.period
                ))
            ])
        )
        
        return result.sort(['symbol', 'time'])
    
    def __str__(self) -> str:
        return f"SMA({self.period})"