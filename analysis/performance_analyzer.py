#!/usr/bin/env python3
"""
绩效分析器 - 实时监控和分析策略表现
"""

from typing import Dict, List, Optional, Tuple
from datetime import datetime, date
from events import event_bus
from events.trading import FillEvent
from events import KlineEvent
from .interfaces import IPerformanceAnalyzer
from .trade_recorder import TradeRecorder
from .metrics_calculator import MetricsCalculator


class PerformanceAnalyzer(IPerformanceAnalyzer):
    """
    绩效分析器 - 系统的"监控大脑"
    
    事件流:
    输入: FillEvent, MarketEvent
    输出: ReportEvent (可选)
    
    核心功能:
    1. 实时更新权益曲线
    2. 计算各种绩效指标
    3. 生成绩效报告
    4. 监控风险指标
    """
    
    def __init__(self, initial_capital: float = 1000000.0):
        """
        初始化绩效分析器
        
        Args:
            initial_capital: 初始资金
        """
        self.initial_capital = initial_capital
        
        # 核心组件
        self.trade_recorder = TradeRecorder()
        self.metrics_calculator = MetricsCalculator()
        
        # 权益曲线 - 初始化为空，等待第一个实际数据点
        self.equity_curve: List[Tuple[int, float]] = []
        self._initial_equity_set = False
        self.daily_returns: List[float] = []
        
        # 基准跟踪（买入并持有）
        self.benchmark_prices: Dict[str, List[Tuple[int, float]]] = {}  # {symbol: [(timestamp, price), ...]}
        self.benchmark_initialized = False
        self.benchmark_start_prices: Dict[str, float] = {}
        
        # 当前状态
        self.current_portfolio_value = initial_capital
        self.last_update_timestamp = int(datetime.now().timestamp() * 1000)
        
        # 缓存的指标
        self._cached_metrics = {}
        self._metrics_cache_timestamp = 0
        
        # 订阅事件
        event_bus.subscribe(FillEvent, self)
        # 注意：不直接订阅market_data，而是通过外部调用update_equity_curve
    
    def can_handle(self, event):
        """检查是否能处理该事件"""
        return isinstance(event, (FillEvent, KlineEvent))
    
    async def handle(self, event):
        """处理事件"""
        if isinstance(event, FillEvent):
            # FillEvent由TradeRecorder处理，这里不需要额外处理
            pass
        elif isinstance(event, KlineEvent):
            await self.update_benchmark_data(event)
    
    async def update_benchmark_data(self, market_event: KlineEvent) -> None:
        """
        更新基准数据
        
        Args:
            market_event: 市场数据事件
        """
        symbol = market_event.symbol
        price = market_event.close  # 使用收盘价作为最新价格
        timestamp = market_event.timestamp
        
        self.update_benchmark_price(symbol, price, timestamp)
    
    def update_equity_curve(self, portfolio_value: float, timestamp: int) -> None:
        """
        更新权益曲线
        
        Args:
            portfolio_value: 当前组合价值
            timestamp: 时间戳
        """
        # 添加调用计数器
        if not hasattr(self, '_update_call_count'):
            self._update_call_count = 0
        self._update_call_count += 1
        
        # 调试：打印前10次调用和每1000次调用
        if self._update_call_count <= 10 or self._update_call_count % 1000 == 0:
            print(f"🔧 权益更新调用 #{self._update_call_count}: {timestamp} -> ¥{portfolio_value:,.2f}")
        
        # 如果是第一个数据点，使用初始资金作为起始点，然后直接返回
        if not self._initial_equity_set:
            self.equity_curve.append((timestamp, self.initial_capital))
            self._initial_equity_set = True
            self.current_portfolio_value = self.initial_capital
            self.last_update_timestamp = timestamp
            return  # 第一个数据点只记录初始资金，不处理实际组合价值
        
        # 正确逻辑：同一时间戳的多个KlineEvent应该更新同一个权益数据点
        if self.equity_curve and self.equity_curve[-1][0] == timestamp:
            if len(self.equity_curve) <= 5:
                print(f"🔧 更新同一时间点权益: {timestamp} -> ¥{portfolio_value:,.2f}")
            
            # 更新最后一条记录的值（最新的组合价值）
            self.equity_curve[-1] = (timestamp, portfolio_value)
            
            # 更新收益率（基于上一个不同时间戳的值）
            if len(self.equity_curve) > 1 and self.current_portfolio_value > 0:
                prev_value = self.equity_curve[-2][1]  # 上一个时间点的权益
                if prev_value > 0:
                    return_rate = (portfolio_value - prev_value) / prev_value
                    # 更新当前时间点的收益率
                    if self.daily_returns:
                        self.daily_returns[-1] = return_rate
                    else:
                        self.daily_returns.append(return_rate)
        else:
            if len(self.equity_curve) <= 5:
                print(f"🔧 新增权益数据点: {timestamp} -> ¥{portfolio_value:,.2f}")
            
            # 新的时间戳，计算收益率
            if len(self.equity_curve) > 0 and self.current_portfolio_value > 0:
                return_rate = (portfolio_value - self.current_portfolio_value) / self.current_portfolio_value
                self.daily_returns.append(return_rate)
            
            # 添加新的权益曲线数据点
            self.equity_curve.append((timestamp, portfolio_value))
        
        self.current_portfolio_value = portfolio_value
        self.last_update_timestamp = timestamp
        
        # 清除缓存的指标
        self._cached_metrics = {}
        self._metrics_cache_timestamp = 0
    
    def get_current_metrics(self) -> Dict:
        """
        获取当前绩效指标
        """
        # 检查缓存
        current_time = int(datetime.now().timestamp() * 1000)
        if (self._cached_metrics and 
            current_time - self._metrics_cache_timestamp < 5000):  # 5秒缓存
            return self._cached_metrics
        
        # 计算指标
        equity_values = [value for _, value in self.equity_curve]
        
        # 基本指标 - 使用权益曲线的最终值计算收益率
        if len(self.equity_curve) > 0:
            final_portfolio_value = self.equity_curve[-1][1]  # 权益曲线最后一个值
        else:
            final_portfolio_value = self.current_portfolio_value
            
        total_return = (final_portfolio_value - self.initial_capital) / self.initial_capital
        total_return_pct = total_return * 100
        
        # 计算时间跨度和数据频率
        if len(self.equity_curve) >= 2 and len(self.daily_returns) > 0:
            start_timestamp = self.equity_curve[0][0]  # 毫秒
            end_timestamp = self.equity_curve[-1][0]   # 毫秒
            total_time_days = (end_timestamp - start_timestamp) / (1000 * 60 * 60 * 24)  # 转为天数
            actual_days = total_time_days
            
            # 不进行过度年化 - 根据数据跨度选择合适的频率
            if total_time_days >= 30:  # 30天以上，使用日频率
                periods_per_year = 252
                annualize_metrics = True
            elif total_time_days >= 1:  # 1-30天，使用小时频率但不年化
                periods_per_year = 24 * 252
                annualize_metrics = False  # 不年化短期数据
            else:  # 少于1天，使用分钟频率但不年化
                periods_per_year = 1440 * 252
                annualize_metrics = False
        else:
            periods_per_year = 252
            actual_days = 1
            annualize_metrics = False
        
        # 风险指标 - 计算年化指标
        # 注意：self.daily_returns实际上是分钟级数据（对于1分钟K线）
        data_frequency = '1min'  # 默认使用1分钟频率
        sharpe_ratio = self.metrics_calculator.calculate_sharpe_ratio(
            self.daily_returns, data_frequency=data_frequency, annualize=True
        )
        volatility = self.metrics_calculator.calculate_volatility(
            self.daily_returns, data_frequency=data_frequency, annualize=True
        )
        
        # 回撤指标
        drawdown_info = self.metrics_calculator.calculate_max_drawdown(equity_values)
        
        # 交易统计
        all_trades = self.trade_recorder.trades
        win_rate_stats = self.metrics_calculator.calculate_win_rate(all_trades)
        gross_win_rate_stats = self.metrics_calculator.calculate_gross_win_rate(all_trades)
        trading_summary = self.trade_recorder.get_trading_summary()
        
        # 基准收益率计算（使用无风险利率作为基准）
        benchmark_return = self._calculate_benchmark_return(actual_days)
        benchmark_return_pct = benchmark_return * 100
        excess_return = total_return - benchmark_return
        excess_return_pct = excess_return * 100
        
        # 其他指标
        # 计算回测期间的年数
        period_years = actual_days / 365.25 if actual_days > 0 else 1.0
        calmar_ratio = self.metrics_calculator.calculate_calmar_ratio(
            total_return, drawdown_info['max_drawdown_pct'], period_years=period_years
        )
        sortino_ratio = self.metrics_calculator.calculate_sortino_ratio(
            self.daily_returns, data_frequency=data_frequency, annualize=True
        )
        
        # 计算年化收益率（使用实际交易天数）
        if len(self.equity_curve) >= 2:
            # 使用实际交易天数计算年数
            trading_days = actual_days  # 实际天数
            years = trading_days / 365.25  # 转为年数
            
            # 安全的年化收益计算，避免数值溢出
            try:
                if years > 0 and total_return > -1:
                    # 对于极短期回测，限制年化收益的计算
                    if years < 0.01:  # 少于约3.6天的回测
                        annualized_return = 0.0  # 年化收益不适用于极短期
                    else:
                        base = 1 + total_return
                        if base <= 0:
                            annualized_return = -1.0  # 完全亏损
                        else:
                            exponent = 1 / years
                            if exponent > 100:  # 避免过大的指数
                                annualized_return = 0.0
                            else:
                                annualized_return = base ** exponent - 1
                                # 限制年化收益在合理范围内
                                annualized_return = max(-0.99, min(100.0, annualized_return))
                else:
                    annualized_return = 0.0
            except (OverflowError, ValueError):
                annualized_return = 0.0  # 计算失败时返回0
            
        else:
            annualized_return = 0.0
        
        metrics = {
            # 收益指标
            'total_return': total_return,
            'total_return_pct': total_return_pct,
            'annualized_return': annualized_return,
            
            # 基准对比
            'benchmark_return': benchmark_return,
            'benchmark_return_pct': benchmark_return_pct,
            'excess_return': excess_return,
            'excess_return_pct': excess_return_pct,
            'outperformance': excess_return > 0,
            
            # 风险指标
            'sharpe_ratio': sharpe_ratio,
            'sortino_ratio': sortino_ratio,
            'calmar_ratio': calmar_ratio,
            'volatility': volatility,
            'volatility_pct': volatility * 100,
            'annualized_metrics': annualize_metrics,
            
            # 回撤指标
            'max_drawdown': drawdown_info['max_drawdown'],
            'max_drawdown_pct': drawdown_info['max_drawdown_pct'] * 100,
            'drawdown_duration': drawdown_info['drawdown_duration'],
            
            # 交易统计
            'total_trades': trading_summary['total_trades'],
            'win_rate': win_rate_stats['win_rate'] * 100,
            'profit_factor': win_rate_stats['profit_factor'],
            'avg_win': win_rate_stats['avg_win'],
            'avg_loss': win_rate_stats['avg_loss'],
            'expectancy': win_rate_stats['expectancy'],
            
            # 毛交易统计（不含手续费）
            'gross_win_rate': gross_win_rate_stats['gross_win_rate'] * 100,
            'gross_profit_factor': gross_win_rate_stats['gross_profit_factor'],
            'gross_avg_win': gross_win_rate_stats['gross_avg_win'],
            'gross_avg_loss': gross_win_rate_stats['gross_avg_loss'],
            'gross_expectancy': gross_win_rate_stats['gross_expectancy'],
            
            # 资金指标
            'initial_capital': self.initial_capital,
            'current_value': self.current_portfolio_value,
            'total_commission': trading_summary['total_commission'],
            
            # 时间指标
            'trading_days': len(self.daily_returns),
            'data_points': len(self.equity_curve),
            'duration_days': actual_days
        }
        
        # 缓存结果
        self._cached_metrics = metrics
        self._metrics_cache_timestamp = current_time
        
        return metrics
    
    def update_benchmark_price(self, symbol: str, price: float, timestamp: int) -> None:
        """
        更新基准价格数据
        
        Args:
            symbol: 股票代码
            price: 价格
            timestamp: 时间戳
        """
        if symbol not in self.benchmark_prices:
            self.benchmark_prices[symbol] = []
            
        self.benchmark_prices[symbol].append((timestamp, price))
        
        # 记录开始价格（只记录每个股票的第一个价格）
        if symbol not in self.benchmark_start_prices:
            self.benchmark_start_prices[symbol] = price
            
    def finalize_benchmark_initialization(self) -> None:
        """完成基准初始化"""
        self.benchmark_initialized = True
        
    def _calculate_benchmark_return(self, days: float) -> float:
        """
        计算基准收益率（买入并持有策略）
        
        Args:
            days: 时间跨度（天）
            
        Returns:
            基准收益率（等权重买入并持有）
        """
        if not self.benchmark_prices or not self.benchmark_start_prices:
            # 没有基准数据，使用无风险利率
            risk_free_rate = 0.02
            if days > 0:
                return (1 + risk_free_rate) ** (days / 365.25) - 1
            return 0.0
        
        # 计算等权重买入并持有收益率
        symbol_returns = []
        
        for symbol, price_history in self.benchmark_prices.items():
            if len(price_history) >= 2 and symbol in self.benchmark_start_prices:
                start_price = self.benchmark_start_prices[symbol]
                end_price = price_history[-1][1]  # 最后一个价格
                
                if start_price > 0:
                    symbol_return = (end_price - start_price) / start_price
                    symbol_returns.append(symbol_return)
        
        if symbol_returns:
            # 等权重平均收益率
            return sum(symbol_returns) / len(symbol_returns)
        else:
            return 0.0
    
    def generate_performance_report(self) -> Dict:
        """
        生成综合绩效报告
        """
        current_metrics = self.get_current_metrics()
        
        # 获取详细交易数据
        trading_summary = self.trade_recorder.get_trading_summary()
        symbol_summary = self.trade_recorder.get_symbol_summary()
        
        # 月度统计（简化版）
        monthly_returns = self._calculate_monthly_returns()
        
        report = {
            'report_generated_at': datetime.now().isoformat(),
            'reporting_period': {
                'start_date': datetime.fromtimestamp(self.equity_curve[0][0] / 1000).date().isoformat() if self.equity_curve else None,
                'end_date': datetime.fromtimestamp(self.last_update_timestamp / 1000).date().isoformat() if self.last_update_timestamp else None,
                'total_days': len(self.daily_returns)
            },
            
            # 核心绩效指标
            'performance_metrics': current_metrics,
            
            # 权益曲线
            'equity_curve': {
                'timestamps': [ts for ts, _ in self.equity_curve],
                'values': [value for _, value in self.equity_curve]
            },
            
            # 收益率分布
            'returns_statistics': {
                'daily_returns': self.daily_returns[-30:],  # 最近30天
                'monthly_returns': monthly_returns,
                'best_day': max(self.daily_returns) if self.daily_returns else 0,
                'worst_day': min(self.daily_returns) if self.daily_returns else 0,
                'positive_days': len([r for r in self.daily_returns if r > 0]),
                'negative_days': len([r for r in self.daily_returns if r < 0]),
            },
            
            # 交易详情
            'trading_summary': trading_summary,
            'symbol_breakdown': symbol_summary,
            
            # 风险分析
            'risk_analysis': {
                'var_95': self._calculate_var(0.95),  # 95% VaR
                'expected_shortfall': self._calculate_expected_shortfall(0.95),
                'downside_deviation': self._calculate_downside_deviation(),
                'up_capture': self._calculate_up_capture(),
                'down_capture': self._calculate_down_capture()
            }
        }
        
        return report
    
    def _calculate_monthly_returns(self) -> List[Dict]:
        """计算月度收益率"""
        if not self.equity_curve or len(self.equity_curve) < 2:
            return []
        
        monthly_data = {}
        
        for timestamp, value in self.equity_curve:
            date_obj = datetime.fromtimestamp(timestamp / 1000).date()
            month_key = f"{date_obj.year}-{date_obj.month:02d}"
            
            if month_key not in monthly_data:
                monthly_data[month_key] = {'start_value': value, 'end_value': value}
            else:
                monthly_data[month_key]['end_value'] = value
        
        monthly_returns = []
        for month, data in sorted(monthly_data.items()):
            if data['start_value'] > 0:
                monthly_return = (data['end_value'] - data['start_value']) / data['start_value']
                monthly_returns.append({
                    'month': month,
                    'return': monthly_return,
                    'return_pct': monthly_return * 100
                })
        
        return monthly_returns
    
    def _calculate_var(self, confidence_level: float) -> float:
        """计算风险价值（VaR）"""
        if not self.daily_returns:
            return 0.0
        
        sorted_returns = sorted(self.daily_returns)
        index = int((1 - confidence_level) * len(sorted_returns))
        return sorted_returns[index] if index < len(sorted_returns) else 0.0
    
    def _calculate_expected_shortfall(self, confidence_level: float) -> float:
        """计算条件风险价值（Expected Shortfall）"""
        if not self.daily_returns:
            return 0.0
        
        var = self._calculate_var(confidence_level)
        tail_returns = [r for r in self.daily_returns if r <= var]
        
        return sum(tail_returns) / len(tail_returns) if tail_returns else 0.0
    
    def _calculate_downside_deviation(self, target_return: float = 0.0) -> float:
        """计算下行偏差"""
        if not self.daily_returns:
            return 0.0
        
        downside_returns = [min(0, r - target_return/252) for r in self.daily_returns]
        downside_variance = sum(r ** 2 for r in downside_returns) / len(downside_returns)
        
        return (downside_variance ** 0.5) * (252 ** 0.5)  # 年化
    
    def _calculate_up_capture(self) -> float:
        """计算上行捕获率（简化版，无基准对比）"""
        if not self.daily_returns:
            return 0.0
        
        positive_returns = [r for r in self.daily_returns if r > 0]
        return sum(positive_returns) / len(positive_returns) if positive_returns else 0.0
    
    def _calculate_down_capture(self) -> float:
        """计算下行捕获率（简化版，无基准对比）"""
        if not self.daily_returns:
            return 0.0
        
        negative_returns = [r for r in self.daily_returns if r < 0]
        return sum(negative_returns) / len(negative_returns) if negative_returns else 0.0
    
    def get_equity_curve_data(self) -> Dict:
        """获取权益曲线数据"""
        return {
            'timestamps': [ts for ts, _ in self.equity_curve],
            'values': [value for _, value in self.equity_curve],
            'returns': self.daily_returns
        }
    
    def get_benchmark_returns_timeseries(self) -> Dict[str, List]:
        """
        获取基准收益率时间序列（买入并持有策略）
        
        Returns:
            包含时间戳和累计收益率的字典
        """
        if not self.benchmark_prices or not self.benchmark_start_prices:
            # 没有基准数据，返回空
            return {
                'timestamps': [],
                'cumulative_returns': [],
                'returns': []
            }
        
        # 收集所有时间点
        all_timestamps = set()
        for price_history in self.benchmark_prices.values():
            for ts, _ in price_history:
                all_timestamps.add(ts)
        
        timestamps = sorted(list(all_timestamps))
        cumulative_returns = []
        daily_returns = []
        
        # 计算每个时间点的等权重收益率
        prev_portfolio_value = None
        
        for ts in timestamps:
            # 计算当前时间点的组合价值
            portfolio_value = 0
            valid_symbols = 0
            
            for symbol, price_history in self.benchmark_prices.items():
                if symbol in self.benchmark_start_prices:
                    start_price = self.benchmark_start_prices[symbol]
                    
                    # 找到当前或之前最近的价格
                    current_price = start_price
                    for price_ts, price in price_history:
                        if price_ts <= ts:
                            current_price = price
                        else:
                            break
                    
                    # 等权重：每只股票初始投资相同金额
                    if start_price > 0:
                        shares = 1.0 / start_price  # 标准化为1元投资
                        portfolio_value += shares * current_price
                        valid_symbols += 1
            
            if valid_symbols > 0:
                # 计算累计收益率
                avg_value = portfolio_value / valid_symbols
                cum_return = (avg_value - 1.0)  # 相对于初始1元的收益率
                cumulative_returns.append(cum_return)
                
                # 计算日收益率
                if prev_portfolio_value is not None and prev_portfolio_value > 0:
                    daily_return = (avg_value - prev_portfolio_value) / prev_portfolio_value
                else:
                    daily_return = 0.0
                daily_returns.append(daily_return)
                
                prev_portfolio_value = avg_value
            else:
                cumulative_returns.append(0.0)
                daily_returns.append(0.0)
        
        return {
            'timestamps': timestamps,
            'cumulative_returns': cumulative_returns,
            'returns': daily_returns
        }
    
    def export_report(self, filename: str = None) -> str:
        """导出绩效报告"""
        if filename is None:
            filename = f"performance_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        report = self.generate_performance_report()
        
        import json
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        return filename

    def clear_data(self) -> None:
        """清理所有累积数据，释放内存"""
        equity_count = len(self.equity_curve)
        returns_count = len(self.daily_returns)

        # 清理主要数据结构
        self.equity_curve.clear()
        self.daily_returns.clear()

        # 清理基准数据
        if hasattr(self, 'benchmark_prices'):
            self.benchmark_prices.clear()
        if hasattr(self, 'benchmark_start_prices'):
            self.benchmark_start_prices.clear()

        # 清理交易记录
        if hasattr(self.trade_recorder, 'clear_data'):
            self.trade_recorder.clear_data()

        # 重置状态
        self._initial_equity_set = False
        self.current_portfolio_value = 0.0

        print(f"🧹 PerformanceAnalyzer数据已清理：权益点{equity_count}个，收益点{returns_count}个")

    def get_memory_usage(self) -> dict:
        """获取内存使用情况"""
        return {
            'equity_curve_points': len(self.equity_curve),
            'daily_returns_count': len(self.daily_returns),
            'benchmark_symbols': len(getattr(self, 'benchmark_prices', {})),
            'estimated_memory_mb': (len(self.equity_curve) * 16 + len(self.daily_returns) * 8) / 1024 / 1024
        }