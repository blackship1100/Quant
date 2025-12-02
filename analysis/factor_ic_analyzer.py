#!/usr/bin/env python3
"""
因子IC分析器 - 计算因子有效性指标
放在analysis模块中，与其他分析功能保持一致
"""

import math
from typing import Dict, List, Optional, Tuple
from collections import defaultdict, deque
from datetime import datetime
import numpy as np
from events import event_bus, KlineEvent, FactorUpdateEvent
from events.base import EventHandler


class FactorICAnalyzer(EventHandler):
    """
    因子IC分析器
    
    实时计算因子的IC、RankIC等有效性指标
    使用滚动窗口方式计算，保持计算效率
    """
    
    def __init__(self, factor_name: str, lookback_window: int = 20, 
                 forward_periods: int = 1):
        """
        初始化IC分析器
        
        Args:
            factor_name: 因子名称
            lookback_window: IC计算的回望窗口（需要的最少数据点数）
            forward_periods: 前瞻期数（计算未来多少期的收益）
        """
        self.factor_name = factor_name
        self.lookback_window = lookback_window
        self.forward_periods = forward_periods
        
        # 数据存储
        self.factor_data = defaultdict(deque)  # {symbol: deque([(timestamp, value), ...])}
        self.price_data = defaultdict(deque)   # {symbol: deque([(timestamp, price), ...])}

        # 完整的因子历史数据（用于报告生成）
        self.full_factor_history = defaultdict(list)  # {symbol: [(timestamp, value), ...]}
        self.return_data = defaultdict(dict)   # {timestamp: {symbol: return}}
        
        # 批次数据收集 - 确保横截面数据完整
        self.current_batch_timestamp = None
        self.current_batch_symbols = set()  # 当前批次已收到数据的股票
        self.expected_symbols = set()  # 预期的股票列表
        self.min_symbols_for_ic = 3  # 至少需要3只股票才计算IC（避免2点导致的极端值）
        
        # IC时间序列
        self.ic_series = []  # [(timestamp, ic_value), ...]
        self.rank_ic_series = []  # [(timestamp, rank_ic_value), ...]

        # 因子值时间序列 - 存储平均因子值用于报告
        self.factor_value_series = []  # [(timestamp, mean_factor_value), ...]
        
        # 统计数据
        self.ic_stats = {
            'count': 0,
            'sum_ic': 0.0,
            'sum_ic_squared': 0.0,
            'sum_rank_ic': 0.0,
            'sum_rank_ic_squared': 0.0,
            'positive_ic_count': 0,
            'significant_ic_count': 0  # |IC| > 0.02
        }
        
        # 订阅事件
        event_bus.subscribe(KlineEvent, self)
        event_bus.subscribe(FactorUpdateEvent, self)
        
        print(f"📊 IC分析器初始化: {factor_name} (窗口={lookback_window}, 前瞻={forward_periods})")
    
    def can_handle(self, event):
        """检查是否能处理该事件"""
        if isinstance(event, FactorUpdateEvent):
            return event.factor_type == self.factor_name
        return isinstance(event, KlineEvent)
    
    async def handle(self, event):
        """处理事件"""
        if isinstance(event, KlineEvent):
            self._update_price_data(event)
            
            # 批次处理：收集同一时间戳的所有股票数据
            if self.current_batch_timestamp != event.timestamp:
                # 新的时间戳，处理上一批次
                if self.current_batch_timestamp is not None and len(self.current_batch_symbols) >= self.min_symbols_for_ic:
                    self._try_calculate_ic(self.current_batch_timestamp)
                
                # 开始新批次
                self.current_batch_timestamp = event.timestamp
                self.current_batch_symbols = {event.symbol}
            else:
                # 同一批次，添加股票
                self.current_batch_symbols.add(event.symbol)
                
            # 更新预期股票列表
            self.expected_symbols.add(event.symbol)
            
        elif isinstance(event, FactorUpdateEvent):
            self._update_factor_data(event)
    
    def _update_price_data(self, event: KlineEvent):
        """更新价格数据"""
        symbol = event.symbol
        timestamp = event.timestamp
        price = event.close
        
        # 保存价格数据
        self.price_data[symbol].append((timestamp, price))
        
        # 限制队列长度
        max_length = self.lookback_window + self.forward_periods + 10
        if len(self.price_data[symbol]) > max_length:
            self.price_data[symbol].popleft()
        
        # 计算收益率
        if len(self.price_data[symbol]) >= 2:
            prev_price = self.price_data[symbol][-2][1]
            if prev_price > 0:
                ret = (price - prev_price) / prev_price
                if timestamp not in self.return_data:
                    self.return_data[timestamp] = {}
                self.return_data[timestamp][symbol] = ret
    
    def _update_factor_data(self, event: FactorUpdateEvent):
        """更新因子数据"""
        symbol = event.symbol
        timestamp = event.timestamp
        value = event.value
        
        if value is None or math.isnan(value) or math.isinf(value):
            return
        
        # 保存因子数据
        self.factor_data[symbol].append((timestamp, value))

        # 保存完整历史（用于报告）
        self.full_factor_history[symbol].append((timestamp, value))

        # 首次接收到数据时输出调试信息（已关闭）
        # if len(self.factor_data[symbol]) == 1:
        #     print(f"   📈 {self.factor_name} IC分析器: 收到{symbol}的首个因子值={value:.2f}")

        # 限制队列长度（只限制用于IC计算的队列）
        max_length = self.lookback_window + 10
        if len(self.factor_data[symbol]) > max_length:
            self.factor_data[symbol].popleft()
    
    def _try_calculate_ic(self, current_timestamp: int):
        """尝试计算IC值"""
        # 需要至少2个股票的数据才能计算IC
        valid_symbols = [s for s in self.factor_data if len(self.factor_data[s]) >= 1]  # 只需要每个股票有至少1个数据点
        if len(valid_symbols) < 2:
            # 调试输出（已关闭）
            # if len(self.factor_data) > 0 and len(self.ic_series) == 0:
            #     print(f"   ⚠️ {self.factor_name} IC计算: 仅有{len(valid_symbols)}个股票有数据，需要至少2个")
            return
        
        # 收集当前时间点的因子值和未来收益
        factor_values = []
        forward_returns = []
        
        # 调试：首次尝试计算时输出（已关闭）
        # if len(self.ic_series) == 0 and len(valid_symbols) >= 2:
        #     print(f"   🔍 {self.factor_name} IC计算: 开始收集{len(valid_symbols)}个股票的数据")
        
        for symbol in valid_symbols:
            # 获取当前因子值
            factor_queue = self.factor_data[symbol]
            current_factor = None
            for ts, val in reversed(factor_queue):
                if ts <= current_timestamp:
                    current_factor = val
                    break
            
            if current_factor is None:
                continue
            
            # 使用滞后一期的方式计算IC
            # 用上一期的因子值预测当前期的收益
            if len(factor_queue) < 2 or len(self.price_data[symbol]) < 2:
                continue
                
            # 获取上一期的因子值
            last_factor = None
            if len(factor_queue) >= 2:
                last_factor = factor_queue[-2][1]  # 倒数第二个因子值
            
            # 计算当前收益率
            if symbol in self.return_data.get(current_timestamp, {}):
                current_return = self.return_data[current_timestamp][symbol]
                if last_factor is not None:
                    factor_values.append(last_factor)
                    forward_returns.append(current_return)
        
        # 计算IC - 需要至少3个样本避免极端值
        if len(factor_values) >= self.min_symbols_for_ic:
            ic = self._calculate_correlation(factor_values, forward_returns)
            rank_ic = self._calculate_rank_correlation(factor_values, forward_returns)
            
            if ic is not None and not np.isnan(ic):
                self.ic_series.append((current_timestamp, ic))
                self._update_stats(ic, rank_ic)

                # 保存当前时间点的平均因子值（用于聚合序列）
                mean_factor_value = sum(factor_values) / len(factor_values)
                self.factor_value_series.append((current_timestamp, mean_factor_value))

                # 保存当前时间点每个股票的独立因子值（用于按股票分组）
                for i, symbol in enumerate(valid_symbols):
                    if i < len(factor_values):  # 确保有对应的因子值
                        factor_queue = self.factor_data[symbol]
                        current_factor = None
                        for ts, val in reversed(factor_queue):
                            if ts <= current_timestamp:
                                current_factor = val
                                break
                        if current_factor is not None:
                            # 在因子数据队列中标记时间戳，供导出时使用
                            pass  # 因子数据已经在self.factor_data中按股票存储
                
                # 调试输出 - 前几次和每100次输出一次（已关闭）
                # if len(self.ic_series) <= 3 or len(self.ic_series) % 100 == 1:
                #     rank_ic_str = f"{rank_ic:.4f}" if rank_ic is not None else "N/A"
                #     print(f"   📊 {self.factor_name} IC计算成功: IC={ic:.4f}, RankIC={rank_ic_str}, 样本数={len(factor_values)}")
                
                # 不限制IC序列长度，保留所有历史数据
                # 回测模式需要完整的IC数据用于分析
                # if len(self.ic_series) > 10000:  # 如需限制，使用更大的值
                #     self.ic_series.pop(0)
                    
            if rank_ic is not None:
                self.rank_ic_series.append((current_timestamp, rank_ic))
                # 不限制rank IC序列长度
                # if len(self.rank_ic_series) > 10000:
                #     self.rank_ic_series.pop(0)
        # elif len(self.ic_series) == 0:
        #     # 首次调试输出（已关闭）
        #     if len(factor_values) > 0:
        #         print(f"   ⚠️ {self.factor_name} IC计算: 仅收集到{len(factor_values)}个有效数据点，需要至少2个")
        #     elif len(valid_symbols) >= 2:
        #         print(f"   ⚠️ {self.factor_name} IC计算: 无法收集到有效的因子值和收益对")
    
    def _calculate_correlation(self, x: List[float], y: List[float]) -> Optional[float]:
        """计算皮尔逊相关系数 - 使用数值稳定算法"""
        if len(x) != len(y) or len(x) < 2:
            return None

        n = len(x)

        # 使用数值稳定的算法：先计算均值，再计算协方差和方差
        mean_x = sum(x) / n
        mean_y = sum(y) / n

        # 计算协方差和方差
        cov_xy = sum((xi - mean_x) * (yi - mean_y) for xi, yi in zip(x, y))
        var_x = sum((xi - mean_x) ** 2 for xi in x)
        var_y = sum((yi - mean_y) ** 2 for yi in y)

        # 检查方差是否为零或极小值
        if var_x <= 1e-15 or var_y <= 1e-15:
            return 0.0

        # 计算相关系数
        correlation = cov_xy / math.sqrt(var_x * var_y)

        # 限制在[-1, 1]范围内，防止数值误差
        return max(-1.0, min(1.0, correlation))
    
    def _calculate_rank_correlation(self, x: List[float], y: List[float]) -> Optional[float]:
        """计算斯皮尔曼等级相关系数"""
        if len(x) != len(y) or len(x) < 2:
            return None
        
        # 计算排名
        rank_x = self._rank(x)
        rank_y = self._rank(y)
        
        # 计算等级相关
        return self._calculate_correlation(rank_x, rank_y)
    
    def _rank(self, values: List[float]) -> List[float]:
        """计算排名（平均排名法处理并列）"""
        n = len(values)
        indexed_values = [(v, i) for i, v in enumerate(values)]
        indexed_values.sort(key=lambda x: x[0])
        
        ranks = [0.0] * n
        i = 0
        while i < n:
            j = i
            # 找到所有相同值
            while j < n and indexed_values[j][0] == indexed_values[i][0]:
                j += 1
            # 计算平均排名
            avg_rank = (i + j + 1) / 2.0
            # 赋值
            for k in range(i, j):
                ranks[indexed_values[k][1]] = avg_rank
            i = j
        
        return ranks
    
    def _update_stats(self, ic: float, rank_ic: Optional[float]):
        """更新统计数据"""
        self.ic_stats['count'] += 1
        self.ic_stats['sum_ic'] += ic
        self.ic_stats['sum_ic_squared'] += ic ** 2
        
        if rank_ic is not None:
            self.ic_stats['sum_rank_ic'] += rank_ic
            self.ic_stats['sum_rank_ic_squared'] += rank_ic ** 2
        
        if ic > 0:
            self.ic_stats['positive_ic_count'] += 1
        
        if abs(ic) > 0.02:
            self.ic_stats['significant_ic_count'] += 1
    
    def get_ic_stats(self) -> Dict:
        """获取IC统计信息"""
        if self.ic_stats['count'] == 0:
            return {
                'mean_ic': 0.0,
                'std_ic': 0.0,
                'mean_rank_ic': 0.0,
                'ir': 0.0,
                'positive_rate': 0.0,
                'significant_rate': 0.0,
                'sample_count': 0
            }
        
        count = self.ic_stats['count']
        mean_ic = self.ic_stats['sum_ic'] / count
        mean_rank_ic = self.ic_stats['sum_rank_ic'] / count
        
        # 计算标准差
        variance = (self.ic_stats['sum_ic_squared'] / count) - (mean_ic ** 2)
        std_ic = math.sqrt(max(0, variance))
        
        # 计算IR (Information Ratio)
        ir = mean_ic / std_ic if std_ic > 0 else 0.0
        
        return {
            'mean_ic': mean_ic,
            'std_ic': std_ic,
            'mean_rank_ic': mean_rank_ic,
            'ir': ir,
            'positive_rate': self.ic_stats['positive_ic_count'] / count,
            'significant_rate': self.ic_stats['significant_ic_count'] / count,
            'sample_count': count,
            'latest_ic': self.ic_series[-1][1] if self.ic_series else None
        }
    
    def export_timeseries_data(self) -> Dict:
        """导出时间序列数据用于可视化"""
        # 准备IC时间序列
        ic_timestamps = [ts for ts, _ in self.ic_series]
        ic_values = [ic for _, ic in self.ic_series]

        rank_ic_timestamps = [ts for ts, _ in self.rank_ic_series]
        rank_ic_values = [ic for _, ic in self.rank_ic_series]

        # 准备因子值时间序列
        factor_timestamps = [ts for ts, _ in self.factor_value_series]
        factor_values = [value for _, value in self.factor_value_series]

        # 调试输出
        print(f"📊 {self.factor_name} export_timeseries_data:")
        print(f"   factor_value_series长度: {len(self.factor_value_series)}")
        print(f"   factor_values长度: {len(factor_values)}")
        if factor_values:
            print(f"   factor_values前3个: {factor_values[:3]}")
        else:
            print(f"   ⚠️ factor_values为空")
        
        # 获取统计信息
        stats = self.get_ic_stats()
        
        # 准备按股票分组的因子值数据（使用完整历史）
        by_symbol_data = {}
        for symbol, factor_history in self.full_factor_history.items():
            if factor_history:  # 只导出有数据的股票
                symbol_timestamps = [ts for ts, _ in factor_history]
                symbol_factor_values = [value for _, value in factor_history]
                by_symbol_data[symbol] = {
                    'timestamps': symbol_timestamps,
                    'factor_values': symbol_factor_values
                }
        # 调试输出数据量
        if by_symbol_data:
            first_symbol = list(by_symbol_data.keys())[0]
            print(f"   📊 {self.factor_name} - {first_symbol}: 导出 {len(by_symbol_data[first_symbol]['timestamps'])} 个历史数据点")

        # 兼容报告管理器的格式
        return {
            'factor_name': self.factor_name,
            'aggregated': {
                'timestamps': factor_timestamps,  # 使用因子值的时间戳，与IC对齐
                'ic_values': ic_values,
                'rank_ic_values': rank_ic_values,
                'factor_values': factor_values,  # 真实的因子值时间序列
                'forward_returns': []  # 可选：前瞻收益时间序列
            },
            'by_symbol': by_symbol_data,  # 按股票分组的因子值
            'current_statistics': {
                'ic_mean': stats['mean_ic'],
                'ic_std': stats['std_ic'],
                'ic_hit_rate': stats['positive_rate'],
                'icir': stats['ir'],
                'rank_ic_mean': stats['mean_rank_ic'],
                'significant_rate': stats['significant_rate'],
                'sample_count': stats['sample_count']
            },
            'timeseries': {
                'timestamps': ic_timestamps,
                'ic_values': ic_values,
                'rank_ic_values': rank_ic_values
            },
            'stats': stats,
            'window_size': self.lookback_window,
            'forward_periods': self.forward_periods
        }
    
    def reset(self):
        """重置分析器 - 清理所有内存"""
        # 清理因子和价格数据
        self.factor_data.clear()
        self.price_data.clear()
        self.return_data.clear()

        # 清理IC时间序列
        self.ic_series.clear()
        self.rank_ic_series.clear()

        # 清理完整历史数据（主要内存泄漏源）
        self.full_factor_history.clear()
        self.factor_value_series.clear()

        # 重置批次状态
        self.current_batch_timestamp = None
        self.current_batch_symbols.clear()
        self.expected_symbols.clear()

        # 重置统计数据
        self.ic_stats = {
            'count': 0,
            'sum_ic': 0.0,
            'sum_ic_squared': 0.0,
            'sum_rank_ic': 0.0,
            'sum_rank_ic_squared': 0.0,
            'positive_ic_count': 0,
            'significant_ic_count': 0
        }

        print(f"🧹 {self.factor_name} IC分析器内存已清理")