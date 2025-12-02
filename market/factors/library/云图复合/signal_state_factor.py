#!/usr/bin/env python3
"""
信号状态记忆因子 - Signal State Memory Factor
跟踪买入信号状态，防止重复入场
"""

import numpy as np
from typing import Optional, Dict, Any
from ...base import BaseFactor
from events import KlineEvent


class SignalStateFactor(BaseFactor):
    """
    信号状态记忆因子 - 状态管理类因子

    原理：
    - 跟踪当前是否有活跃的买入信号
    - 防止在持仓期间重复发出买入信号
    - 需要外部配合设置状态（买入后激活，卖出后重置）
    - 这是一个状态因子，不是预测因子

    因子特征：
    - 信号状态跟踪
    - 重复入场防护
    - 仓位状态记忆
    - 返回值：1=无活跃信号（可以入场），0=有活跃信号（不可重复入场）

    使用方法：
    - 当所有条件满足发出买入信号时，调用 activate_signal() 激活
    - 当卖出信号触发时，调用 deactivate_signal() 重置
    - calculate() 返回当前状态：1=可入场，0=已有仓位
    """

    def __init__(
        self,
        name: str,
        **params
    ):
        super().__init__(name, **params)

        # 信号状态管理
        self._signal_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        """获取所需历史数据长度"""
        return 1  # 只需要1个数据点即可开始计算

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        信号状态记忆因子计算

        算法：
        1. 检查symbol是否有活跃信号
        2. 返回1（无活跃信号，可入场）或0（有活跃信号，不可入场）
        """
        # 初始化状态
        if symbol not in self._signal_states:
            self._signal_states[symbol] = {
                'signal_active': False,
                'last_signal_type': None,  # 'buy' or 'sell'
                'last_signal_time': None,
                'last_signal_price': None,
                'count': 0
            }

        state = self._signal_states[symbol]
        state['count'] += 1

        # 返回状态：1=无活跃信号（可以入场），0=有活跃信号（不可重复入场）
        if state['signal_active']:
            return 0.0  # 有活跃信号，不能重复入场
        else:
            return 1.0  # 无活跃信号，可以入场

    def activate_signal(self, symbol: str, signal_type: str = 'buy',
                       price: float = None, timestamp: int = None) -> None:
        """
        激活信号状态
        在发出买入信号后调用此方法

        Args:
            symbol: 交易对
            signal_type: 信号类型（'buy' 或 'sell'）
            price: 信号价格
            timestamp: 信号时间戳
        """
        if symbol not in self._signal_states:
            self._signal_states[symbol] = {
                'signal_active': False,
                'last_signal_type': None,
                'last_signal_time': None,
                'last_signal_price': None,
                'count': 0
            }

        state = self._signal_states[symbol]
        state['signal_active'] = True
        state['last_signal_type'] = signal_type
        state['last_signal_time'] = timestamp
        state['last_signal_price'] = price

    def deactivate_signal(self, symbol: str, signal_type: str = 'sell',
                         price: float = None, timestamp: int = None) -> None:
        """
        重置信号状态
        在发出卖出信号后调用此方法

        Args:
            symbol: 交易对
            signal_type: 信号类型（'buy' 或 'sell'）
            price: 信号价格
            timestamp: 信号时间戳
        """
        if symbol not in self._signal_states:
            return

        state = self._signal_states[symbol]
        state['signal_active'] = False
        state['last_signal_type'] = signal_type
        state['last_signal_time'] = timestamp
        state['last_signal_price'] = price

    def is_signal_active(self, symbol: str) -> bool:
        """
        检查是否有活跃信号

        Returns:
            True: 有活跃信号（已持仓）
            False: 无活跃信号（可入场）
        """
        if symbol not in self._signal_states:
            return False

        return self._signal_states[symbol]['signal_active']

    def get_signal_info(self, symbol: str) -> Optional[Dict]:
        """
        获取信号状态详细信息

        Returns:
            包含信号状态、类型、时间、价格的字典
        """
        if symbol not in self._signal_states:
            return None

        state = self._signal_states[symbol]
        return {
            'signal_active': state['signal_active'],
            'last_signal_type': state['last_signal_type'],
            'last_signal_time': state['last_signal_time'],
            'last_signal_price': state['last_signal_price'],
            'can_enter': not state['signal_active']
        }

    def interpret_value(self, value: float, **kwargs) -> str:
        """解释因子值含义"""
        if value is None:
            return "信号状态(未初始化)"
        elif value > 0.5:
            return "无活跃信号(可以入场)"
        else:
            return "有活跃信号(不可重复入场)"

    def __str__(self) -> str:
        return "SignalState"
