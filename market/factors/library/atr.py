#!/usr/bin/env python3
"""
ATR (Average True Range) 因子 - 波动率指标

ATR是衡量市场波动性的重要指标，由J. Welles Wilder开发。
主要用途：
1. 风险管理 - 设置止损位
2. 仓位管理 - 根据波动率调整仓位大小
3. 市场状态判断 - 识别高/低波动环境
4. 突破确认 - 波动率放大确认趋势变化
"""

from typing import Optional, Dict, List
from collections import deque
from ..base import BaseFactor
from events import KlineEvent
import numpy as np


class ATRFactor(BaseFactor):
    """
    平均真实波幅（ATR）因子
    
    计算方法：
    1. True Range (TR) = max(High-Low, |High-Close_prev|, |Low-Close_prev|)
    2. ATR = SMA(TR, period)
    
    特点：
    - 考虑跳空缺口，更准确反映真实波动
    - 不受价格水平影响，适合跨品种比较
    - 增量计算，O(1)时间复杂度
    """
    
    def __init__(self, period: int = 14):
        """
        初始化ATR因子
        
        Args:
            period: ATR计算周期，默认14（Wilder推荐值）
        """
        super().__init__(name=f"ATR_{period}")
        self.period = period
        
        # 数据缓存 - 每个标的存储必要的价格数据
        self._high_buffers: Dict[str, deque] = {}
        self._low_buffers: Dict[str, deque] = {}
        self._close_buffers: Dict[str, deque] = {}
        self._tr_buffers: Dict[str, deque] = {}  # True Range缓存
        self._atr_values: Dict[str, float] = {}  # 当前ATR值
        self._atr_sums: Dict[str, float] = {}    # TR累计和，用于增量计算
        
        # 波动率分析
        self._volatility_percentiles: Dict[str, List[float]] = {}  # 历史ATR分位数
        self._volatility_regime: Dict[str, str] = {}  # 当前波动率状态
        
    def _init_symbol_buffers(self, symbol: str):
        """初始化标的缓存"""
        self._high_buffers[symbol] = deque(maxlen=2)  # 只需保存2个高点
        self._low_buffers[symbol] = deque(maxlen=2)   # 只需保存2个低点
        self._close_buffers[symbol] = deque(maxlen=2) # 只需保存2个收盘价
        self._tr_buffers[symbol] = deque(maxlen=self.period)
        self._atr_values[symbol] = 0.0
        self._atr_sums[symbol] = 0.0
        self._volatility_percentiles[symbol] = []
        self._volatility_regime[symbol] = "normal"
        
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        计算ATR值
        
        Args:
            symbol: 标的代码
            market_data: 市场数据事件
            
        Returns:
            ATR值，如果数据不足返回None
        """
        # 初始化缓存
        if symbol not in self._high_buffers:
            self._init_symbol_buffers(symbol)
            
        # 提取OHLC数据
        high = getattr(market_data, 'high', None)
        low = getattr(market_data, 'low', None)
        close = getattr(market_data, 'close', None)
        
        # 检查数据完整性
        if high is None or low is None or close is None:
            return None
            
        # 更新价格缓存
        self._high_buffers[symbol].append(high)
        self._low_buffers[symbol].append(low)
        self._close_buffers[symbol].append(close)
        
        # 第一个数据点时，无法计算完整TR（需要前收盘价），使用高低差
        if len(self._close_buffers[symbol]) == 1:
            # 第一个数据点，使用高低差作为TR
            tr = high - low
            tr_buffer = self._tr_buffers[symbol]
            tr_buffer.append(tr)
            self._atr_sums[symbol] = tr
            self._atr_values[symbol] = tr  # 存储初始ATR值
            return None  # 数据不足，暂不返回
        
        # 需要至少2个数据点计算完整TR
        if len(self._close_buffers[symbol]) < 2:
            return None
            
        # 计算True Range
        tr = self._calculate_true_range(symbol)
        if tr is None:
            return None
            
        # 更新TR缓存
        tr_buffer = self._tr_buffers[symbol]
        
        # 增量更新ATR
        if len(tr_buffer) == self.period:
            # 移除旧TR值
            old_tr = tr_buffer[0]
            self._atr_sums[symbol] -= old_tr
            
        # 添加新TR值
        tr_buffer.append(tr)
        self._atr_sums[symbol] += tr
        
        # 计算ATR
        if len(tr_buffer) >= self.period:
            atr = self._atr_sums[symbol] / self.period
            self._atr_values[symbol] = atr
            
            # 更新波动率状态
            self._update_volatility_regime(symbol, atr)
            
            return atr
        else:
            # 数据不足，使用部分数据计算
            if len(tr_buffer) > 0:
                partial_atr = self._atr_sums[symbol] / len(tr_buffer)
                self._atr_values[symbol] = partial_atr
                return partial_atr
            return None
            
    def _calculate_true_range(self, symbol: str) -> Optional[float]:
        """
        计算真实波幅（True Range）
        
        TR = max(High-Low, |High-Close_prev|, |Low-Close_prev|)
        """
        high_buffer = self._high_buffers[symbol]
        low_buffer = self._low_buffers[symbol]
        close_buffer = self._close_buffers[symbol]
        
        if len(high_buffer) < 1 or len(low_buffer) < 1 or len(close_buffer) < 2:
            return None
            
        current_high = high_buffer[-1]
        current_low = low_buffer[-1]
        prev_close = close_buffer[-2]
        
        # 三种波幅的最大值
        high_low = current_high - current_low
        high_close = abs(current_high - prev_close)
        low_close = abs(current_low - prev_close)
        
        tr = max(high_low, high_close, low_close)
        
        return tr
        
    def _update_volatility_regime(self, symbol: str, atr: float):
        """
        更新波动率状态
        
        根据ATR的历史分位数判断当前市场状态：
        - 低波动: ATR < 25分位数
        - 正常波动: 25分位数 <= ATR <= 75分位数
        - 高波动: ATR > 75分位数
        - 极端波动: ATR > 95分位数
        """
        percentiles = self._volatility_percentiles[symbol]
        percentiles.append(atr)
        
        # 保留最近1000个数据点用于计算分位数
        if len(percentiles) > 1000:
            percentiles.pop(0)
            
        if len(percentiles) >= 100:  # 需要足够数据才能判断
            p25 = np.percentile(percentiles, 25)
            p75 = np.percentile(percentiles, 75)
            p95 = np.percentile(percentiles, 95)
            
            if atr > p95:
                self._volatility_regime[symbol] = "extreme"
            elif atr > p75:
                self._volatility_regime[symbol] = "high"
            elif atr < p25:
                self._volatility_regime[symbol] = "low"
            else:
                self._volatility_regime[symbol] = "normal"
                
    def get_atr(self, symbol: str) -> Optional[float]:
        """获取当前ATR值"""
        return self._atr_values.get(symbol)
        
    def get_atr_percent(self, symbol: str, price: float) -> Optional[float]:
        """
        获取ATR百分比（相对于价格）
        
        用于标准化不同价格水平的波动率
        """
        atr = self.get_atr(symbol)
        if atr and price > 0:
            return (atr / price) * 100
        return None
        
    def get_volatility_regime(self, symbol: str) -> str:
        """
        获取当前波动率状态
        
        Returns:
            'low', 'normal', 'high', 'extreme' 或 'unknown'
        """
        return self._volatility_regime.get(symbol, "unknown")
        
    def get_position_size_suggestion(self, symbol: str, risk_amount: float, 
                                    stop_multiplier: float = 2.0) -> Optional[float]:
        """
        基于ATR的仓位建议
        
        使用ATR设置止损，根据风险金额计算仓位
        
        Args:
            symbol: 标的代码
            risk_amount: 愿意承担的风险金额
            stop_multiplier: 止损距离的ATR倍数，默认2倍
            
        Returns:
            建议的仓位大小（股数）
        """
        atr = self.get_atr(symbol)
        if atr and atr > 0:
            stop_distance = atr * stop_multiplier
            position_size = risk_amount / stop_distance
            return position_size
        return None
        
    def get_breakout_threshold(self, symbol: str, multiplier: float = 1.5) -> Optional[float]:
        """
        获取突破阈值
        
        价格变动超过此阈值可能表示真实突破
        
        Args:
            symbol: 标的代码
            multiplier: ATR倍数，默认1.5倍
            
        Returns:
            突破阈值
        """
        atr = self.get_atr(symbol)
        if atr:
            return atr * multiplier
        return None
        
    def get_chandelier_exit(self, symbol: str, high_price: float, 
                           multiplier: float = 3.0, is_long: bool = True) -> Optional[float]:
        """
        计算吊灯止损（Chandelier Exit）
        
        动态追踪止损，随趋势调整
        
        Args:
            symbol: 标的代码
            high_price: 最高价（多头）或最低价（空头）
            multiplier: ATR倍数，默认3倍
            is_long: 是否多头仓位
            
        Returns:
            止损价格
        """
        atr = self.get_atr(symbol)
        if atr:
            if is_long:
                return high_price - (atr * multiplier)
            else:
                return high_price + (atr * multiplier)
        return None
        
    def is_ready(self, symbol: str) -> bool:
        """
        重写is_ready方法，ATR因子在有至少1个数据点后就可以开始处理
        虽然第一个数据点返回None，但需要进入_calculate以存储数据
        """
        # 只要有数据就可以处理（内部会根据数据量决定是否返回值）
        return symbol in self._close_buffers or True  # 总是返回True让_calculate处理
    
    def get_statistics(self, symbol: str) -> Dict:
        """
        获取ATR统计信息
        
        Returns:
            包含ATR值、波动率状态、历史分位数等信息
        """
        stats = {
            'atr': self.get_atr(symbol),
            'volatility_regime': self.get_volatility_regime(symbol),
            'tr_count': len(self._tr_buffers.get(symbol, [])),
            'period': self.period
        }
        
        # 添加分位数信息
        percentiles = self._volatility_percentiles.get(symbol, [])
        if len(percentiles) >= 100:
            stats['atr_p25'] = np.percentile(percentiles, 25)
            stats['atr_p50'] = np.percentile(percentiles, 50)
            stats['atr_p75'] = np.percentile(percentiles, 75)
            stats['atr_p95'] = np.percentile(percentiles, 95)
            
        return stats