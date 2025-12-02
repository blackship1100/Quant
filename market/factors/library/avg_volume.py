#!/usr/bin/env python3
"""
平均成交量因子 - Average Volume Factor
"""

import numpy as np
from typing import Optional, Dict, Any, Deque
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class AvgVolumeFactor(BaseFactor):
    """
    平均成交量因子 - 流动性类因子
    
    原理：
    - 计算过去N个周期的平均成交量
    - 可用于衡量股票流动性
    - 可用于检测异常成交量
    
    因子特征：
    - 范围：0 到 正无穷
    - 流动性指标：值越大流动性越好
    - 异常检测：当前成交量/平均成交量 > 2 表示异常放量
    """
    
    def __init__(self, name: str, period: int = 20, use_ema: bool = True, **params):
        """
        初始化平均成交量因子
        
        Args:
            name: 因子名称
            period: 计算周期（默认20）
            use_ema: 是否使用指数移动平均（默认True，更平滑）
            **params: 其他参数
        """
        super().__init__(name, period=period, **params)
        self.period = period
        self.use_ema = use_ema
        self.alpha = 2.0 / (period + 1) if use_ema else None  # EMA平滑因子
        
        # 成交量缓冲区 - 每个股票维护一个（SMA时使用）
        self._volume_buffers: Dict[str, Deque[float]] = {}
        
        # 平均成交量缓存 - 用于增量计算
        self._avg_volumes: Dict[str, float] = {}
        
        # 成交量总和 - 用于快速增量计算（SMA时使用）
        self._volume_sums: Dict[str, float] = {}
        
        # EMA初始化标志
        self._ema_initialized: Dict[str, bool] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        计算平均成交量 - 支持SMA和EMA两种方式
        
        SMA: 使用滑动窗口实现增量计算
        EMA: 使用指数移动平均，更平滑，对异常值不敏感
        """
        current_volume = market_data.volume
        
        if self.use_ema:
            return self._calculate_ema(symbol, current_volume)
        else:
            return self._calculate_sma(symbol, current_volume)
    
    def _calculate_ema(self, symbol: str, current_volume: float) -> Optional[float]:
        """计算指数移动平均"""
        # 初始化
        if symbol not in self._ema_initialized:
            self._avg_volumes[symbol] = current_volume
            self._ema_initialized[symbol] = True
            return current_volume
        
        # EMA计算: new_ema = alpha * current + (1 - alpha) * old_ema
        old_ema = self._avg_volumes[symbol]
        new_ema = self.alpha * current_volume + (1 - self.alpha) * old_ema
        self._avg_volumes[symbol] = new_ema
        
        return new_ema
    
    def _calculate_sma(self, symbol: str, current_volume: float) -> Optional[float]:
        """计算简单移动平均"""
        # 初始化缓冲区
        if symbol not in self._volume_buffers:
            self._volume_buffers[symbol] = deque(maxlen=self.period)
            self._volume_sums[symbol] = 0.0
            self._avg_volumes[symbol] = 0.0
        
        buffer = self._volume_buffers[symbol]
        
        # 如果缓冲区已满，需要减去最旧的值
        if len(buffer) == self.period:
            old_volume = buffer[0]  # 即将被移除的值
            self._volume_sums[symbol] -= old_volume
        
        # 添加新的成交量
        buffer.append(current_volume)
        self._volume_sums[symbol] += current_volume
        
        # 计算平均值
        if len(buffer) > 0:
            # 使用当前缓冲区大小计算平均值
            avg_volume = self._volume_sums[symbol] / len(buffer)
            self._avg_volumes[symbol] = avg_volume
            return avg_volume
        else:
            return None
    
    def is_high_volume(self, symbol: str, threshold: float = 1.5) -> bool:
        """
        判断是否高成交量
        
        Args:
            symbol: 股票代码
            threshold: 阈值倍数（默认1.5倍）
        """
        ratio = self.get_volume_ratio(symbol)
        return ratio is not None and ratio > threshold
    
    def is_low_volume(self, symbol: str, threshold: float = 0.5) -> bool:
        """
        判断是否低成交量
        
        Args:
            symbol: 股票代码
            threshold: 阈值倍数（默认0.5倍）
        """
        ratio = self.get_volume_ratio(symbol)
        return ratio is not None and ratio < threshold
    
    def get_volume_trend(self, symbol: str) -> Optional[str]:
        """
        获取成交量趋势
        
        Returns:
            'increasing': 成交量递增
            'decreasing': 成交量递减
            'stable': 成交量稳定
            None: 数据不足
        """
        if symbol not in self._volume_buffers:
            return None
            
        buffer = self._volume_buffers[symbol]
        if len(buffer) < 3:
            return None
        
        # 计算最近3个周期的平均值
        recent_avg = sum(list(buffer)[-3:]) / 3
        # 计算之前的平均值
        if len(buffer) >= 6:
            prev_avg = sum(list(buffer)[-6:-3]) / 3
            
            if recent_avg > prev_avg * 1.2:
                return 'increasing'
            elif recent_avg < prev_avg * 0.8:
                return 'decreasing'
            else:
                return 'stable'
        
        return 'stable'
    
    def get_state(self, symbol: str) -> Dict[str, Any]:
        """获取因子状态"""
        state = {
            'avg_volume': self._avg_volumes.get(symbol, 0),
            'buffer_size': len(self._volume_buffers.get(symbol, [])),
            'volume_trend': self.get_volume_trend(symbol)
        }
        
        # 如果有缓冲区，添加更多统计信息
        if symbol in self._volume_buffers and len(self._volume_buffers[symbol]) > 0:
            volumes = list(self._volume_buffers[symbol])
            state.update({
                'current_volume': volumes[-1] if volumes else 0,
                'max_volume': max(volumes),
                'min_volume': min(volumes),
                'std_volume': np.std(volumes) if len(volumes) > 1 else 0
            })
        
        return state
    
    def get_volume_ratio(self, symbol: str) -> Optional[float]:
        """
        计算成交量比率（当前成交量/平均成交量）
        使用最新的成交量数据
        """
        if symbol not in self._volume_buffers or len(self._volume_buffers[symbol]) == 0:
            return None
        
        current_volume = self._volume_buffers[symbol][-1]
        avg_volume = self._avg_volumes.get(symbol)
        
        if avg_volume and avg_volume > 0:
            return current_volume / avg_volume
        return None
    
    def is_volume_anomaly(self, symbol: str, threshold: float = 2.0) -> bool:
        """
        检测成交量异常
        
        Args:
            symbol: 股票代码
            threshold: 异常阈值（默认2倍）
        """
        ratio = self.get_volume_ratio(symbol)
        return ratio is not None and (ratio > threshold or ratio < 1/threshold)
    
    def get_statistics(self, symbol: str) -> Dict[str, Any]:
        """
        获取成交量统计信息
        """
        stats = {
            'current_avg_volume': self._avg_volumes.get(symbol, 0),
            'buffer_size': len(self._volume_buffers.get(symbol, [])),
            'volume_trend': self.get_volume_trend(symbol),
            'period': self.period
        }
        
        # 添加当前成交量和比率
        if symbol in self._volume_buffers and len(self._volume_buffers[symbol]) > 0:
            volumes = list(self._volume_buffers[symbol])
            current_volume = volumes[-1]
            stats['current_volume'] = current_volume
            stats['volume_ratio'] = self.get_volume_ratio(symbol) or 0
            
            # 计算分位数
            if len(volumes) >= 5:
                stats['volume_percentiles'] = {
                    'p25': np.percentile(volumes, 25),
                    'p50': np.percentile(volumes, 50),
                    'p75': np.percentile(volumes, 75),
                    'p95': np.percentile(volumes, 95)
                }
        else:
            stats['current_volume'] = 0
            stats['volume_ratio'] = 0
        
        return stats
    
    def get_liquidity_score(self, symbol: str) -> float:
        """
        计算流动性评分（0-1范围）
        
        基于平均成交量和稳定性
        """
        if symbol not in self._volume_buffers or len(self._volume_buffers[symbol]) < 3:
            return 0.0
        
        volumes = list(self._volume_buffers[symbol])
        avg_volume = self._avg_volumes.get(symbol, 0)
        
        if avg_volume == 0:
            return 0.0
        
        # 基础分数：基于平均成交量（对数标准化）
        base_score = min(1.0, np.log10(avg_volume + 1) / 7)  # 假设10^7为理想成交量
        
        # 稳定性分数：基于标准差
        if len(volumes) > 1:
            std_volume = np.std(volumes)
            cv = std_volume / avg_volume if avg_volume > 0 else 1  # 变异系数
            stability_score = max(0, 1 - cv)  # CV越小，稳定性越好
        else:
            stability_score = 0.5
        
        # 综合评分
        liquidity_score = base_score * 0.7 + stability_score * 0.3
        
        return min(1.0, max(0.0, liquidity_score))
    
    def can_execute_order(self, symbol: str, quantity: float, max_impact: float = 0.1) -> bool:
        """
        判断订单是否可以执行（基于流动性）
        
        Args:
            symbol: 股票代码
            quantity: 订单数量
            max_impact: 最大市场冲击比例（默认10%）
        """
        avg_volume = self._avg_volumes.get(symbol, 0)
        
        if avg_volume == 0:
            return False
        
        # 计算订单占平均成交量的比例
        impact_ratio = quantity / avg_volume
        
        return impact_ratio <= max_impact
    
    def is_ready(self, symbol: str) -> bool:
        """
        重写is_ready方法，允许立即开始处理数据
        """
        return True  # 总是返回True，让_calculate处理所有逻辑
    
    def get_current_value(self, symbol: str) -> Optional[float]:
        """
        获取当前平均成交量值（供执行引擎使用）
        
        Args:
            symbol: 标的代码
            
        Returns:
            当前平均成交量，如果没有数据返回None
        """
        return self._avg_volumes.get(symbol)