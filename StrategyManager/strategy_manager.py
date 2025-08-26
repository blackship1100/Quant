#!/usr/bin/env python3
"""
策略管理器 v1.0
- 多策略统一管理
- 策略注册与发现
- 策略组合优化
- 实时监控与报告
"""

from typing import Dict, List, Optional, Any, Tuple
import polars as pl
import numpy as np
from collections import defaultdict
from dataclasses import dataclass
import time

from .base import BaseStrategy, TradingSignal, Position, StrategyConfig, StrategyType


@dataclass
class StrategyPerformance:
    """策略性能汇总"""
    name: str
    total_return: float
    sharpe_ratio: float
    max_drawdown: float
    win_rate: float
    total_trades: int
    current_positions: int
    last_update: int


class StrategyManager:
    """
    策略管理器
    
    功能:
    1. 策略注册与管理
    2. 多策略协调
    3. 性能监控
    4. 风险控制
    5. 资源分配
    """
    
    def __init__(self, 
                 total_capital: float = 10000000,
                 max_strategies: int = 10,
                 risk_budget: float = 0.15):
        """
        初始化策略管理器
        
        Args:
            total_capital: 总资金
            max_strategies: 最大策略数量
            risk_budget: 风险预算（最大回撤）
        """
        self.total_capital = total_capital
        self.max_strategies = max_strategies
        self.risk_budget = risk_budget
        
        # 策略管理
        self.strategies: Dict[str, BaseStrategy] = {}
        self.strategy_weights: Dict[str, float] = {}
        self.strategy_performances: Dict[str, StrategyPerformance] = {}
        
        # 资金分配
        self.allocated_capital: Dict[str, float] = {}
        self.available_capital = total_capital
        
        # 组合层面统计
        self.portfolio_value = total_capital
        self.portfolio_positions: Dict[str, Position] = {}
        self.portfolio_history = []
        
        # 监控与日志
        self.signal_history = []
        self.trade_history = []
        self.daily_performance = []
        
        print(f"🚀 策略管理器已初始化")
        print(f"总资金: {total_capital:,.0f}")
        print(f"风险预算: {risk_budget:.1%}")
    
    def register_strategy(self, 
                         strategy: BaseStrategy, 
                         weight: float = None,
                         capital_allocation: float = None) -> bool:
        """
        注册策略
        
        Args:
            strategy: 策略实例
            weight: 策略权重（0-1）
            capital_allocation: 资金分配
            
        Returns:
            是否注册成功
        """
        if len(self.strategies) >= self.max_strategies:
            print(f"❌ 已达到最大策略数量限制: {self.max_strategies}")
            return False
        
        if strategy.name in self.strategies:
            print(f"❌ 策略名称已存在: {strategy.name}")
            return False
        
        # 默认权重分配
        if weight is None:
            weight = 1.0 / (len(self.strategies) + 1)
            # 重新平衡现有策略权重
            self._rebalance_strategy_weights()
        
        # 默认资金分配
        if capital_allocation is None:
            capital_allocation = weight * self.total_capital
        
        if capital_allocation > self.available_capital:
            print(f"⚠️ 资金不足，调整为可用资金: {self.available_capital:,.0f}")
            capital_allocation = self.available_capital
        
        # 注册策略
        self.strategies[strategy.name] = strategy
        self.strategy_weights[strategy.name] = weight
        self.allocated_capital[strategy.name] = capital_allocation
        self.available_capital -= capital_allocation
        
        # 调整策略初始资金
        strategy.cash = capital_allocation
        strategy.total_value = capital_allocation
        strategy.config.start_cash = capital_allocation
        
        print(f"✅ 策略已注册: {strategy.name}")
        print(f"   类型: {strategy.strategy_type.value}")
        print(f"   权重: {weight:.1%}")
        print(f"   分配资金: {capital_allocation:,.0f}")
        
        return True
    
    def unregister_strategy(self, strategy_name: str) -> bool:
        """
        注销策略
        """
        if strategy_name not in self.strategies:
            print(f"❌ 策略不存在: {strategy_name}")
            return False
        
        # 回收资金
        self.available_capital += self.allocated_capital[strategy_name]
        
        # 清理
        del self.strategies[strategy_name]
        del self.strategy_weights[strategy_name]
        del self.allocated_capital[strategy_name]
        
        if strategy_name in self.strategy_performances:
            del self.strategy_performances[strategy_name]
        
        print(f"✅ 策略已注销: {strategy_name}")
        
        # 重新平衡权重
        self._rebalance_strategy_weights()
        
        return True
    
    def initialize_all_strategies(self, data: pl.DataFrame) -> None:
        """
        初始化所有策略
        """
        print(f"🔧 初始化 {len(self.strategies)} 个策略...")
        
        for name, strategy in self.strategies.items():
            try:
                print(f"初始化策略: {name}")
                strategy.initialize(data)
                strategy.is_initialized = True
                print(f"✅ {name} 初始化完成")
            except Exception as e:
                print(f"❌ {name} 初始化失败: {e}")
                strategy.is_initialized = False
    
    def update_strategies(self, 
                         data: pl.DataFrame, 
                         current_time: int) -> Dict[str, List[TradingSignal]]:
        """
        更新所有策略并获取信号
        
        Args:
            data: 市场数据
            current_time: 当前时间戳
            
        Returns:
            Dict[策略名, 信号列表]
        """
        all_signals = {}
        
        for name, strategy in self.strategies.items():
            if not strategy.is_initialized:
                continue
            
            try:
                # 获取策略信号
                signals = strategy.on_data(data, current_time)
                all_signals[name] = signals
                
                # 记录信号
                for signal in signals:
                    self.signal_history.append({
                        'strategy': name,
                        'time': current_time,
                        'stock_code': signal.stock_code,
                        'signal': signal.signal.value,
                        'strength': signal.strength,
                        'reason': signal.reason
                    })
                
                # 更新策略性能
                self._update_strategy_performance(name, strategy, current_time)
                
            except Exception as e:
                print(f"❌ 策略 {name} 更新失败: {e}")
                all_signals[name] = []
        
        # 更新组合层面信息
        self._update_portfolio_metrics(current_time)
        
        return all_signals
    
    def aggregate_signals(self, 
                         all_signals: Dict[str, List[TradingSignal]], 
                         method: str = "weighted_average") -> List[TradingSignal]:
        """
        聚合多策略信号
        
        Args:
            all_signals: 各策略信号
            method: 聚合方法
            
        Returns:
            聚合后的信号列表
        """
        if method == "weighted_average":
            return self._aggregate_by_weighted_average(all_signals)
        elif method == "majority_vote":
            return self._aggregate_by_majority_vote(all_signals)
        elif method == "best_performer":
            return self._aggregate_by_best_performer(all_signals)
        else:
            return self._aggregate_by_weighted_average(all_signals)
    
    def _aggregate_by_weighted_average(self, 
                                     all_signals: Dict[str, List[TradingSignal]]) -> List[TradingSignal]:
        """
        加权平均聚合
        """
        # 按股票分组信号
        stock_signals = defaultdict(list)
        
        for strategy_name, signals in all_signals.items():
            strategy_weight = self.strategy_weights.get(strategy_name, 0)
            
            for signal in signals:
                stock_signals[signal.stock_code].append({
                    'signal': signal,
                    'weight': strategy_weight,
                    'strategy': strategy_name
                })
        
        # 聚合每只股票的信号
        aggregated_signals = []
        
        for stock_code, signal_list in stock_signals.items():
            if not signal_list:
                continue
            
            # 计算加权信号强度
            total_weight = sum(item['weight'] for item in signal_list)
            if total_weight == 0:
                continue
            
            weighted_signal = 0
            weighted_strength = 0
            reasons = []
            
            for item in signal_list:
                signal = item['signal']
                weight = item['weight'] / total_weight
                
                weighted_signal += signal.signal.value * weight
                weighted_strength += signal.strength * weight
                reasons.append(f"{item['strategy']}({signal.strength:.2f})")
            
            # 确定最终信号
            if abs(weighted_signal) > 0.3:  # 信号阈值
                from .base import SignalType
                
                if weighted_signal > 0:
                    final_signal = SignalType.BUY
                else:
                    final_signal = SignalType.SELL
                
                # 创建聚合信号
                aggregated_signal = TradingSignal(
                    stock_code=stock_code,
                    time=signal_list[0]['signal'].time,
                    signal=final_signal,
                    strength=min(weighted_strength, 1.0),
                    confidence=min(total_weight, 1.0),
                    reason=f"多策略聚合: {', '.join(reasons)}"
                )
                
                aggregated_signals.append(aggregated_signal)
        
        return aggregated_signals
    
    def _aggregate_by_majority_vote(self, 
                                   all_signals: Dict[str, List[TradingSignal]]) -> List[TradingSignal]:
        """
        多数投票聚合
        """
        # 按股票统计投票
        stock_votes = defaultdict(lambda: {'buy': 0, 'sell': 0, 'signals': []})
        
        for strategy_name, signals in all_signals.items():
            for signal in signals:
                stock_votes[signal.stock_code]['signals'].append(signal)
                
                if signal.signal.value > 0:
                    stock_votes[signal.stock_code]['buy'] += 1
                elif signal.signal.value < 0:
                    stock_votes[signal.stock_code]['sell'] += 1
        
        # 根据投票结果生成信号
        aggregated_signals = []
        
        for stock_code, votes in stock_votes.items():
            total_votes = votes['buy'] + votes['sell']
            if total_votes < 2:  # 至少需要2个策略
                continue
            
            if votes['buy'] > votes['sell']:
                # 多数买入
                from .base import SignalType
                avg_strength = np.mean([s.strength for s in votes['signals'] if s.signal.value > 0])
                
                signal = TradingSignal(
                    stock_code=stock_code,
                    time=votes['signals'][0].time,
                    signal=SignalType.BUY,
                    strength=avg_strength,
                    confidence=votes['buy'] / total_votes,
                    reason=f"多数投票: {votes['buy']}买/{votes['sell']}卖"
                )
                aggregated_signals.append(signal)
                
            elif votes['sell'] > votes['buy']:
                # 多数卖出
                from .base import SignalType
                avg_strength = np.mean([s.strength for s in votes['signals'] if s.signal.value < 0])
                
                signal = TradingSignal(
                    stock_code=stock_code,
                    time=votes['signals'][0].time,
                    signal=SignalType.SELL,
                    strength=avg_strength,
                    confidence=votes['sell'] / total_votes,
                    reason=f"多数投票: {votes['buy']}买/{votes['sell']}卖"
                )
                aggregated_signals.append(signal)
        
        return aggregated_signals
    
    def _aggregate_by_best_performer(self, 
                                    all_signals: Dict[str, List[TradingSignal]]) -> List[TradingSignal]:
        """
        最佳表现者优先聚合
        """
        if not self.strategy_performances:
            return self._aggregate_by_weighted_average(all_signals)
        
        # 找出表现最好的策略
        best_strategy = max(self.strategy_performances.keys(),
                           key=lambda x: self.strategy_performances[x].sharpe_ratio)
        
        if best_strategy in all_signals:
            return all_signals[best_strategy]
        else:
            return []
    
    def _update_strategy_performance(self, 
                                   name: str, 
                                   strategy: BaseStrategy, 
                                   current_time: int) -> None:
        """
        更新策略性能指标
        """
        metrics = strategy.get_performance_metrics()
        positions = strategy.get_positions()
        
        self.strategy_performances[name] = StrategyPerformance(
            name=name,
            total_return=metrics.get('total_return', 0),
            sharpe_ratio=metrics.get('sharpe_ratio', 0),
            max_drawdown=metrics.get('max_drawdown', 0),
            win_rate=metrics.get('win_rate', 0),
            total_trades=len(strategy.trade_history),
            current_positions=len(positions),
            last_update=current_time
        )
    
    def _update_portfolio_metrics(self, current_time: int) -> None:
        """
        更新组合层面指标
        """
        total_value = self.available_capital
        
        # 聚合所有策略的价值
        for name, strategy in self.strategies.items():
            total_value += strategy.total_value
        
        self.portfolio_value = total_value
        
        # 记录历史
        self.portfolio_history.append({
            'time': current_time,
            'value': total_value,
            'return': (total_value / self.total_capital) - 1
        })
    
    def _rebalance_strategy_weights(self) -> None:
        """
        重新平衡策略权重
        """
        if not self.strategies:
            return
        
        equal_weight = 1.0 / len(self.strategies)
        
        for name in self.strategies:
            self.strategy_weights[name] = equal_weight
    
    def get_portfolio_summary(self) -> Dict[str, Any]:
        """
        获取组合摘要
        """
        if not self.portfolio_history:
            return {}
        
        returns = [h['return'] for h in self.portfolio_history[-252:]]  # 最近一年
        
        return {
            'total_capital': self.total_capital,
            'current_value': self.portfolio_value,
            'total_return': (self.portfolio_value / self.total_capital) - 1,
            'available_capital': self.available_capital,
            'num_strategies': len(self.strategies),
            'avg_return': np.mean(returns) if returns else 0,
            'volatility': np.std(returns) if returns else 0,
            'sharpe_ratio': (np.mean(returns) / np.std(returns) * np.sqrt(252)) if returns and np.std(returns) > 0 else 0
        }
    
    def get_strategy_rankings(self) -> List[StrategyPerformance]:
        """
        获取策略排名
        """
        performances = list(self.strategy_performances.values())
        return sorted(performances, key=lambda x: x.sharpe_ratio, reverse=True)
    
    def print_status_report(self) -> None:
        """
        打印状态报告
        """
        print("\n" + "="*60)
        print("📊 策略管理器状态报告")
        print("="*60)
        
        # 组合概况
        summary = self.get_portfolio_summary()
        print(f"💰 组合概况:")
        print(f"  总资金: {summary.get('total_capital', 0):,.0f}")
        print(f"  当前价值: {summary.get('current_value', 0):,.0f}")
        print(f"  总收益率: {summary.get('total_return', 0):.2%}")
        print(f"  可用资金: {summary.get('available_capital', 0):,.0f}")
        print(f"  夏普比率: {summary.get('sharpe_ratio', 0):.3f}")
        
        # 策略状态
        print(f"\n🏆 策略排名:")
        rankings = self.get_strategy_rankings()
        
        print(f"{'排名':<4} {'策略名称':<20} {'收益率':<10} {'夏普比率':<10} {'胜率':<8} {'持仓数':<8}")
        print("-" * 60)
        
        for i, perf in enumerate(rankings):
            print(f"{i+1:<4} {perf.name:<20} {perf.total_return:<10.2%} "
                  f"{perf.sharpe_ratio:<10.3f} {perf.win_rate:<8.1%} {perf.current_positions:<8}")
        
        # 最近信号统计
        if self.signal_history:
            recent_signals = self.signal_history[-100:]  # 最近100个信号
            signal_count = len(recent_signals)
            buy_count = sum(1 for s in recent_signals if s['signal'] > 0)
            sell_count = sum(1 for s in recent_signals if s['signal'] < 0)
            
            print(f"\n📈 最近信号统计:")
            print(f"  信号总数: {signal_count}")
            print(f"  买入信号: {buy_count} ({buy_count/signal_count:.1%})")
            print(f"  卖出信号: {sell_count} ({sell_count/signal_count:.1%})")
        
        print("="*60)
    
    def list_strategies(self) -> None:
        """
        列出所有策略
        """
        print(f"\n📋 已注册策略 ({len(self.strategies)}/{self.max_strategies}):")
        
        for name, strategy in self.strategies.items():
            weight = self.strategy_weights.get(name, 0)
            capital = self.allocated_capital.get(name, 0)
            status = "✅" if strategy.is_initialized else "❌"
            
            print(f"  {status} {name}")
            print(f"    类型: {strategy.strategy_type.value}")
            print(f"    权重: {weight:.1%}")
            print(f"    资金: {capital:,.0f}")
            print(f"    持仓: {len(strategy.current_positions)}")