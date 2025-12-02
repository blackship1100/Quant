#!/usr/bin/env python3
"""
RSI双向交易策略（需平仓版本）- 专门用于模拟盘
支持做多和做空，但在仓位反转前必须先平仓
"""

from typing import Optional, Dict, Any
from ..base import BaseStrategy
from events import FactorUpdateEvent, SignalEvent, DirectionalSignal


class RSIWithCloseStrategy(BaseStrategy):
    """
    RSI双向交易策略（需平仓版本）- 专门用于模拟盘

    策略逻辑：
    - 监听RSI因子更新事件
    - RSI < oversold_threshold: 做多信号（先平空仓再开多仓）
    - RSI > overbought_threshold: 做空信号（先平多仓再开空仓）
    - 在仓位反转前必须先发出平仓信号
    """

    # 策略参数 - 硬编码在类中
    RSI_PERIOD = 14
    OVERBOUGHT_THRESHOLD = 70.0
    OVERSOLD_THRESHOLD = 30.0

    def __init__(self, name: str):
        super().__init__(name)

        # 仓位状态跟踪
        self.positions = {}  # {symbol: 'none'|'long'|'short'|'closing_long'|'closing_short'}

        # 订阅成交事件来同步状态
        from events import event_bus, FillEvent
        event_bus.subscribe(FillEvent, self)

        # 信号统计
        self._signal_stats = {
            'total_signals': 0,
            'long_signals': 0,
            'short_signals': 0,
            'close_long_signals': 0,
            'close_short_signals': 0
        }

    def get_required_factors(self) -> Dict[str, Dict[str, Any]]:
        """声明策略需要的因子类型"""
        return {
            'rsi': {'period': self.RSI_PERIOD}
        }

    def initialize(self) -> None:
        """策略初始化"""
        super().initialize()
        print(f"RSI双向交易策略（需平仓版本）初始化完成 - 参数: rsi_period={self.RSI_PERIOD}, "
              f"overbought={self.OVERBOUGHT_THRESHOLD}, oversold={self.OVERSOLD_THRESHOLD}")
        print("⚠️ 注意：此策略支持双向交易，但在仓位反转前会先平仓")

    def _on_factor_update(self, event: FactorUpdateEvent) -> Optional[SignalEvent]:
        """
        处理因子更新事件 - RSI双向交易策略核心逻辑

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

        # 检查是否有足够数据进行决策
        if not self.has_sufficient_data(symbol):
            return None

        signal_event = None

        # 获取当前持仓状态 - 从策略内部状态跟踪
        if symbol not in self.positions:
            self.positions[symbol] = 'none'
        current_position = self.positions[symbol]

        # RSI超卖 - 准备做多
        if rsi_value <= self.OVERSOLD_THRESHOLD:
            strength = min(1.0, (self.OVERSOLD_THRESHOLD - rsi_value) / 20.0 + 0.2)

            if current_position == 'short':
                # 当前有空仓，先平空仓
                signal_event = DirectionalSignal(
                    symbol=symbol,
                    direction="close_short",
                    strength=strength,
                    strategy_id=self.name,
                    timestamp=event.timestamp
                )
                self.positions[symbol] = 'closing_short'
                self._signal_stats['close_short_signals'] += 1
                self._signal_stats['total_signals'] += 1
                print(f"📤 [RSI-WithClose] {symbol} 平空信号: RSI={rsi_value:.1f}, 强度={strength:.2f}")

            elif current_position in ['none', 'closing_short']:
                # 无仓位或正在平空仓，开多仓
                signal_event = DirectionalSignal(
                    symbol=symbol,
                    direction="long",
                    strength=strength,
                    strategy_id=self.name,
                    timestamp=event.timestamp
                )
                self.positions[symbol] = 'long'
                self._signal_stats['long_signals'] += 1
                self._signal_stats['total_signals'] += 1
                print(f"📈 [RSI-WithClose] {symbol} 做多信号: RSI={rsi_value:.1f}, 强度={strength:.2f}")

        # RSI超买 - 准备做空
        elif rsi_value >= self.OVERBOUGHT_THRESHOLD:
            strength = min(1.0, (rsi_value - self.OVERBOUGHT_THRESHOLD) / 20.0 + 0.2)

            if current_position == 'long':
                # 当前有多仓，先平多仓
                signal_event = DirectionalSignal(
                    symbol=symbol,
                    direction="close_long",
                    strength=strength,
                    strategy_id=self.name,
                    timestamp=event.timestamp
                )
                self.positions[symbol] = 'closing_long'
                self._signal_stats['close_long_signals'] += 1
                self._signal_stats['total_signals'] += 1
                print(f"📤 [RSI-WithClose] {symbol} 平多信号: RSI={rsi_value:.1f}, 强度={strength:.2f}")

            elif current_position in ['none', 'closing_long']:
                # 无仓位或正在平多仓，开空仓
                signal_event = DirectionalSignal(
                    symbol=symbol,
                    direction="short",
                    strength=strength,
                    strategy_id=self.name,
                    timestamp=event.timestamp
                )
                self.positions[symbol] = 'short'
                self._signal_stats['short_signals'] += 1
                self._signal_stats['total_signals'] += 1
                print(f"📉 [RSI-WithClose] {symbol} 做空信号: RSI={rsi_value:.1f}, 强度={strength:.2f}")

        return signal_event

    def can_handle(self, event):
        """检查是否能处理该事件"""
        from events import FillEvent
        return isinstance(event, FillEvent)

    async def handle(self, event):
        """处理成交事件，更新策略内部持仓状态"""
        from events import FillEvent
        if isinstance(event, FillEvent):
            symbol = event.symbol
            side = event.side
            quantity = event.quantity
            pos_side = getattr(event, 'pos_side', None)  # 获取持仓方向

            # 根据成交信息和持仓方向更新策略内部状态
            if pos_side == 'long':
                if side == 'buy':
                    # 开多仓
                    self.positions[symbol] = 'long'
                    print(f"📊 [RSI-WithClose] 状态更新: {symbol} -> long (开多 {quantity})")
                elif side == 'sell':
                    # 平多仓
                    self.positions[symbol] = 'none'
                    print(f"📊 [RSI-WithClose] 状态更新: {symbol} -> none (平多 {quantity})")
            elif pos_side == 'short':
                if side == 'sell':
                    # 开空仓
                    self.positions[symbol] = 'short'
                    print(f"📊 [RSI-WithClose] 状态更新: {symbol} -> short (开空 {quantity})")
                elif side == 'buy':
                    # 平空仓
                    self.positions[symbol] = 'none'
                    print(f"📊 [RSI-WithClose] 状态更新: {symbol} -> none (平空 {quantity})")
            else:
                # 现货交易的简化逻辑（保持原有逻辑）
                if side == 'buy':
                    self.positions[symbol] = 'long'
                    print(f"📊 [RSI-WithClose] 状态更新: {symbol} -> long (买入 {quantity})")
                elif side == 'sell':
                    current_state = self.positions.get(symbol, 'none')
                    if current_state == 'long' or current_state == 'closing_long':
                        self.positions[symbol] = 'none'
                        print(f"📊 [RSI-WithClose] 状态更新: {symbol} -> none (卖出 {quantity})")
                    else:
                        self.positions[symbol] = 'short'
                        print(f"📊 [RSI-WithClose] 状态更新: {symbol} -> short (卖空 {quantity})")

    def get_signal_description(self, rsi_value: float, symbol: str) -> str:
        """获取当前RSI值的信号描述"""
        current_position = self.positions.get(symbol, 'none')

        if rsi_value <= self.OVERSOLD_THRESHOLD:
            if current_position == 'short':
                return f"超卖平空信号 - RSI:{rsi_value:.1f}"
            else:
                return f"超卖做多信号 - RSI:{rsi_value:.1f}"
        elif rsi_value >= self.OVERBOUGHT_THRESHOLD:
            if current_position == 'long':
                return f"超买平多信号 - RSI:{rsi_value:.1f}"
            else:
                return f"超买做空信号 - RSI:{rsi_value:.1f}"
        else:
            return f"持仓:{current_position} - RSI:{rsi_value:.1f}"

    def get_position_status(self) -> Dict:
        """获取当前仓位状态"""
        return self.positions.copy()

    def get_signal_stats(self) -> Dict:
        """获取信号统计"""
        return self._signal_stats.copy()

    def reset_position(self, symbol: str):
        """重置某个品种的仓位状态（用于成交后的状态更新）"""
        if symbol in self.positions:
            if self.positions[symbol] in ['closing_long', 'closing_short']:
                self.positions[symbol] = 'none'

    def __str__(self) -> str:
        return f"RSIWithCloseStrategy(rsi_period={self.RSI_PERIOD}, overbought={self.OVERBOUGHT_THRESHOLD}, oversold={self.OVERSOLD_THRESHOLD})"