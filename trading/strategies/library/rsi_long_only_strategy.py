#!/usr/bin/env python3
"""
RSI只做多策略 - 专门用于回测的单向策略
仅在超卖时买入，超买时卖出平仓，不做空
"""

from typing import Optional, Dict, Any
from ..base import BaseStrategy
from events import FactorUpdateEvent, SignalEvent, DirectionalSignal


class RSILongOnlyStrategy(BaseStrategy):
    """
    RSI只做多策略 - 专门用于回测

    策略逻辑：
    - 监听RSI因子更新事件
    - RSI < oversold_threshold: 买入信号（超卖做多）
    - RSI > overbought_threshold: 平仓信号（超买平多）
    - 不产生做空信号，仅单向交易
    """

    # 策略参数 - 硬编码在类中
    RSI_PERIOD = 14
    OVERBOUGHT_THRESHOLD = 70.0
    OVERSOLD_THRESHOLD = 30.0

    def __init__(self, name: str):
        super().__init__(name)

        # 仓位状态跟踪
        self.positions = {}  # {symbol: 'none'|'long'}

    def get_required_factors(self) -> Dict[str, Dict[str, Any]]:
        """声明策略需要的因子类型"""
        return {
            'rsi': {'period': self.RSI_PERIOD}
        }

    def initialize(self) -> None:
        """策略初始化"""
        super().initialize()
        print(f"RSI只做多策略初始化完成 - 参数: rsi_period={self.RSI_PERIOD}, "
              f"overbought={self.OVERBOUGHT_THRESHOLD}, oversold={self.OVERSOLD_THRESHOLD}")
        print("⚠️ 注意：此策略只产生做多和平仓信号，不会做空")

    def _on_factor_update(self, event: FactorUpdateEvent) -> Optional[SignalEvent]:
        """
        处理因子更新事件 - RSI只做多策略核心逻辑

        Args:
            event: 因子更新事件

        Returns:
            如果触发交易信号，返回SignalEvent；否则返回None
        """
        # 只处理RSI因子更新
        factor_type = event.factor_type
        if factor_type != 'rsi':
            return None

        symbol = event.symbol
        rsi_value = event.value

        # 初始化仓位状态
        if symbol not in self.positions:
            self.positions[symbol] = 'none'

        current_position = self.positions[symbol]

        # 检查是否有足够数据进行决策
        if not self.has_sufficient_data(symbol):
            return None

        signal_event = None

        if rsi_value <= self.OVERSOLD_THRESHOLD and current_position == 'none':
            # 超卖信号 - 做多（仅在无仓位时）
            strength = min(1.0, (self.OVERSOLD_THRESHOLD - rsi_value) / 20.0 + 0.2)

            signal_event = DirectionalSignal(
                symbol=symbol,
                direction="long",
                strength=strength,
                strategy_id=self.name,
                timestamp=event.timestamp
            )

            # 更新仓位状态
            self.positions[symbol] = 'long'
            print(f"📈 [RSI-LongOnly] {symbol} 做多信号: RSI={rsi_value:.1f}, 强度={strength:.2f}({strength*100:.1f}%)")

        elif rsi_value >= self.OVERBOUGHT_THRESHOLD and current_position == 'long':
            # 超买信号 - 平多仓（仅在持有多仓时）
            strength = min(1.0, (rsi_value - self.OVERBOUGHT_THRESHOLD) / 20.0 + 0.2)

            signal_event = DirectionalSignal(
                symbol=symbol,
                direction="close_long",
                strength=strength,
                strategy_id=self.name,
                timestamp=event.timestamp
            )

            # 更新仓位状态
            self.positions[symbol] = 'none'
            print(f"📤 [RSI-LongOnly] {symbol} 平多信号: RSI={rsi_value:.1f}, 强度={strength:.2f}({strength*100:.1f}%)")

        return signal_event

    def get_signal_description(self, rsi_value: float, symbol: str) -> str:
        """获取当前RSI值的信号描述"""
        current_position = self.positions.get(symbol, 'none')

        if rsi_value <= self.OVERSOLD_THRESHOLD and current_position == 'none':
            return f"超卖做多信号 - RSI:{rsi_value:.1f}"
        elif rsi_value >= self.OVERBOUGHT_THRESHOLD and current_position == 'long':
            return f"超买平多信号 - RSI:{rsi_value:.1f}"
        else:
            return f"持仓:{current_position} - RSI:{rsi_value:.1f}"

    def get_position_status(self) -> Dict:
        """获取当前仓位状态"""
        return self.positions.copy()

    def __str__(self) -> str:
        return f"RSILongOnlyStrategy(rsi_period={self.RSI_PERIOD}, overbought={self.OVERBOUGHT_THRESHOLD}, oversold={self.OVERSOLD_THRESHOLD})"