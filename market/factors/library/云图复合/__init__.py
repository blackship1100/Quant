#!/usr/bin/env python3
"""
云图复合因子库 - Ichimoku Composite Factors

基于一目均衡表的复合信号因子集合
这些因子是基础一目均衡表因子的组合判断，用于生成交易信号

包含以下复合因子：
1. CloudBullishFactor - 云图看涨因子（先行带A > 先行带B）
2. BreakoutSignalFactor - 突破确认信号因子（收盘价 >= 25周期高点）
3. IchimokuBullishFactor - 市川看涨信号因子（转换线 > 基准线）
4. TrendConsistencyFactor - 趋势一致性因子（收盘价 > 171周期EMA）
5. SignalStateFactor - 信号状态记忆因子（防止重复入场）

使用示例：
    from market.factors.library.云图复合 import (
        CloudBullishFactor,
        BreakoutSignalFactor,
        IchimokuBullishFactor,
        TrendConsistencyFactor,
        SignalStateFactor
    )

    # 创建因子实例
    cloud_factor = CloudBullishFactor(name="cloud_bullish")
    breakout_factor = BreakoutSignalFactor(name="breakout_signal")
    ichimoku_factor = IchimokuBullishFactor(name="ichimoku_bullish")
    trend_factor = TrendConsistencyFactor(name="trend_consistency")
    state_factor = SignalStateFactor(name="signal_state")

    # 计算因子值
    cloud_value = cloud_factor.calculate(symbol, kline_event)
    breakout_value = breakout_factor.calculate(symbol, kline_event)
    ichimoku_value = ichimoku_factor.calculate(symbol, kline_event)
    trend_value = trend_factor.calculate(symbol, kline_event)
    state_value = state_factor.calculate(symbol, kline_event)

    # 综合判断：所有条件都满足时发出买入信号
    if all([
        cloud_value == 1.0,      # 云图看涨
        breakout_value == 1.0,   # 突破确认
        ichimoku_value == 1.0,   # 市川看涨
        trend_value == 1.0,      # 趋势一致
        state_value == 1.0       # 无活跃信号
    ]):
        # 发出买入信号
        state_factor.activate_signal(symbol, 'buy', price, timestamp)

    # 平仓条件：市川看跌或趋势不一致
    if state_factor.is_signal_active(symbol):
        if ichimoku_value == 0.0 or trend_value == 0.0:
            # 发出卖出信号
            state_factor.deactivate_signal(symbol, 'sell', price, timestamp)
"""

# 导出所有复合因子
from .cloud_bullish_factor import CloudBullishFactor
from .breakout_signal_factor import BreakoutSignalFactor
from .ichimoku_bullish_factor import IchimokuBullishFactor
from .trend_consistency_factor import TrendConsistencyFactor
from .signal_state_factor import SignalStateFactor

__all__ = [
    'CloudBullishFactor',
    'BreakoutSignalFactor',
    'IchimokuBullishFactor',
    'TrendConsistencyFactor',
    'SignalStateFactor',
]
