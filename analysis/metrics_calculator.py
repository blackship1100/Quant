#!/usr/bin/env python3
"""
指标计算器 - 计算各种量化绩效指标（支持年化）
"""

import math
from typing import List, Dict, Optional, Tuple
from .interfaces import IMetricsCalculator
from .trade_recorder import TradeRecord


class MetricsCalculator(IMetricsCalculator):
    """
    指标计算器
    
    职责:
    1. 计算夏普比率、最大回撤等核心指标
    2. 计算交易相关统计指标
    3. 提供风险调整后的收益指标
    4. 支持根据数据频率自动年化
    """
    
    def __init__(self, risk_free_rate: float = 0.02):
        """
        初始化指标计算器
        
        Args:
            risk_free_rate: 无风险利率（年化）
        """
        self.risk_free_rate = risk_free_rate
        
        # 定义不同频率的年化因子
        self.annualization_factors = {
            '1min': 252 * 390,      # 每年252交易日，每天390分钟
            '5min': 252 * 78,       # 每天78个5分钟
            '15min': 252 * 26,      # 每天26个15分钟
            '30min': 252 * 13,      # 每天13个30分钟
            '60min': 252 * 6.5,     # 每天6.5小时
            '1hour': 252 * 6.5,     # 同60min
            '1day': 252,            # 每年252交易日
            'daily': 252,           # 同1day
            '1week': 52,            # 每年52周
            'weekly': 52,           # 同1week
            '1month': 12,           # 每年12月
            'monthly': 12           # 同1month
        }
    
    def calculate_sharpe_ratio(self, returns: List[float], data_frequency: str = '1min', 
                              annualize: bool = True) -> float:
        """
        计算夏普比率（支持年化）
        
        Args:
            returns: 收益率序列
            data_frequency: 数据频率 ('1min', '5min', '1day', etc.)
            annualize: 是否年化
            
        Returns:
            夏普比率（年化或非年化）
        """
        if not returns or len(returns) < 2:
            return 0.0
        
        # 计算均值和标准差
        mean_return = sum(returns) / len(returns)
        
        # 计算标准差
        variance = sum((r - mean_return) ** 2 for r in returns) / (len(returns) - 1)
        std_dev = math.sqrt(variance)
        
        if std_dev == 0:
            return 0.0
        
        # 计算基础夏普比率
        sharpe = mean_return / std_dev
        
        # 如果需要年化
        if annualize and data_frequency in self.annualization_factors:
            periods_per_year = self.annualization_factors[data_frequency]
            # 年化夏普比率 = 周期夏普 * sqrt(每年周期数)
            sharpe = sharpe * math.sqrt(periods_per_year)
        
        return sharpe
    
    def calculate_max_drawdown(self, equity_curve: List[float]) -> Dict:
        """
        计算最大回撤
        
        Args:
            equity_curve: 权益曲线
            
        Returns:
            包含最大回撤信息的字典
        """
        if not equity_curve or len(equity_curve) < 2:
            return {
                'max_drawdown': 0.0,
                'max_drawdown_pct': 0.0,
                'drawdown_start_index': 0,
                'drawdown_end_index': 0,
                'recovery_index': 0,
                'drawdown_duration': 0
            }
        
        peak = equity_curve[0]
        max_drawdown = 0.0
        max_drawdown_pct = 0.0
        
        drawdown_start_idx = 0
        drawdown_end_idx = 0
        recovery_idx = 0
        
        temp_start_idx = 0
        
        for i, value in enumerate(equity_curve):
            if value > peak:
                peak = value
                temp_start_idx = i
            
            drawdown = peak - value
            drawdown_pct = (drawdown / peak) if peak > 0 else 0.0
            
            if drawdown > max_drawdown:
                max_drawdown = drawdown
                max_drawdown_pct = drawdown_pct
                drawdown_start_idx = temp_start_idx
                drawdown_end_idx = i
                
                # 寻找恢复点
                recovery_idx = i
                for j in range(i + 1, len(equity_curve)):
                    if equity_curve[j] >= peak:
                        recovery_idx = j
                        break
        
        drawdown_duration = recovery_idx - drawdown_start_idx if recovery_idx > drawdown_start_idx else len(equity_curve) - drawdown_start_idx - 1
        
        return {
            'max_drawdown': max_drawdown,
            'max_drawdown_pct': max_drawdown_pct,
            'drawdown_start_index': drawdown_start_idx,
            'drawdown_end_index': drawdown_end_idx,
            'recovery_index': recovery_idx,
            'drawdown_duration': drawdown_duration
        }
    
    def calculate_volatility(self, returns: List[float], data_frequency: str = '1min',
                           annualize: bool = True) -> float:
        """
        计算波动率（支持年化）
        
        Args:
            returns: 收益率序列
            data_frequency: 数据频率 ('1min', '5min', '1day', etc.)
            annualize: 是否年化
            
        Returns:
            波动率（年化或非年化）
        """
        if not returns or len(returns) < 2:
            return 0.0
        
        mean_return = sum(returns) / len(returns)
        variance = sum((r - mean_return) ** 2 for r in returns) / (len(returns) - 1)
        volatility = math.sqrt(variance)
        
        # 如果需要年化
        if annualize and data_frequency in self.annualization_factors:
            periods_per_year = self.annualization_factors[data_frequency]
            # 年化波动率 = 周期波动率 * sqrt(每年周期数)
            volatility = volatility * math.sqrt(periods_per_year)
        
        return volatility
    
    def calculate_win_rate(self, trades: List[TradeRecord]) -> Dict:
        """
        计算胜率相关指标
        
        Args:
            trades: 交易记录列表
            
        Returns:
            胜率相关指标字典
        """
        if not trades:
            return {
                'total_trades': 0,
                'winning_trades': 0,
                'losing_trades': 0,
                'win_rate': 0.0,
                'avg_win': 0.0,
                'avg_loss': 0.0,
                'profit_factor': 0.0,
                'expectancy': 0.0
            }
        
        # 计算每笔交易的盈亏（简化处理，假设买卖配对）
        positions = {}
        trade_pnls = []
        
        for trade in trades:
            symbol = trade.symbol
            if symbol not in positions:
                positions[symbol] = {'quantity': 0, 'cost': 0.0}
            
            pos = positions[symbol]
            
            if trade.side == 'buy':
                pos['quantity'] += trade.quantity
                pos['cost'] += trade.total_cost
            else:  # sell
                if pos['quantity'] > 0:
                    # 计算卖出部分的盈亏
                    sell_quantity = min(trade.quantity, pos['quantity'])
                    avg_cost_per_share = pos['cost'] / pos['quantity'] if pos['quantity'] > 0 else 0
                    
                    pnl = sell_quantity * trade.fill_price - sell_quantity * avg_cost_per_share - trade.commission
                    trade_pnls.append(pnl)
                    
                    # 更新持仓
                    pos['quantity'] -= sell_quantity
                    pos['cost'] -= sell_quantity * avg_cost_per_share
        
        if not trade_pnls:
            return {
                'total_trades': len(trades),
                'winning_trades': 0,
                'losing_trades': 0,
                'win_rate': 0.0,
                'avg_win': 0.0,
                'avg_loss': 0.0,
                'profit_factor': 0.0,
                'expectancy': 0.0
            }
        
        # 统计胜负交易
        winning_trades = [pnl for pnl in trade_pnls if pnl > 0]
        losing_trades = [pnl for pnl in trade_pnls if pnl < 0]
        
        total_completed_trades = len(trade_pnls)
        winning_count = len(winning_trades)
        losing_count = len(losing_trades)
        
        win_rate = winning_count / total_completed_trades if total_completed_trades > 0 else 0.0
        
        avg_win = sum(winning_trades) / winning_count if winning_count > 0 else 0.0
        avg_loss = sum(losing_trades) / losing_count if losing_count > 0 else 0.0
        
        # 盈亏比
        profit_factor = sum(winning_trades) / abs(sum(losing_trades)) if losing_trades else float('inf')
        
        # 期望值
        expectancy = sum(trade_pnls) / total_completed_trades if total_completed_trades > 0 else 0.0
        
        return {
            'total_trades': len(trades),
            'completed_trades': total_completed_trades,
            'winning_trades': winning_count,
            'losing_trades': losing_count,
            'win_rate': win_rate,
            'avg_win': avg_win,
            'avg_loss': avg_loss,
            'profit_factor': profit_factor,
            'expectancy': expectancy
        }
    
    def calculate_calmar_ratio(self, total_return: float, max_drawdown_pct: float,
                               period_years: float = 1.0) -> float:
        """
        计算卡玛比率（年化收益率 / 最大回撤）
        
        Args:
            total_return: 总收益率（期间收益）
            max_drawdown_pct: 最大回撤百分比
            period_years: 回测期间的年数
            
        Returns:
            卡玛比率（使用年化收益）
        """
        if max_drawdown_pct == 0:
            return float('inf') if total_return > 0 else 0.0
        
        # 年化收益率
        if period_years > 0 and period_years != 1.0:
            # 年化收益 = (1 + 总收益)^(1/年数) - 1
            annualized_return = (1 + total_return) ** (1 / period_years) - 1
        else:
            annualized_return = total_return
        
        return annualized_return / max_drawdown_pct
    
    def calculate_sortino_ratio(self, returns: List[float], target_return: float = 0.0,
                               data_frequency: str = '1min', annualize: bool = True) -> float:
        """
        计算索提诺比率（仅考虑下行波动率，支持年化）
        
        Args:
            returns: 收益率序列
            target_return: 目标收益率（年化）
            data_frequency: 数据频率
            annualize: 是否年化
            
        Returns:
            索提诺比率（年化或非年化）
        """
        if not returns or len(returns) < 2:
            return 0.0
        
        mean_return = sum(returns) / len(returns)
        
        # 调整目标收益率到相应的频率
        if annualize and data_frequency in self.annualization_factors:
            periods_per_year = self.annualization_factors[data_frequency]
            period_target_return = target_return / periods_per_year
        else:
            period_target_return = target_return
        
        excess_return = mean_return - period_target_return
        
        # 计算下行偏差
        downside_returns = [min(0, r - period_target_return) for r in returns]
        downside_variance = sum(r ** 2 for r in downside_returns) / len(downside_returns)
        downside_deviation = math.sqrt(downside_variance)
        
        if downside_deviation == 0:
            return float('inf') if excess_return > 0 else 0.0
        
        # 计算基础索提诺比率
        sortino = excess_return / downside_deviation
        
        # 如果需要年化
        if annualize and data_frequency in self.annualization_factors:
            periods_per_year = self.annualization_factors[data_frequency]
            # 年化索提诺比率
            sortino = sortino * math.sqrt(periods_per_year)
        
        return sortino
    
    def calculate_information_ratio(self, portfolio_returns: List[float], 
                                  benchmark_returns: List[float]) -> float:
        """
        计算信息比率
        
        Args:
            portfolio_returns: 组合收益率序列
            benchmark_returns: 基准收益率序列
            
        Returns:
            信息比率
        """
        if not portfolio_returns or not benchmark_returns or len(portfolio_returns) != len(benchmark_returns):
            return 0.0
        
        # 计算超额收益
        excess_returns = [p - b for p, b in zip(portfolio_returns, benchmark_returns)]
        
        if len(excess_returns) < 2:
            return 0.0
        
        mean_excess = sum(excess_returns) / len(excess_returns)
        
        # 计算跟踪误差
        variance = sum((r - mean_excess) ** 2 for r in excess_returns) / (len(excess_returns) - 1)
        tracking_error = math.sqrt(variance)
        
        if tracking_error == 0:
            return float('inf') if mean_excess > 0 else 0.0
        
        # 年化信息比率
        information_ratio = (mean_excess / tracking_error) * math.sqrt(252)
        return information_ratio
    
    def calculate_gross_win_rate(self, trades: List[TradeRecord]) -> Dict:
        """
        计算毛胜率相关指标（不包含手续费）
        
        Args:
            trades: 交易记录列表
            
        Returns:
            毛胜率相关指标字典
        """
        if not trades:
            return {
                'total_trades': 0,
                'winning_trades': 0,
                'losing_trades': 0,
                'gross_win_rate': 0.0,
                'gross_avg_win': 0.0,
                'gross_avg_loss': 0.0,
                'gross_profit_factor': 0.0,
                'gross_expectancy': 0.0
            }
        
        # 计算每笔交易的毛盈亏（不含手续费）
        positions = {}
        trade_pnls = []
        
        for trade in trades:
            symbol = trade.symbol
            if symbol not in positions:
                positions[symbol] = {'quantity': 0, 'cost': 0.0}
            
            pos = positions[symbol]
            
            if trade.side == 'buy':
                pos['quantity'] += trade.quantity
                pos['cost'] += trade.quantity * trade.fill_price  # 不包含手续费
            else:  # sell
                if pos['quantity'] > 0:
                    # 计算卖出部分的毛盈亏（不含手续费）
                    sell_quantity = min(trade.quantity, pos['quantity'])
                    avg_cost_per_share = pos['cost'] / pos['quantity'] if pos['quantity'] > 0 else 0
                    
                    gross_pnl = sell_quantity * trade.fill_price - sell_quantity * avg_cost_per_share  # 不扣手续费
                    trade_pnls.append(gross_pnl)
                    
                    # 更新持仓
                    pos['quantity'] -= sell_quantity
                    pos['cost'] -= sell_quantity * avg_cost_per_share
        
        if not trade_pnls:
            return {
                'total_trades': len(trades),
                'winning_trades': 0,
                'losing_trades': 0,
                'gross_win_rate': 0.0,
                'gross_avg_win': 0.0,
                'gross_avg_loss': 0.0,
                'gross_profit_factor': 0.0,
                'gross_expectancy': 0.0
            }
        
        # 统计毛胜负交易
        winning_trades = [pnl for pnl in trade_pnls if pnl > 0]
        losing_trades = [pnl for pnl in trade_pnls if pnl < 0]
        
        total_completed_trades = len(trade_pnls)
        winning_count = len(winning_trades)
        losing_count = len(losing_trades)
        
        gross_win_rate = winning_count / total_completed_trades if total_completed_trades > 0 else 0.0
        
        gross_avg_win = sum(winning_trades) / winning_count if winning_count > 0 else 0.0
        gross_avg_loss = sum(losing_trades) / losing_count if losing_count > 0 else 0.0
        
        # 毛盈亏比
        gross_profit_factor = sum(winning_trades) / abs(sum(losing_trades)) if losing_trades else float('inf')
        
        # 毛期望值
        gross_expectancy = sum(trade_pnls) / total_completed_trades if total_completed_trades > 0 else 0.0
        
        return {
            'total_trades': len(trades),
            'completed_trades': total_completed_trades,
            'winning_trades': winning_count,
            'losing_trades': losing_count,
            'gross_win_rate': gross_win_rate,
            'gross_avg_win': gross_avg_win,
            'gross_avg_loss': gross_avg_loss,
            'gross_profit_factor': gross_profit_factor,
            'gross_expectancy': gross_expectancy
        }