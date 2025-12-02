#!/usr/bin/env python3
"""
波动率指标因子

基于真实波幅(TR)相对价格的波动率分析因子
通过TRP(True Range Percentage)的EMA衡量市场波动强度
"""

import numpy as np
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class VolatilityIndicatorFactor(BaseFactor):
    """
    波动率指标因子

    原理：
    - TRP = TR / OHLC4 * 100（真实波幅百分比）
    - 波动率 = EMA(TRP, period)
    - 通过TR相对于平均价格的比例来衡量波动性
    - 高波动率可能预示趋势变化或突破机会

    因子特征：
    - 范围：-1到+1
    - +1：极高波动率（市场活跃，可能有大行情）
    - -1：极低波动率（市场平静，可能蓄势待发）
    - 0：正常波动率
    - 使用历史百分位数进行归一化

    参数：
    - period: EMA平滑周期（默认60）
    """

    def __init__(self, name: str, period: int = 60, **params):
        super().__init__(name, **params)

        # 参数设置
        self.period = period

        # 因子状态管理
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        """获取所需历史数据长度"""
        return self.period + 10

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        波动率指标因子增量计算

        算法步骤：
        1. 计算真实波幅TR
        2. 计算OHLC4平均价格
        3. 计算TRP = TR / OHLC4 * 100
        4. 计算TRP的EMA
        5. 使用历史百分位数归一化
        """
        current_close = market_data.close
        current_high = market_data.high
        current_low = market_data.low
        current_open = market_data.open

        # 初始化状态
        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'prev_close': None,
                'trp_ema': None,
                'trp_history': []
            ,
                'max_trp_history': 200}

        state = self._factor_states[symbol]

        # 计算TR (True Range)
        if state['prev_close'] is None:
            tr = current_high - current_low
        else:
            hl = current_high - current_low
            hc = abs(current_high - state['prev_close'])
            lc = abs(current_low - state['prev_close'])
            tr = max(hl, hc, lc)

        # 计算OHLC4
        ohlc4 = (current_open + current_high + current_low + current_close) / 4

        # 计算TRP
        if ohlc4 < 1e-10:
            trp = 0.0
        else:
            trp = (tr / ohlc4) * 100

        # 计算TRP的EMA
        alpha = 2 / (self.period + 1)
        if state['trp_ema'] is None:
            state['trp_ema'] = trp
        else:
            state['trp_ema'] = alpha * trp + (1 - alpha) * state['trp_ema']

        # 保存历史用于归一化
        state['trp_history'].append(state['trp_ema'])
        if 'max_trp_history' in state and len(state['trp_history']) > state['max_trp_history']:
            state['trp_history'] = state['trp_history'][-state['max_trp_history']:]

        # 更新前一收盘价
        state['prev_close'] = current_close

        # 数据不足
        if len(state['trp_history']) < 20:
            return None

        # 归一化到[-1, 1]：使用历史数据的百分位
        trp_values = np.array(state['trp_history'])
        percentile_80 = np.percentile(trp_values, 80)
        percentile_20 = np.percentile(trp_values, 20)

        if percentile_80 - percentile_20 < 1e-10:
            normalized = 0.0
        else:
            # 将当前值映射到[-1, 1]
            normalized = 2 * (state['trp_ema'] - percentile_20) / (percentile_80 - percentile_20) - 1

        return float(np.clip(normalized, -1, 1))

    def interpret_value(self, value: float, **kwargs) -> str:
        """解释因子值含义"""
        if value >= 0.7:
            return f"极高波动 ({value:.2f})"
        elif value >= 0.3:
            return f"高波动 ({value:.2f})"
        elif value > 0:
            return f"正常偏高 ({value:.2f})"
        elif value <= -0.7:
            return f"极低波动 ({value:.2f})"
        elif value <= -0.3:
            return f"低波动 ({value:.2f})"
        elif value < 0:
            return f"正常偏低 ({value:.2f})"
        else:
            return f"正常波动 ({value:.2f})"

    def __str__(self) -> str:
        return f"VolatilityIndicatorFactor(period={self.period})"


"""
=============================================================================
原始Pine Script代码（供参考）
=============================================================================


study("007.波动率指标")
period=input(60,minval=1)
trp()=>
      tr / ohlc4* 100
TRPma=ema(trp(),period)
plot(TRPma,color=purple)

=============================================================================
转换说明：
=============================================================================

TODO: 将Pine Script逻辑转换为Python增量计算

关键转换点：
1. Pine Script的内置函数（ema, sma, rsi等）需要手动实现增量版本
2. Pine Script的时间序列操作（[n]访问历史值）需要用deque管理
3. Pine Script的plot变量需要转换为因子返回值
4. Pine Script的input参数需要转换为__init__参数

参考资料：
- BaseFactor接口: market/factors/base.py
- RSI因子实现: market/factors/library/rsi.py
- 云图因子实现: market/factors/library/云图复合/

"""
