#!/usr/bin/env python3
"""
Ichimoku一目均衡表策略 - 基于K线数据的策略

这个策略直接监听KlineEvent，使用IchimokuSignalGenerator生成交易信号
"""

from typing import Optional, Dict, Any
from events import KlineEvent, SignalEvent, DirectionalSignal, event_bus
from events.base import EventHandler
from ...strategies.base import BaseStrategy
from signals.ichimoku_signal import IchimokuSignalGenerator


class IchimokuStrategy(BaseStrategy, EventHandler):
    """
    Ichimoku一目均衡表策略

    策略逻辑：
    - 直接监听KlineEvent（而非FactorUpdateEvent）
    - 使用IchimokuSignalGenerator计算信号
    - 多重确认入场：云图看涨 + 突破确认 + 市川看涨 + 趋势一致
    - 转换线跌破基准线或价格跌破EMA时平仓
    """

    def __init__(
        self,
        name: str,
        tenkan_period: int = 105,      # 7 * 15 = 105
        kijun_period: int = 3165,      # 211 * 15 = 3165
        senkou_span_b_period: int = 1800,  # 120 * 15 = 1800
        displacement: int = 615,       # 41 * 15 = 615
        breakout_period: int = 375,    # 25 * 15 = 375
        ema_period: int = 2565         # 171 * 15 = 2565
    ):
        BaseStrategy.__init__(self, name)

        # 创建Ichimoku信号生成器
        self.signal_generator = IchimokuSignalGenerator(
            name=f"{name}_generator",
            tenkan_period=tenkan_period,
            kijun_period=kijun_period,
            senkou_span_b_period=senkou_span_b_period,
            displacement=displacement,
            breakout_period=breakout_period,
            ema_period=ema_period
        )

        # 仓位状态跟踪
        self.positions = {}  # {symbol: 'none'|'long'}

    def get_required_factors(self) -> Dict[str, Dict[str, Any]]:
        """
        Ichimoku策略不依赖因子系统，直接使用K线数据
        但我们需要返回一个空字典以满足接口要求
        """
        return {}

    def initialize(self) -> None:
        """策略初始化 - 订阅KlineEvent"""
        super().initialize()

        # 手动订阅KlineEvent
        event_bus.subscribe(KlineEvent, self)

        print(f"Ichimoku策略初始化完成")
        print(f"  参数: 转换线={self.signal_generator.tenkan_period}, "
              f"基准线={self.signal_generator.kijun_period}, "
              f"先行带B={self.signal_generator.senkou_span_b_period}")
        print(f"  位移={self.signal_generator.displacement}, "
              f"突破周期={self.signal_generator.breakout_period}, "
              f"EMA周期={self.signal_generator.ema_period}")

    def can_handle(self, event) -> bool:
        """实现EventHandler接口 - 判断是否处理该事件"""
        return isinstance(event, KlineEvent)

    async def handle(self, event) -> None:
        """实现EventHandler接口 - 处理KlineEvent"""
        if isinstance(event, KlineEvent):
            await self._on_kline_event(event)

    async def _on_kline_event(self, event: KlineEvent) -> None:
        """处理K线事件"""
        symbol = event.symbol

        # 初始化仓位状态
        if symbol not in self.positions:
            self.positions[symbol] = 'none'

        # 使用Ichimoku信号生成器计算信号
        signal_value, details = self.signal_generator.calculate(symbol, event)

        # signal_value: 1=买入, -1=卖出, 0=无信号, None=数据不足
        if signal_value is None:
            return

        signal_event = None

        if signal_value == 1:
            # 买入信号
            signal_event = DirectionalSignal(
                symbol=symbol,
                direction="long",
                strength=1.0,  # Ichimoku信号强度默认为1
                strategy_id=self.name,
                timestamp=event.timestamp
            )
            self.positions[symbol] = 'long'

            print(f"📈 [Ichimoku] {symbol} 做多信号")
            print(f"   云图看涨={details.get('cloud_bullish')}, "
                  f"突破确认={details.get('breakout_confirmed')}")
            print(f"   市川看涨={details.get('ichimoku_bullish')}, "
                  f"趋势一致={details.get('trend_consistent')}")

        elif signal_value == -1:
            # 卖出/平仓信号
            signal_event = DirectionalSignal(
                symbol=symbol,
                direction="close_long",
                strength=1.0,
                strategy_id=self.name,
                timestamp=event.timestamp
            )
            self.positions[symbol] = 'none'

            print(f"📤 [Ichimoku] {symbol} 平仓信号")
            print(f"   转换线={details.get('tenkan_sen'):.4f}, "
                  f"基准线={details.get('kijun_sen'):.4f}")
            print(f"   收盘价={details.get('close'):.4f}, "
                  f"EMA={details.get('ema'):.4f}")

        # 如果生成了信号，发布到事件总线
        if signal_event:
            await event_bus.publish(signal_event)

    def _on_factor_update(self, event) -> Optional[SignalEvent]:
        """
        Ichimoku策略不使用因子更新，返回None
        这个方法是为了满足BaseStrategy接口要求
        """
        return None

    def get_position_status(self) -> Dict:
        """获取当前仓位状态"""
        return self.positions.copy()

    def reset(self, symbol: str = None) -> None:
        """重置策略状态"""
        super().reset(symbol)
        self.signal_generator.reset(symbol)
        if symbol:
            self.positions.pop(symbol, None)
        else:
            self.positions.clear()

    def __str__(self) -> str:
        return f"IchimokuStrategy(T:{self.signal_generator.tenkan_period}," \
               f"K:{self.signal_generator.kijun_period}," \
               f"D:{self.signal_generator.displacement})"
