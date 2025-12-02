#!/usr/bin/env python3
"""
ADX因子 - 平均趋向指标 (Average Directional Index)
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class ADXFactor(BaseFactor):
    """
    ADX因子 - 趋势强度类因子

    原理：
    MAX_HIGH = IF(HIGH > REF(HIGH,1), HIGH - REF(HIGH,1), 0)
    MAX_LOW = IF(REF(LOW,1) > LOW, REF(LOW,1) - LOW, 0)

    XPDM = IF(MAX_HIGH > MAX_LOW, HIGH - REF(HIGH,1), 0)  # 正向动量
    PDM = SUM(XPDM, N)

    XNDM = IF(MAX_LOW > MAX_HIGH, REF(LOW,1) - LOW, 0)   # 负向动量
    NDM = SUM(XNDM, N)

    TR = MAX(ABS(HIGH-LOW), ABS(HIGH-CLOSE), ABS(LOW-CLOSE))
    TR_SUM = SUM(TR, N)

    DI+ = PDM / TR_SUM  # 正向指标
    DI- = NDM / TR_SUM  # 负向指标

    因子值 = (PDM + NDM) / TR_SUM  # 去量纲化

    因子特征：
    - DI+上穿DI-: 买入信号
    - DI+下穿DI-: 卖出信号
    - 因子值大: 趋势强度大
    - 因子值小: 趋势强度小

    实现细节：
    - 使用前一日的high和low
    - PDM和NDM反映价格变化趋势
    - TR考虑了跳空缺口
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # ADX增量计算状态
        self._adx_states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        ADX增量计算

        算法：
        1. 计算MAX_HIGH和MAX_LOW
        2. 计算XPDM和XNDM
        3. 维护N周期的PDM和NDM
        4. 计算TR
        5. 维护N周期的TR_SUM
        6. 计算因子值
        """
        current_high = market_data.high
        current_low = market_data.low
        current_close = market_data.close

        # 初始化状态
        if symbol not in self._adx_states:
            self._adx_states[symbol] = {
                'last_high': None,
                'last_low': None,
                'last_close': None,
                'xpdm_values': deque(maxlen=self.period),  # 正向动量序列
                'xndm_values': deque(maxlen=self.period),  # 负向动量序列
                'tr_values': deque(maxlen=self.period),    # TR序列
            }
            return None

        state = self._adx_states[symbol]

        # 第一次调用，初始化
        if state['last_high'] is None:
            state['last_high'] = current_high
            state['last_low'] = current_low
            state['last_close'] = current_close
            return None

        # 1. 计算MAX_HIGH和MAX_LOW
        # MAX_HIGH = IF(HIGH > REF(HIGH,1), HIGH - REF(HIGH,1), 0)
        max_high = max(current_high - state['last_high'], 0.0)

        # MAX_LOW = IF(REF(LOW,1) > LOW, REF(LOW,1) - LOW, 0)
        max_low = max(state['last_low'] - current_low, 0.0)

        # 2. 计算XPDM和XNDM
        # XPDM = IF(MAX_HIGH > MAX_LOW, HIGH - REF(HIGH,1), 0)
        if max_high > max_low:
            xpdm = current_high - state['last_high']
        else:
            xpdm = 0.0

        # XNDM = IF(MAX_LOW > MAX_HIGH, REF(LOW,1) - LOW, 0)
        if max_low > max_high:
            xndm = state['last_low'] - current_low
        else:
            xndm = 0.0

        # 3. 计算TR
        # TR = MAX(ABS(HIGH-LOW), ABS(HIGH-CLOSE), ABS(LOW-CLOSE))
        # 注意：这里CLOSE是前一日的收盘价
        c1 = abs(current_high - current_low)
        c2 = abs(current_high - state['last_close'])
        c3 = abs(current_low - state['last_close'])
        tr = max(c1, c2, c3)

        # 更新last值
        state['last_high'] = current_high
        state['last_low'] = current_low
        state['last_close'] = current_close

        # 4. 收集数据
        state['xpdm_values'].append(xpdm)
        state['xndm_values'].append(xndm)
        state['tr_values'].append(tr)

        # 检查数据充足性
        if len(state['xpdm_values']) < self.period:
            return None

        # 5. 计算PDM、NDM和TR_SUM
        pdm = sum(state['xpdm_values'])
        ndm = sum(state['xndm_values'])
        tr_sum = sum(state['tr_values'])

        # 6. 计算因子值 (去量纲化)
        if abs(tr_sum) < 1e-8:
            return 0.0

        result = (pdm + ndm) / tr_sum

        return float(result)

    def get_signal_threshold(self) -> dict:
        """获取信号阈值"""
        return {
            'strong_trend': 0.4,     # 强趋势
            'weak_trend': 0.2,       # 弱趋势
            'normal': 0.3            # 正常
        }

    def interpret_value(self, value: float) -> str:
        """解释因子值含义"""
        thresholds = self.get_signal_threshold()

        if value > thresholds['strong_trend']:
            return f"强趋势({value:.3f})"
        elif value < thresholds['weak_trend']:
            return f"弱趋势({value:.3f})"
        else:
            return f"正常({value:.3f})"

    def reset(self):
        """重置状态"""
        self._adx_states.clear()


class ADXDIPlusFactor(BaseFactor):
    """ADX DI+ 因子 - 正向趋向指标"""

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """计算DI+"""
        current_high = market_data.high
        current_low = market_data.low
        current_close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'last_high': None,
                'last_low': None,
                'last_close': None,
                'xpdm_values': deque(maxlen=self.period),
                'tr_values': deque(maxlen=self.period),
            }
            return None

        state = self._states[symbol]

        if state['last_high'] is None:
            state['last_high'] = current_high
            state['last_low'] = current_low
            state['last_close'] = current_close
            return None

        max_high = max(current_high - state['last_high'], 0.0)
        max_low = max(state['last_low'] - current_low, 0.0)

        xpdm = current_high - state['last_high'] if max_high > max_low else 0.0

        c1 = abs(current_high - current_low)
        c2 = abs(current_high - state['last_close'])
        c3 = abs(current_low - state['last_close'])
        tr = max(c1, c2, c3)

        state['last_high'] = current_high
        state['last_low'] = current_low
        state['last_close'] = current_close

        state['xpdm_values'].append(xpdm)
        state['tr_values'].append(tr)

        if len(state['xpdm_values']) < self.period:
            return None

        pdm = sum(state['xpdm_values'])
        tr_sum = sum(state['tr_values'])

        if abs(tr_sum) < 1e-8:
            return 0.0

        di_plus = pdm / tr_sum
        return float(di_plus)

    def reset(self):
        """重置状态"""
        self._states.clear()


class ADXDIMinusFactor(BaseFactor):
    """ADX DI- 因子 - 负向趋向指标"""

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """计算DI-"""
        current_high = market_data.high
        current_low = market_data.low
        current_close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'last_high': None,
                'last_low': None,
                'last_close': None,
                'xndm_values': deque(maxlen=self.period),
                'tr_values': deque(maxlen=self.period),
            }
            return None

        state = self._states[symbol]

        if state['last_high'] is None:
            state['last_high'] = current_high
            state['last_low'] = current_low
            state['last_close'] = current_close
            return None

        max_high = max(current_high - state['last_high'], 0.0)
        max_low = max(state['last_low'] - current_low, 0.0)

        xndm = state['last_low'] - current_low if max_low > max_high else 0.0

        c1 = abs(current_high - current_low)
        c2 = abs(current_high - state['last_close'])
        c3 = abs(current_low - state['last_close'])
        tr = max(c1, c2, c3)

        state['last_high'] = current_high
        state['last_low'] = current_low
        state['last_close'] = current_close

        state['xndm_values'].append(xndm)
        state['tr_values'].append(tr)

        if len(state['xndm_values']) < self.period:
            return None

        ndm = sum(state['xndm_values'])
        tr_sum = sum(state['tr_values'])

        if abs(tr_sum) < 1e-8:
            return 0.0

        di_minus = ndm / tr_sum
        return float(di_minus)

    def reset(self):
        """重置状态"""
        self._states.clear()
