#!/usr/bin/env python3
"""
RSI策略 - 基于相对强弱指标的事件驱动策略
"""

from typing import Optional, Dict, Any
from ..base import BaseStrategy
from events import FactorUpdateEvent, SignalEvent, DirectionalSignal


class RSIStrategy(BaseStrategy):
    """
    RSI策略 - 完全事件驱动实现

    策略逻辑：
    - 监听RSI因子更新事件
    - RSI < oversold_threshold: 买入信号（超卖）
    - RSI > overbought_threshold: 卖出信号（超买）
    - 目标仓位根据信号强度和最大允许仓位动态计算
    """

    # 策略参数 - 硬编码在类中
    RSI_PERIOD = 14
    OVERBOUGHT_THRESHOLD = 70.0
    OVERSOLD_THRESHOLD = 30.0

    def __init__(self, name: str):
        super().__init__(name)

    def get_required_factors(self) -> Dict[str, Dict[str, Any]]:
        """声明策略需要的因子类型"""
        return {
            'rsi': {'period': self.RSI_PERIOD}
        }
    
    def set_portfolio_manager(self, portfolio_manager):
        """设置组合管理器引用（DirectionalSignal模式下不再使用）"""
        pass  # 保留方法以保持兼容性

    def initialize(self) -> None:
        """策略初始化"""
        super().initialize()
        print(f"RSI策略初始化完成 - 参数: period={self.RSI_PERIOD}, "
              f"overbought={self.OVERBOUGHT_THRESHOLD}, oversold={self.OVERSOLD_THRESHOLD}")

    def _on_factor_update(self, event: FactorUpdateEvent) -> Optional[SignalEvent]:
        """
        处理因子更新事件 - RSI策略核心逻辑
        
        Args:
            event: 因子更新事件
            
        Returns:
            如果触发交易信号，返回SignalEvent；否则返回None
        """
        # 只处理RSI因子更新
        factor_type = event.factor_type  # 使用factor_type而不是factor_name
        if factor_type != 'rsi':
            return None
        
        symbol = event.symbol
        rsi_value = event.value
        
        # Debug: 统计RSI值
        if not hasattr(self, '_rsi_stats'):
            self._rsi_stats = {
                'total': 0, 'oversold': 0, 'overbought': 0, 'signals': 0,
                'by_symbol': {}  # 按股票统计
            }
        self._rsi_stats['total'] += 1
        
        # 按股票统计
        if symbol not in self._rsi_stats['by_symbol']:
            self._rsi_stats['by_symbol'][symbol] = {
                'total': 0, 'oversold': 0, 'overbought': 0
            }
        self._rsi_stats['by_symbol'][symbol]['total'] += 1
        
        if rsi_value <= self.OVERSOLD_THRESHOLD:
            self._rsi_stats['oversold'] += 1
            self._rsi_stats['by_symbol'][symbol]['oversold'] += 1
        elif rsi_value >= self.OVERBOUGHT_THRESHOLD:
            self._rsi_stats['overbought'] += 1
            self._rsi_stats['by_symbol'][symbol]['overbought'] += 1
        
        # 检查是否有足够数据进行决策
        if not self.has_sufficient_data(symbol):
            return None
        
        # RSI策略核心逻辑 - 根据偏离程度计算信号强度
        signal_event = None

        if rsi_value <= self.OVERSOLD_THRESHOLD:
            # 超卖信号 - 做多
            # 强度计算：RSI越低，信号强度越大
            # RSI=30时强度=0.2, RSI=20时强度=0.7, RSI=10时强度=1.0
            strength = min(1.0, (self.OVERSOLD_THRESHOLD - rsi_value) / 20.0 + 0.2)

            signal_event = DirectionalSignal(
                symbol=symbol,
                direction="long",
                strength=strength,
                strategy_id=self.name,
                timestamp=event.timestamp
            )
            self._rsi_stats['signals'] += 1
            print(f"📈 [RSI] {symbol} 做多信号: RSI={rsi_value:.1f}, 强度={strength:.2f}({strength*100:.1f}%)")

        elif rsi_value >= self.OVERBOUGHT_THRESHOLD:
            # 超买信号 - 做空
            # 强度计算：RSI越高，信号强度越大
            # RSI=70时强度=0.2, RSI=80时强度=0.7, RSI=90时强度=1.0
            strength = min(1.0, (rsi_value - self.OVERBOUGHT_THRESHOLD) / 20.0 + 0.2)

            signal_event = DirectionalSignal(
                symbol=symbol,
                direction="short",
                strength=strength,
                strategy_id=self.name,
                timestamp=event.timestamp
            )
            self._rsi_stats['signals'] += 1
            print(f"📉 [RSI] {symbol} 做空信号: RSI={rsi_value:.1f}, 强度={strength:.2f}({strength*100:.1f}%)")
        
        return signal_event
    
    def get_signal_description(self, rsi_value: float) -> str:
        """获取当前RSI值的信号描述"""
        if rsi_value <= self.OVERSOLD_THRESHOLD:
            return f"超卖做多信号 - RSI:{rsi_value:.1f}"
        elif rsi_value >= self.OVERBOUGHT_THRESHOLD:
            return f"超买做空信号 - RSI:{rsi_value:.1f}"
        else:
            return f"中性区间 - RSI:{rsi_value:.1f}"
    
    def get_stats(self) -> Dict:
        """获取统计信息"""
        if hasattr(self, '_rsi_stats'):
            return self._rsi_stats
        return {}
    
    def __str__(self) -> str:
        return f"RSI({self.RSI_PERIOD})"