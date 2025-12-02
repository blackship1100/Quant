#!/usr/bin/env python3
"""
统一报告管理器 - 支持回测和实盘的报告生成和导出
"""

from typing import Dict, List, Any, Optional
from datetime import datetime
from enum import Enum
import json
import os
from .performance_analyzer import PerformanceAnalyzer
from .report_generator import generate_html_report
from .data_aggregator import DataAggregator



class ReportMode(Enum):
    """报告模式"""
    BACKTEST = "backtest"      # 回测模式
    LIVE = "live"             # 实盘模式
    SIMULATION = "simulation"  # 模拟交易模式


class ReportManager:
    """
    统一报告管理器
    
    设计理念：
    1. 模式无关 - 同时支持回测和实盘
    2. 数据统一 - 标准化的数据格式
    3. 可扩展 - 易于添加新的报告类型
    4. 可视化友好 - 为图表提供优化的数据结构
    """
    
    def __init__(self, mode: ReportMode = ReportMode.BACKTEST):
        """
        初始化报告管理器
        
        Args:
            mode: 运行模式（回测/实盘/模拟）
        """
        self.mode = mode
        self.reports_dir = self._create_reports_directory()
        
        # 注册的数据源
        self._data_sources = {}
        
        # 数据聚合器
        self.data_aggregator = DataAggregator()
        
        # 报告配置
        self._report_config = {
            'include_factor_analysis': True,
            'include_risk_metrics': True,
            'include_trade_details': True,
            'export_format': ['json'],  # 可扩展支持csv, excel等
            'timestamp_format': '%Y%m%d_%H%M%S',
            'data_frequency': '1d'  # 默认日级数据，可选：'1d', '1h', '4h'
        }
    
    def _create_reports_directory(self) -> str:
        """创建报告目录"""
        base_dir = "reports"
        mode_dir = os.path.join(base_dir, self.mode.value)
        date_dir = os.path.join(mode_dir, datetime.now().strftime('%Y%m%d'))
        
        os.makedirs(date_dir, exist_ok=True)
        return date_dir
    
    def register_data_source(self, name: str, data_source: Any) -> None:
        """
        注册数据源
        
        Args:
            name: 数据源名称 (如 'performance', 'sma_factor', 'rsi_factor')
            data_source: 数据源对象
        """
        self._data_sources[name] = data_source
        print(f"📊 注册数据源: {name} ({type(data_source).__name__})")
    
    def set_data_frequency(self, frequency: str) -> None:
        """
        设置数据频率
        
        Args:
            frequency: 数据频率
                - '1min': 分钟级数据
                - '1h': 小时级数据
                - '4h': 4小时级数据
                - '1d': 日级数据（默认，大幅减少数据量）
                - 'raw': 原始数据（不进行聚合）
        """
        valid_frequencies = ['1min', '1h', '4h', '1d', 'raw']
        if frequency not in valid_frequencies:
            raise ValueError(f"不支持的数据频率: {frequency}，支持的频率: {valid_frequencies}")
        
        self._report_config['data_frequency'] = frequency
        print(f"📊 设置数据频率: {frequency}")
        
        if frequency == '1min':
            print("  • 分钟级数据保持完整的交易细节")
        elif frequency == '1d':
            print("  • 日级数据将大幅减少文件大小和加载时间")
        elif frequency == 'raw':
            print("  • 原始数据将保持完整精度，但文件可能很大")
    
    def generate_report(self) -> str:
        """
        生成报告 - 使用report_generator
        
        Returns:
            报告文件路径
        """
        timestamp = datetime.now().strftime(self._report_config['timestamp_format'])
        
        # 生成HTML报告
        report_filename = f"quant_report_{timestamp}.html"
        report_path = os.path.join(self.reports_dir, report_filename)
        
        # 收集统一格式的数据
        report_data = self._collect_data()
        
        # 使用HTML报告生成器
        generate_html_report(report_data, report_path)
        
        print(f"✅ HTML报告已生成: {report_path}")
        return report_path
    
    def _sample_timeseries_data(self, timestamps, values, sample_hours=1):
        """
        对时间序列数据进行采样，每N小时取一个点
        
        Args:
            timestamps: 时间戳列表（秒）
            values: 对应的值列表
            sample_hours: 采样间隔（小时）
        
        Returns:
            (sampled_timestamps, sampled_values)
        """
        if not timestamps or not values:
            return timestamps, values
            
        sampled_ts = []
        sampled_vals = []
        
        # 采样间隔（秒）
        sample_interval = sample_hours * 3600
        
        last_sample_time = None
        for i, ts in enumerate(timestamps):
            if last_sample_time is None or ts - last_sample_time >= sample_interval:
                sampled_ts.append(ts)
                sampled_vals.append(values[i])
                last_sample_time = ts
        
        # 确保包含最后一个点
        if timestamps and timestamps[-1] not in sampled_ts:
            sampled_ts.append(timestamps[-1])
            sampled_vals.append(values[-1])
            
        return sampled_ts, sampled_vals
    
    def _collect_data(self) -> Dict[str, Any]:
        """收集统一格式的报告数据 - 直接适配可视化需求"""
        unified_report = {
            'report_info': {
                'generated_at': datetime.now().isoformat(),
                'mode': self.mode.value,
                'version': '2.0'
            },
            'performance': {},
            'factors': {},
            'benchmarks': {},
            'trades': {}
        }
        
        # 收集权益曲线数据
        if 'performance' in self._data_sources:
            performance_analyzer = self._data_sources['performance']
            if isinstance(performance_analyzer, PerformanceAnalyzer):
                perf_report = performance_analyzer.generate_performance_report()
                equity_curve = perf_report.get('equity_curve', {})
                
                unified_report['performance'] = {
                    'equity_curve': equity_curve,
                    'metrics': perf_report.get('performance_metrics', {}),
                    'strategy_returns': self._calculate_strategy_returns(equity_curve)
                }
        
        # 收集标的收益率数据
        benchmark_data = self._collect_benchmark_data()
        unified_report['benchmarks'] = benchmark_data
        
        # 生成基准收益率（买入并持有）
        if 'performance' in unified_report and 'equity_curve' in unified_report['performance']:
            # 先尝试从performance_analyzer获取真实的基准数据
            real_benchmark_data = None
            if 'performance' in self._data_sources:
                perf_analyzer = self._data_sources['performance']
                if hasattr(perf_analyzer, 'get_benchmark_returns_timeseries'):
                    real_benchmark_data = perf_analyzer.get_benchmark_returns_timeseries()
            
            if real_benchmark_data and real_benchmark_data.get('timestamps'):
                # 使用真实的买入并持有基准（不采样）
                unified_report['performance']['benchmark_returns'] = real_benchmark_data
                # 同时也要设置到benchmarks中，供报告生成器使用
                unified_report['benchmarks']['portfolio_benchmark'] = real_benchmark_data
            else:
                # 如果没有真实数据，使用0收益率基准
                equity_data = unified_report['performance']['equity_curve']
                if equity_data.get('timestamps') and equity_data.get('values'):
                    benchmark_returns = {
                        'timestamps': equity_data['timestamps'],
                        'cumulative_returns': [0.0] * len(equity_data['timestamps']),
                        'returns': [0.0] * len(equity_data['timestamps'])
                    }
                    unified_report['performance']['benchmark_returns'] = benchmark_returns
                    unified_report['benchmarks']['portfolio_benchmark'] = benchmark_returns
        
        # 如果有portfolio_benchmark数据，也可以使用（但优先级较低）
        if benchmark_data and 'portfolio_benchmark' in benchmark_data and 'benchmark_returns' not in unified_report['performance']:
            unified_report['performance']['benchmark_returns'] = benchmark_data['portfolio_benchmark']
        
        # 收集因子数据 - 统一格式并优化
        for name, source in self._data_sources.items():
            if 'factor' in name and hasattr(source, 'export_timeseries_data'):
                factor_data = source.export_timeseries_data()
                # 标准化因子名称
                clean_name = name.replace('_factor', '').replace('_analyzer', '')
                
                # 优化因子数据 - 减少数据点并过滤有效数据
                optimized_factor_data = self._optimize_factor_data(factor_data)
                unified_report['factors'][clean_name] = optimized_factor_data
        
        # 收集交易数据
        unified_report['trades'] = self._collect_trade_data()

        # 收集K线数据
        unified_report['kline_data'] = self._collect_kline_data()

        # 收集当前持仓信息（用于计算未实现损益）
        unified_report['current_positions'] = self._collect_current_positions()

        # 收集最新价格信息
        unified_report['latest_prices'] = self._collect_latest_prices()
        
        # 应用数据聚合
        data_frequency = self._report_config.get('data_frequency', '1d')
        if data_frequency != 'raw':  # 如果不是原始数据，则进行聚合
            print(f"🔄 应用数据聚合: {data_frequency}")
            unified_report = self.data_aggregator.aggregate_all_data(unified_report, data_frequency)
        
        return unified_report
    
    def _calculate_strategy_returns(self, equity_curve: Dict) -> Dict:
        """计算策略收益率"""
        if not equity_curve or not equity_curve.get('timestamps') or not equity_curve.get('values'):
            print(f"⚠️ 策略收益率计算失败: equity_curve={bool(equity_curve)}, "
                  f"timestamps={len(equity_curve.get('timestamps', [])) if equity_curve else 0}, "
                  f"values={len(equity_curve.get('values', [])) if equity_curve else 0}")
            return {'timestamps': [], 'returns': [], 'cumulative_returns': []}

        # 调试权益曲线数据
        values = equity_curve.get('values', [])
        if values:
            unique_vals = len(set(values))
            print(f"🔧 策略收益率计算输入: {len(values)}个点, {unique_vals}个不同值, 范围{min(values):.2f}-{max(values):.2f}")
            if unique_vals == 1:
                print(f"❌ 警告：权益曲线全是相同值 {values[0]}")
            else:
                print(f"✅ 权益曲线有变化")
        
        timestamps = equity_curve['timestamps']
        values = equity_curve['values']
        
        # 计算收益率
        returns = []
        cumulative_returns = []
        
        for i in range(len(values)):
            if i == 0:
                returns.append(0.0)  # 第一个点收益率为0
                cumulative_returns.append(0.0)
            else:
                # 计算单期收益率
                period_return = (values[i] - values[i-1]) / values[i-1] if values[i-1] != 0 else 0.0
                returns.append(period_return)

                # 计算累积收益率
                cumulative_return = (values[i] - values[0]) / values[0] if values[0] != 0 else 0.0
                cumulative_returns.append(cumulative_return)
        
        return {
            'timestamps': timestamps,
            'returns': returns,
            'cumulative_returns': cumulative_returns
        }
    
    def _collect_benchmark_data(self) -> Dict:
        """收集标的收益率数据（基准数据）"""
        benchmarks = {}
        
        # 从因子数据中提取价格信息来计算标的收益率
        # 因子数据中的factor_values实际上是价格数据
        if hasattr(self, '_data_sources'):
            for name, source in self._data_sources.items():
                if 'factor' in name and hasattr(source, 'export_timeseries_data'):
                    factor_data = source.export_timeseries_data()
                    
                    # 为每个股票计算收益率（与策略时间对齐）
                    if 'by_symbol' in factor_data:
                        for symbol, symbol_data in factor_data['by_symbol'].items():
                            if symbol not in benchmarks:
                                benchmarks[symbol] = self._calculate_stock_returns_aligned(symbol_data)
        
        # 计算股票池的平均收益率（等权重）
        if benchmarks:
            benchmarks['portfolio_benchmark'] = self._calculate_portfolio_benchmark(benchmarks)
        
        return benchmarks
    
    def _calculate_stock_returns(self, symbol_data: Dict) -> Dict:
        """计算单只股票的收益率"""
        if not symbol_data.get('timestamps') or not symbol_data.get('factor_values'):
            return {'timestamps': [], 'returns': [], 'cumulative_returns': [], 'prices': []}
        
        timestamps = symbol_data['timestamps']
        prices = symbol_data['factor_values']  # 因子值实际上是价格
        
        # 计算收益率
        returns = []
        cumulative_returns = []
        
        for i in range(len(prices)):
            if i == 0:
                returns.append(0.0)
                cumulative_returns.append(0.0)
            else:
                # 计算单期收益率
                period_return = (prices[i] - prices[i-1]) / prices[i-1] if prices[i-1] != 0 else 0.0
                returns.append(period_return)
                
                # 计算累积收益率
                cumulative_return = (prices[i] - prices[0]) / prices[0] if prices[0] != 0 else 0.0
                cumulative_returns.append(cumulative_return)
        
        return {
            'timestamps': timestamps,
            'returns': returns,
            'cumulative_returns': cumulative_returns,
            'prices': prices
        }
    
    def _calculate_stock_returns_aligned(self, symbol_data: Dict) -> Dict:
        """计算单只股票的收益率（与策略时间对齐）"""
        if not symbol_data.get('timestamps') or not symbol_data.get('factor_values'):
            return {'timestamps': [], 'returns': [], 'cumulative_returns': [], 'prices': []}
        
        stock_timestamps = symbol_data['timestamps']
        stock_prices = symbol_data['factor_values']
        
        # 获取策略收益率的时间戳用于对齐
        strategy_timestamps = []
        if 'performance' in self._data_sources:
            performance_analyzer = self._data_sources['performance']
            if hasattr(performance_analyzer, 'equity_curve') and performance_analyzer.equity_curve:
                strategy_timestamps = [ts for ts, _ in performance_analyzer.equity_curve]
        
        if not strategy_timestamps:
            # 如果没有策略时间戳，使用原方法
            return self._calculate_stock_returns(symbol_data)
        
        # 对齐到策略时间戳
        aligned_prices = []
        aligned_timestamps = []
        
        for strategy_ts in strategy_timestamps:
            closest_idx = self._find_closest_timestamp_index(stock_timestamps, strategy_ts)
            if closest_idx >= 0 and closest_idx < len(stock_prices):
                aligned_prices.append(stock_prices[closest_idx])
                aligned_timestamps.append(strategy_ts)
        
        # 计算对齐后的收益率
        returns = []
        cumulative_returns = []
        
        for i in range(len(aligned_prices)):
            if i == 0:
                returns.append(0.0)
                cumulative_returns.append(0.0)
            else:
                # 计算单期收益率
                period_return = (aligned_prices[i] - aligned_prices[i-1]) / aligned_prices[i-1] if aligned_prices[i-1] != 0 else 0.0
                returns.append(period_return)
                
                # 计算累积收益率
                cumulative_return = (aligned_prices[i] - aligned_prices[0]) / aligned_prices[0] if aligned_prices[0] != 0 else 0.0
                cumulative_returns.append(cumulative_return)
        
        return {
            'timestamps': aligned_timestamps,
            'returns': returns,
            'cumulative_returns': cumulative_returns,
            'prices': aligned_prices
        }
    
    def _calculate_portfolio_benchmark(self, stock_benchmarks: Dict) -> Dict:
        """计算股票池的平均收益率（等权重基准）- 与策略收益率时间对齐"""
        if not stock_benchmarks:
            return {'timestamps': [], 'returns': [], 'cumulative_returns': []}
        
        # 获取所有股票的数据
        stock_data = []
        for symbol, data in stock_benchmarks.items():
            if symbol != 'portfolio_benchmark' and data.get('cumulative_returns'):
                stock_data.append(data)
        
        if not stock_data:
            return {'timestamps': [], 'returns': [], 'cumulative_returns': []}
        
        # 获取策略收益率的时间戳用于对齐
        strategy_timestamps = []
        if 'performance' in self._data_sources:
            performance_analyzer = self._data_sources['performance']
            if hasattr(performance_analyzer, 'equity_curve') and performance_analyzer.equity_curve:
                strategy_timestamps = [ts for ts, _ in performance_analyzer.equity_curve]
        
        if not strategy_timestamps:
            # 如果没有策略时间戳，使用原逻辑
            min_length = min(len(data['timestamps']) for data in stock_data)
            timestamps = stock_data[0]['timestamps'][:min_length]
        else:
            # 使用策略时间戳进行对齐
            timestamps = strategy_timestamps
        
        avg_returns = []
        avg_cumulative_returns = []
        
        for strategy_ts in timestamps:
            # 为每个策略时间戳找到最接近的股票价格数据点
            period_returns = []
            cumulative_returns = []
            
            for stock in stock_data:
                # 找到最接近的时间戳索引
                closest_idx = self._find_closest_timestamp_index(stock['timestamps'], strategy_ts)
                if closest_idx >= 0:
                    if closest_idx < len(stock['returns']):
                        period_returns.append(stock['returns'][closest_idx])
                    if closest_idx < len(stock['cumulative_returns']):
                        cumulative_returns.append(stock['cumulative_returns'][closest_idx])
            
            # 计算平均收益率
            avg_period_return = sum(period_returns) / len(period_returns) if period_returns else 0.0
            avg_cumulative_return = sum(cumulative_returns) / len(cumulative_returns) if cumulative_returns else 0.0
            
            avg_returns.append(avg_period_return)
            avg_cumulative_returns.append(avg_cumulative_return)
        
        return {
            'timestamps': timestamps,
            'returns': avg_returns,
            'cumulative_returns': avg_cumulative_returns
        }
    
    def _find_closest_timestamp_index(self, timestamps: List[int], target_timestamp: int) -> int:
        """找到最接近目标时间戳的索引"""
        if not timestamps:
            return -1
        
        min_diff = float('inf')
        closest_idx = -1
        
        for i, ts in enumerate(timestamps):
            diff = abs(ts - target_timestamp)
            if diff < min_diff:
                min_diff = diff
                closest_idx = i
            # 如果找到完全匹配的时间戳，直接返回
            if diff == 0:
                break
        
        return closest_idx
    
    def _collect_trade_data(self) -> Dict:
        """收集交易数据用于图表标注和明细表格"""
        trades_data = {
            'buy_points': [],  # 买入点: [{'timestamp': ts, 'symbol': symbol, 'price': price, 'quantity': qty}]
            'sell_points': [], # 卖出点: [{'timestamp': ts, 'symbol': symbol, 'price': price, 'quantity': qty}]
            'buy_trades': [],  # 买入交易明细: [{'timestamp': ts, 'symbol': symbol, 'price': price, 'quantity': qty, 'commission': comm, 'slippage': slip}]
            'sell_trades': []  # 卖出交易明细: [{'timestamp': ts, 'symbol': symbol, 'price': price, 'quantity': qty, 'commission': comm, 'slippage': slip}]
        }
        
        # 尝试从数据源获取交易数据
        for source_name, source in self._data_sources.items():
            if hasattr(source, 'get_trades'):
                try:
                    source_trades = source.get_trades()
                    if source_trades:
                        # 处理买入交易
                        if 'buy_trades' in source_trades:
                            for trade in source_trades['buy_trades']:
                                trade_point = {
                                    'timestamp': trade['timestamp'],
                                    'symbol': trade['symbol'],
                                    'price': trade['price'],
                                    'quantity': trade['quantity']
                                }
                                trade_detail = {
                                    'timestamp': trade['timestamp'],
                                    'symbol': trade['symbol'],
                                    'price': trade['price'],
                                    'quantity': trade['quantity'],
                                    'commission': trade.get('commission', 0.0),
                                    'slippage': trade.get('slippage', 0.0)
                                }
                                trades_data['buy_points'].append(trade_point)
                                trades_data['buy_trades'].append(trade_detail)
                        
                        # 处理卖出交易
                        if 'sell_trades' in source_trades:
                            for trade in source_trades['sell_trades']:
                                trade_point = {
                                    'timestamp': trade['timestamp'],
                                    'symbol': trade['symbol'],
                                    'price': trade['price'],
                                    'quantity': trade['quantity']
                                }
                                trade_detail = {
                                    'timestamp': trade['timestamp'],
                                    'symbol': trade['symbol'],
                                    'price': trade['price'],
                                    'quantity': trade['quantity'],
                                    'commission': trade.get('commission', 0.0),
                                    'slippage': trade.get('slippage', 0.0)
                                }
                                trades_data['sell_points'].append(trade_point)
                                trades_data['sell_trades'].append(trade_detail)
                        break  # 找到数据源就停止
                except Exception as e:
                    print(f"从{source_name}获取交易数据失败: {e}")
                    continue
        
        # 如果没有找到交易数据，尝试从绩效分析器的交易记录器获取
        if not any(trades_data.values()) and 'performance' in self._data_sources:
            performance_analyzer = self._data_sources['performance']
            if hasattr(performance_analyzer, 'trade_recorder'):
                all_trades = performance_analyzer.trade_recorder.trades
                
                for trade in all_trades:
                    # 图表标注用的简化数据（时间戳转换为秒级）
                    trade_point = {
                        'timestamp': int(trade.timestamp / 1000),  # 毫秒转秒
                        'symbol': trade.symbol,
                        'price': trade.fill_price,
                        'quantity': abs(trade.quantity),
                        'commission': trade.commission
                    }

                    # 交易明细用的完整数据（保留毫秒时间戳）
                    trade_detail = {
                        'timestamp': trade.timestamp,  # 保留毫秒用于详细展示
                        'symbol': trade.symbol,
                        'price': trade.fill_price,
                        'quantity': abs(trade.quantity),
                        'commission': getattr(trade, 'commission', 0.0),
                        'slippage': getattr(trade, 'slippage', 0.0)
                    }
                    
                    if trade.side == 'buy':
                        trades_data['buy_points'].append(trade_point)
                        trades_data['buy_trades'].append(trade_detail)
                    elif trade.side == 'sell':
                        trades_data['sell_points'].append(trade_point)
                        trades_data['sell_trades'].append(trade_detail)
        
        # 按时间戳排序
        for key in trades_data:
            trades_data[key].sort(key=lambda x: x['timestamp'])
        
        return trades_data
    
    def _collect_kline_data(self) -> Dict[str, Any]:
        """
        收集K线数据 - 从数据源中提取OHLC数据

        Returns:
            Dict[symbol, Dict[timestamps, open, high, low, close]]
        """
        kline_data = {}

        # 优先从backtest_engine获取真实K线数据
        if 'backtest_engine' in self._data_sources:
            backtest_engine = self._data_sources['backtest_engine']
            if hasattr(backtest_engine, 'get_kline_data'):
                real_kline_data = backtest_engine.get_kline_data()
                if real_kline_data:
                    print(f"📊 从回测引擎获取真实K线数据: {len(real_kline_data)} 只股票")
                    return real_kline_data

        # 从数据引擎中获取K线数据
        if 'data_engine' in self._data_sources:
            data_engine = self._data_sources['data_engine']
            
            # 尝试从数据引擎获取股票列表和历史数据
            if hasattr(data_engine, 'get_available_symbols'):
                symbols = data_engine.get_available_symbols()
                
                for symbol in symbols:
                    # 获取该股票的历史数据
                    if hasattr(data_engine, 'get_historical_data'):
                        try:
                            historical_data = data_engine.get_historical_data(symbol)
                            if historical_data and len(historical_data) > 0:
                                # 转换为K线格式
                                kline_data[symbol] = self._convert_to_kline_format(historical_data)
                        except Exception as e:
                            print(f"获取{symbol}历史数据失败: {e}")
                            continue
            
            # 如果没有专门的方法，尝试从缓存的数据中获取
            elif hasattr(data_engine, '_historical_data'):
                historical_data_cache = data_engine._historical_data
                for symbol, data_list in historical_data_cache.items():
                    if data_list and len(data_list) > 0:
                        kline_data[symbol] = self._convert_to_kline_format(data_list)
        
        # 尝试从数据源获取股票列表和K线数据
        for source_name, source in self._data_sources.items():
            if hasattr(source, 'get_stock_list') and hasattr(source, 'get_stock_kline_data'):
                try:
                    stock_list = source.get_stock_list()
                    for symbol in stock_list:
                        kline_data[symbol] = source.get_stock_kline_data(symbol)
                    break  # 找到一个有效数据源就停止
                except Exception as e:
                    print(f"从{source_name}获取K线数据失败: {e}")
                    continue
        
        # 如果仍然没有数据，尝试生成模拟K线数据
        if not kline_data and 'performance' in self._data_sources:
            kline_data = self._generate_mock_kline_data()
        
        return kline_data
    
    def _convert_to_kline_format(self, historical_data: List) -> Dict[str, List]:
        """
        将历史数据转换为K线格式
        
        Args:
            historical_data: 历史数据列表，每个元素包含timestamp, open, high, low, close
            
        Returns:
            Dict包含timestamps, open, high, low, close列表
        """
        if not historical_data:
            return {'timestamps': [], 'open': [], 'high': [], 'low': [], 'close': []}
        
        # 按时间戳分组，聚合为K线数据
        kline_dict = {}
        
        for data_point in historical_data:
            timestamp = data_point.timestamp
            price = data_point.close  # 使用收盘价
            
            # 将时间戳转换为分钟级别（去掉秒）
            minute_timestamp = (timestamp // 60000) * 60000
            
            if minute_timestamp not in kline_dict:
                kline_dict[minute_timestamp] = {
                    'open': price,
                    'high': price,
                    'low': price,
                    'close': price,
                    'first_timestamp': timestamp
                }
            else:
                # 更新OHLC
                kline_dict[minute_timestamp]['high'] = max(kline_dict[minute_timestamp]['high'], price)
                kline_dict[minute_timestamp]['low'] = min(kline_dict[minute_timestamp]['low'], price)
                kline_dict[minute_timestamp]['close'] = price  # 最后的价格作为收盘价
        
        # 转换为列表格式
        sorted_timestamps = sorted(kline_dict.keys())
        
        return {
            'timestamps': sorted_timestamps,
            'open': [kline_dict[ts]['open'] for ts in sorted_timestamps],
            'high': [kline_dict[ts]['high'] for ts in sorted_timestamps],
            'low': [kline_dict[ts]['low'] for ts in sorted_timestamps],
            'close': [kline_dict[ts]['close'] for ts in sorted_timestamps]
        }
    
    def _generate_mock_kline_data(self) -> Dict[str, Any]:
        """
        生成模拟K线数据（基于权益曲线数据）
        当无法获取实际K线数据时使用
        """
        mock_data = {}
        
        # 从权益曲线生成模拟数据
        if 'performance' in self._data_sources:
            performance_analyzer = self._data_sources['performance']
            if hasattr(performance_analyzer, 'equity_curve') and performance_analyzer.equity_curve:
                equity_curve = performance_analyzer.equity_curve
                
                # 为每个交易的股票生成模拟K线
                symbols = ['00001.HK', '00002.HK', '00003.HK']  # 模拟股票代码
                
                for i, symbol in enumerate(symbols):
                    if len(equity_curve) > 10:  # 确保有足够的数据点
                        # 基于权益曲线生成模拟价格走势
                        base_price = 40 + i * 5  # 不同股票的基础价格
                        
                        timestamps = [ts for ts, _ in equity_curve[::5]]  # 每5个点取1个，减少数据量
                        prices = []
                        
                        for j, (ts, equity) in enumerate(equity_curve[::5]):
                            # 基于权益变化生成价格波动
                            if j == 0:
                                price = base_price
                            else:
                                prev_equity = equity_curve[::5][j-1][1] if j > 0 else equity
                                equity_change = (equity - prev_equity) / prev_equity * 100 if prev_equity > 0 else 0
                                price_change = equity_change * 0.1  # 放大价格波动
                                price = prices[-1] * (1 + price_change / 100)
                            prices.append(price)
                        
                        # 生成OHLC数据
                        opens = prices[:-1] + [prices[-1]] if len(prices) > 1 else prices
                        closes = prices
                        highs = [p * 1.02 for p in prices]  # 高点比收盘价高2%
                        lows = [p * 0.98 for p in prices]   # 低点比收盘价低2%
                        
                        mock_data[symbol] = {
                            'timestamps': timestamps,
                            'open': opens,
                            'high': highs,
                            'low': lows,
                            'close': closes
                        }
        
        return mock_data
    
    def _optimize_factor_data(self, factor_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        优化因子数据以便可视化
        1. 减少数据点数量（采样）- IC数据除外
        2. 过滤无效数据点
        3. 只保留交易时间的数据
        """
        if not factor_data or 'aggregated' not in factor_data:
            return factor_data
        
        # 获取汇总数据
        aggregated = factor_data['aggregated']
        timestamps = aggregated.get('timestamps', [])
        ic_values = aggregated.get('ic_values', [])
        rank_ic_values = aggregated.get('rank_ic_values', [])
        factor_values = aggregated.get('factor_values', [])
        forward_returns = aggregated.get('forward_returns', [])
        
        if not timestamps:
            return factor_data
        
        # IC数据不采样，保留所有数据点
        sample_interval = 1  # 不采样
        
        sampled_indices = list(range(0, len(timestamps), sample_interval))
        # 确保包含最后一个点
        if sampled_indices[-1] != len(timestamps) - 1:
            sampled_indices.append(len(timestamps) - 1)
        
        # 采样数据
        sampled_data = {
            'timestamps': [timestamps[i] for i in sampled_indices],
            'factor_values': [factor_values[i] if i < len(factor_values) else 0 for i in sampled_indices],
            'forward_returns': [forward_returns[i] if i < len(forward_returns) else 0 for i in sampled_indices],
            'ic_values': [ic_values[i] if i < len(ic_values) else 0 for i in sampled_indices],
            'rank_ic_values': [rank_ic_values[i] if i < len(rank_ic_values) else 0 for i in sampled_indices]
        }

        # 调试输出
        factor_name = factor_data.get('factor_name', 'unknown')
        print(f"📊 report_manager {factor_name} 数据聚合:")
        print(f"   原始factor_values长度: {len(factor_values)}")
        print(f"   采样后factor_values长度: {len(sampled_data['factor_values'])}")
        if sampled_data['factor_values']:
            print(f"   采样后factor_values前3个: {sampled_data['factor_values'][:3]}")
        else:
            print(f"   ⚠️ 采样后factor_values为空")
        
        # 优化by_symbol数据
        optimized_by_symbol = {}
        if 'by_symbol' in factor_data:
            # 检查数据频率，分钟级数据不采样
            data_frequency = self._report_config.get('data_frequency', '1d')

            for symbol, symbol_data in factor_data['by_symbol'].items():
                symbol_timestamps = symbol_data.get('timestamps', [])
                if not symbol_timestamps:
                    continue

                # 分钟级数据不采样，保留所有数据点
                if data_frequency == '1min':
                    optimized_by_symbol[symbol] = symbol_data.copy()
                else:
                    # 其他频率进行采样
                    symbol_interval = max(1, len(symbol_timestamps) // 100)
                    symbol_indices = list(range(0, len(symbol_timestamps), symbol_interval))
                    if symbol_indices and symbol_indices[-1] != len(symbol_timestamps) - 1:
                        symbol_indices.append(len(symbol_timestamps) - 1)

                    optimized_by_symbol[symbol] = {
                        'timestamps': [symbol_timestamps[i] for i in symbol_indices],
                        'factor_values': [symbol_data.get('factor_values', [])[i] if i < len(symbol_data.get('factor_values', [])) else 0 for i in symbol_indices],
                        'ic_values': [symbol_data.get('ic_values', [])[i] if i < len(symbol_data.get('ic_values', [])) else 0 for i in symbol_indices],
                        'rank_ic_values': [symbol_data.get('rank_ic_values', [])[i] if i < len(symbol_data.get('rank_ic_values', [])) else 0 for i in symbol_indices]
                    }
        
        # 返回优化后的数据
        optimized_factor_data = factor_data.copy()
        optimized_factor_data['aggregated'] = sampled_data
        optimized_factor_data['by_symbol'] = optimized_by_symbol
        
        # 添加优化信息
        optimized_factor_data['optimization_info'] = {
            'original_points': len(timestamps),
            'sampled_points': len(sampled_data['timestamps']),
            'sampling_ratio': len(sampled_data['timestamps']) / len(timestamps) if timestamps else 0,
            'sample_interval': sample_interval
        }
        
        return optimized_factor_data
    
    def _generate_embedded_html_report(self, data: Dict[str, Any], html_path: str) -> None:
        """生成内嵌数据的HTML报告"""
        
        try:
            print("📊 使用HTML图表生成报告...")
            from .report_generator import generate_html_report
            generate_html_report(data, html_path)
            print(f"🎨 HTML报告已生成: {html_path}")
        except Exception as e:
            print(f"❌ 报告生成失败: {e}")
            # 降级到基础版本
            self._generate_basic_html_report(data, html_path)
    
    def _generate_basic_html_report(self, data: Dict[str, Any], html_path: str) -> None:
        """生成基础HTML报告（降级版本）"""
        basic_template = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>量化交易回测报告</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/chartjs-adapter-date-fns/dist/chartjs-adapter-date-fns.bundle.min.js"></script>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }

        body {
            font-family: 'Microsoft YaHei', Arial, sans-serif;
            background: #f5f6fa;
            color: #333;
        }

        .container {
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
        }

        .header {
            text-align: center;
            margin-bottom: 30px;
            padding: 20px;
            background: white;
            border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }

        .chart-section {
            background: white;
            margin-bottom: 30px;
            padding: 20px;
            border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }

        .chart-title {
            font-size: 18px;
            font-weight: bold;
            margin-bottom: 20px;
            color: #2c3e50;
            border-left: 4px solid #3498db;
            padding-left: 15px;
        }

        .chart-container {
            position: relative;
            height: 300px;
            margin-bottom: 20px;
        }

        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
            gap: 15px;
            margin-top: 20px;
        }

        .stat-item {
            background: #f8f9fa;
            padding: 12px;
            border-radius: 8px;
            text-align: center;
        }

        .stat-value {
            font-size: 20px;
            font-weight: bold;
            margin-bottom: 5px;
        }

        .stat-label {
            color: #666;
            font-size: 12px;
        }

        .positive { color: #27ae60; }
        .negative { color: #e74c3c; }
        .neutral { color: #3498db; }

        .report-info {
            background: #e8f4fd;
            padding: 15px;
            border-radius: 8px;
            margin-bottom: 20px;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>量化交易回测报告</h1>
            <p>内嵌数据报告 - 生成时间: {{GENERATION_TIME}}</p>
        </div>

        <div class="report-info">
            <strong>报告模式:</strong> {{REPORT_MODE}} | 
            <strong>版本:</strong> {{REPORT_VERSION}} |
            <strong>数据源:</strong> {{DATA_SOURCES}} 个
        </div>

        <!-- 权益曲线 -->
        <div class="chart-section" id="equity-section">
            <div class="chart-title">📈 组合净值曲线</div>
            <div class="chart-container">
                <canvas id="equity-chart"></canvas>
            </div>
            <div class="stats-grid" id="equity-stats"></div>
        </div>

        <!-- 因子图表 -->
        <div id="factor-charts"></div>
    </div>

    <script>
        // 内嵌的报告数据
        const REPORT_DATA = {{REPORT_DATA}};
        
        let charts = [];

        // 创建权益曲线图
        function createEquityChart(equityData) {
            if (!equityData || !equityData.timestamps || !equityData.values) {
                console.log("⚠️ 没有权益曲线数据");
                document.getElementById('equity-section').style.display = 'none';
                return;
            }

            const ctx = document.getElementById('equity-chart').getContext('2d');

            // 过滤有效的数据点，排除NaN值和undefined值
            const chartData = equityData.timestamps
                .map((timestamp, index) => ({
                    x: new Date(timestamp),
                    y: equityData.values[index]
                }))
                .filter(point => !isNaN(point.y) && point.y !== null && point.y !== undefined);

            const chart = new Chart(ctx, {
                type: 'line',
                data: {
                    datasets: [{
                        label: '组合净值',
                        data: chartData,
                        borderColor: '#3498db',
                        backgroundColor: 'rgba(52, 152, 219, 0.1)',
                        borderWidth: 2,
                        fill: true,
                        tension: 0.1
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    scales: {
                        x: {
                            type: 'time',
                            title: {
                                display: true,
                                text: '时间'
                            }
                        },
                        y: {
                            title: {
                                display: true,
                                text: '净值 (¥)'
                            },
                            ticks: {
                                callback: function(value) {
                                    return '¥' + value.toLocaleString();
                                }
                            }
                        }
                    },
                    plugins: {
                        legend: {
                            display: false
                        }
                    }
                }
            });

            charts.push(chart);

            // 计算统计数据
            const initialValue = equityData.values[0];
            const finalValue = equityData.values[equityData.values.length - 1];
            const totalReturn = ((finalValue - initialValue) / initialValue) * 100;
            const maxValue = Math.max(...equityData.values);
            const minValue = Math.min(...equityData.values);
            const maxDrawdown = ((maxValue - minValue) / maxValue) * 100;

            document.getElementById('equity-stats').innerHTML = `
                <div class="stat-item">
                    <div class="stat-value ${totalReturn >= 0 ? 'positive' : 'negative'}">${totalReturn.toFixed(2)}%</div>
                    <div class="stat-label">总收益率</div>
                </div>
                <div class="stat-item">
                    <div class="stat-value">¥${initialValue.toLocaleString()}</div>
                    <div class="stat-label">初始净值</div>
                </div>
                <div class="stat-item">
                    <div class="stat-value">¥${finalValue.toLocaleString()}</div>
                    <div class="stat-label">最终净值</div>
                </div>
                <div class="stat-item">
                    <div class="stat-value negative">${maxDrawdown.toFixed(2)}%</div>
                    <div class="stat-label">最大回撤</div>
                </div>
                <div class="stat-item">
                    <div class="stat-value neutral">${equityData.values.length}</div>
                    <div class="stat-label">数据点数</div>
                </div>
            `;
        }

        // 创建因子图表 - 增强版
        function createFactorCharts(factorsData) {
            console.log('📊 开始创建因子图表...', factorsData);
            
            if (!factorsData || Object.keys(factorsData).length === 0) {
                console.log("⚠️ 没有因子数据");
                document.getElementById('factor-charts').innerHTML = '<div class="chart-section"><p>⚠️ 没有可用的因子数据</p></div>';
                return;
            }

            const factorChartsContainer = document.getElementById('factor-charts');
            factorChartsContainer.innerHTML = '';

            const colors = ['#e74c3c', '#27ae60', '#f39c12', '#9b59b6', '#1abc9c'];
            let colorIndex = 0;
            let successCount = 0;

            Object.keys(factorsData).forEach((factorKey) => {
                try {
                    const factorData = factorsData[factorKey];
                    console.log(`🔍 处理因子: ${factorKey}`, {
                        hasAggregated: !!factorData.aggregated,
                        hasBySymbol: !!factorData.by_symbol,
                        dataPoints: factorData.aggregated?.timestamps?.length || 0,
                        icValues: factorData.aggregated?.ic_values?.length || 0
                    });
                    
                    // 检查数据结构
                    if (!factorData.aggregated) {
                        console.log(`⚠️ ${factorKey}: 缺少aggregated数据`);
                        return;
                    }
                    
                    const aggregatedData = factorData.aggregated;
                    if (!aggregatedData.timestamps || !aggregatedData.ic_values) {
                        console.log(`⚠️ ${factorKey}: 缺少必要数据字段`);
                        return;
                    }
                    
                    if (aggregatedData.timestamps.length === 0) {
                        console.log(`⚠️ ${factorKey}: 数据为空`);
                        return;
                    }

                    // 创建图表容器
                    const summaryDiv = document.createElement('div');
                    summaryDiv.className = 'chart-section';
                    summaryDiv.innerHTML = `
                        <div class="chart-title">📊 ${factorKey} 因子IC时间序列 (${aggregatedData.timestamps.length}个数据点)</div>
                        <div class="chart-container">
                            <canvas id="factor-summary-${factorKey}"></canvas>
                        </div>
                        <div class="stats-grid">
                            <div class="stat-item">
                                <div class="stat-value">${aggregatedData.ic_values.filter(v => v > 0).length}</div>
                                <div class="stat-label">正IC次数</div>
                            </div>
                            <div class="stat-item">
                                <div class="stat-value">${(aggregatedData.ic_values.reduce((a,b) => a+b, 0) / aggregatedData.ic_values.length).toFixed(4)}</div>
                                <div class="stat-label">平均IC</div>
                            </div>
                            <div class="stat-item">
                                <div class="stat-value">${Math.max(...aggregatedData.ic_values).toFixed(4)}</div>
                                <div class="stat-label">最大IC</div>
                            </div>
                        </div>
                    `;
                    factorChartsContainer.appendChild(summaryDiv);
                    
                    // 等待DOM更新
                    setTimeout(() => {
                        try {
                            // 创建图表
                            const canvas = document.getElementById(`factor-summary-${factorKey}`);
                            if (!canvas) {
                                console.error(`⚠️ 找不到canvas: factor-summary-${factorKey}`);
                                return;
                            }
                            
                            const summaryCtx = canvas.getContext('2d');
                            
                            // 过滤和准备数据
                            const summaryChartData = aggregatedData.timestamps
                                .map((timestamp, index) => ({
                                    x: new Date(timestamp),
                                    y: aggregatedData.ic_values[index]
                                }))
                                .filter(point => {
                                    const isValid = !isNaN(point.y) && point.y !== null && isFinite(point.y);
                                    return isValid;
                                });
                            
                            console.log(`📈 ${factorKey}图表数据:`, {
                                原始点数: aggregatedData.timestamps.length,
                                有效点数: summaryChartData.length,
                                样本数据: summaryChartData.slice(0, 3)
                            });
                            
                            if (summaryChartData.length === 0) {
                                summaryDiv.innerHTML += '<p style="color: red; text-align: center;">⚠️ 没有有效的数据点</p>';
                                return;
                            }
                            
                            // 创建图表
                            const chart = new Chart(summaryCtx, {
                    type: 'line',
                    data: {
                        datasets: [{
                            label: `${factorKey} IC时间序列`,
                            data: summaryChartData,
                            borderColor: colors[colorIndex % colors.length],
                            backgroundColor: colors[colorIndex % colors.length] + '20',
                            borderWidth: 3,
                            fill: false,
                            tension: 0.1
                        }]
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: false,
                        scales: {
                            x: {
                                type: 'time',
                                time: {
                                    unit: 'hour',
                                    displayFormats: {
                                        hour: 'MM-dd HH:mm'
                                    }
                                },
                                title: {
                                    display: true,
                                    text: '时间'
                                },
                                adapters: {
                                    date: {
                                        locale: 'zh'
                                    }
                                }
                            },
                            y: {
                                title: {
                                    display: true,
                                    text: 'IC值'
                                },
                                grid: {
                                    color: function(context) {
                                        return context.tick.value === 0 ? '#666' : 'rgba(0,0,0,0.1)';
                                    }
                                }
                            }
                        },
                        plugins: {
                            legend: {
                                display: false
                            }
                        }
                    }
                });
                
                // 为每个股票创建独立图表
                const symbolsDiv = document.createElement('div');
                symbolsDiv.className = 'chart-section';
                symbolsDiv.innerHTML = `
                    <div class="chart-title">📈 ${factorKey} 因子值时间序列（分股票）</div>
                    <div class="chart-container">
                        <canvas id="factor-symbols-${factorKey}"></canvas>
                    </div>
                    <div class="stats-grid" id="factor-stats-${factorKey}"></div>
                `;
                factorChartsContainer.appendChild(symbolsDiv);
                
                // 创建分股票图表
                const symbolsCtx = document.getElementById(`factor-symbols-${factorKey}`).getContext('2d');
                const datasets = [];
                let datasetColorIndex = 0;
                
                Object.keys(factorData.by_symbol).forEach(symbol => {
                    const symbolData = factorData.by_symbol[symbol];
                    
                    // 过滤有效的数据点，排除NaN值
                    const chartData = symbolData.timestamps
                        .map((timestamp, index) => ({
                            x: new Date(timestamp),
                            y: symbolData.factor_values[index]
                        }))
                        .filter(point => !isNaN(point.y) && point.y !== null && point.y !== undefined);
                    
                    // 只添加有数据的系列
                    if (chartData.length > 0) {
                        datasets.push({
                            label: `${symbol}`,
                            data: chartData,
                            borderColor: colors[datasetColorIndex % colors.length],
                            backgroundColor: colors[datasetColorIndex % colors.length] + '20',
                            borderWidth: 2,
                            fill: false,
                            tension: 0.1
                        });
                        datasetColorIndex++;
                    }
                });

                new Chart(symbolsCtx, {
                    type: 'line',
                    data: { datasets },
                    options: {
                        responsive: true,
                        maintainAspectRatio: false,
                        scales: {
                            x: {
                                type: 'time',
                                time: {
                                    unit: 'hour',
                                    displayFormats: {
                                        hour: 'MM-dd HH:mm'
                                    }
                                },
                                title: {
                                    display: true,
                                    text: '时间'
                                }
                            },
                            y: {
                                title: {
                                    display: true,
                                    text: '因子值'
                                }
                            }
                        }
                    }
                });
                colorIndex++;

                // 显示因子统计
                const currentStats = factorData.current_statistics || {};
                const icMean = currentStats.ic_mean || 0;
                
                document.getElementById(`factor-stats-${factorKey}`).innerHTML = `
                    <div class="stat-item">
                        <div class="stat-value ${icMean >= 0 ? 'positive' : 'negative'}">${icMean.toFixed(4)}</div>
                        <div class="stat-label">平均IC</div>
                    </div>
                    <div class="stat-item">
                        <div class="stat-value">${((currentStats.ic_hit_rate || 0) * 100).toFixed(1)}%</div>
                        <div class="stat-label">IC胜率</div>
                    </div>
                    <div class="stat-item">
                        <div class="stat-value ${(currentStats.icir || 0) >= 0 ? 'positive' : 'negative'}">${(currentStats.icir || 0).toFixed(3)}</div>
                        <div class="stat-label">ICIR</div>
                    </div>
                    <div class="stat-item">
                        <div class="stat-value neutral">${currentStats.valid_pairs || 0}</div>
                        <div class="stat-label">数据点数</div>
                    </div>
                    <div class="stat-item">
                        <div class="stat-value neutral">${factorData.data_quality ? factorData.data_quality.unique_symbols : 0}</div>
                        <div class="stat-label">股票数量</div>
                    </div>
                `;
            });
        }

        // 初始化页面
        function init() {
            console.log("📊 开始初始化报告...");
            console.log("数据:", REPORT_DATA);

            // 创建权益曲线图
            if (REPORT_DATA.performance && REPORT_DATA.performance.equity_curve) {
                createEquityChart(REPORT_DATA.performance.equity_curve);
            }

            // 创建因子图表
            if (REPORT_DATA.factors) {
                createFactorCharts(REPORT_DATA.factors);
            }

            console.log("✅ 报告初始化完成");
        }

        // 页面加载完成后初始化
        document.addEventListener('DOMContentLoaded', init);
    </script>
</body>
</html>"""

        # 替换模板中的占位符 - 统一的NaN处理
        def handle_nan_for_html(obj):
            """处理NaN值，将其转换为null"""
            import math
            if isinstance(obj, float) and math.isnan(obj):
                return None
            return obj
        
        html_content = html_template.replace('{{REPORT_DATA}}', 
                                           json.dumps(data, ensure_ascii=False, default=handle_nan_for_html))
        html_content = html_content.replace('{{GENERATION_TIME}}', data['report_info']['generated_at'])
        html_content = html_content.replace('{{REPORT_MODE}}', data['report_info']['mode'])
        html_content = html_content.replace('{{REPORT_VERSION}}', data['report_info']['version'])
        html_content = html_content.replace('{{DATA_SOURCES}}', str(len(self._data_sources)))

        # 写入HTML文件
        with open(html_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        print(f"🎨 内嵌HTML报告已生成: {html_path}")
    
    def _prepare_visualization_data(self, report_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        为可视化准备优化的数据结构
        
        Args:
            report_data: 原始报告数据
            
        Returns:
            可视化友好的数据结构
        """
        viz_data = {
            'charts_ready': True,
            'data_summary': {
                'total_data_points': 0,
                'time_range': {},
                'available_charts': []
            }
        }
        
        # 权益曲线数据
        if 'performance' in report_data and 'equity_curve' in report_data['performance']:
            equity_data = report_data['performance']['equity_curve']
            viz_data['equity_curve'] = {
                'timestamps': equity_data['timestamps'],
                'values': equity_data['values'],
                'chart_type': 'line',
                'title': '权益曲线',
                'x_axis': '时间',
                'y_axis': '组合价值'
            }
            viz_data['data_summary']['available_charts'].append('equity_curve')
        
        # 收益率分布
        if 'performance' in report_data and 'returns_statistics' in report_data['performance']:
            returns_data = report_data['performance']['returns_statistics']
            if 'daily_returns' in returns_data:
                viz_data['returns_distribution'] = {
                    'data': returns_data['daily_returns'],
                    'chart_type': 'histogram',
                    'title': '日收益率分布',
                    'x_axis': '收益率',
                    'y_axis': '频次'
                }
                viz_data['data_summary']['available_charts'].append('returns_distribution')
        
        # 因子IC时间序列
        if 'factor_analysis' in report_data:
            factor_charts = {}
            for factor_name, factor_data in report_data['factor_analysis'].items():
                if 'timeseries' in factor_data:
                    ts_data = factor_data['timeseries']
                    if ts_data['ic_values']:
                        factor_charts[f'{factor_name}_ic'] = {
                            'timestamps': ts_data['timestamps'],
                            'ic_values': ts_data['ic_values'],
                            'chart_type': 'line',
                            'title': f'{factor_data["factor_name"]} IC时间序列',
                            'x_axis': '时间',
                            'y_axis': 'IC值'
                        }
            
            if factor_charts:
                viz_data['factor_ic_series'] = factor_charts
                viz_data['data_summary']['available_charts'].extend(factor_charts.keys())
        
        return viz_data
    
    def export_for_visualization(self) -> str:
        """
        导出专门用于可视化的轻量级数据文件
        
        Returns:
            可视化数据文件路径
        """
        timestamp = datetime.now().strftime(self._report_config['timestamp_format'])
        viz_filename = f"visualization_data_{self.mode.value}_{timestamp}.json"
        viz_path = os.path.join(self.reports_dir, viz_filename)
        
        # 只收集可视化需要的核心数据
        viz_data = {}
        
        # 性能数据精简版
        if 'performance' in self._data_sources:
            performance_analyzer = self._data_sources['performance']
            if isinstance(performance_analyzer, PerformanceAnalyzer):
                full_report = performance_analyzer.generate_performance_report()
                viz_data['performance'] = {
                    'equity_curve': full_report.get('equity_curve', {}),
                    'key_metrics': {
                        'total_return_pct': full_report['performance_metrics']['total_return_pct'],
                        'sharpe_ratio': full_report['performance_metrics']['sharpe_ratio'],
                        'max_drawdown_pct': full_report['performance_metrics']['max_drawdown_pct'],
                        'win_rate': full_report['performance_metrics']['win_rate']
                    }
                }
        
        # 因子数据精简版
        factor_viz_data = {}
        for name, source in self._data_sources.items():
            if 'factor' in name and hasattr(source, 'export_timeseries_data'):
                full_factor_data = source.export_timeseries_data()
                factor_viz_data[name] = {
                    'factor_name': full_factor_data['factor_name'],
                    'ic_summary': {
                        'ic_mean': full_factor_data['current_statistics']['ic_mean'],
                        'ic_hit_rate': full_factor_data['current_statistics']['ic_hit_rate'],
                        'icir': full_factor_data['current_statistics']['icir']
                    },
                    'timeseries': {
                        'timestamps': full_factor_data['timeseries']['timestamps'][::10],  # 抽样降低数据量
                        'ic_values': full_factor_data['timeseries']['ic_values'][::10],
                        'factor_values': full_factor_data['timeseries']['factor_values'][::10]
                    }
                }
        
        if factor_viz_data:
            viz_data['factors'] = factor_viz_data
        
        # 添加图表配置
        viz_data['chart_configs'] = self._get_chart_configs()
        
        # 导出
        with open(viz_path, 'w', encoding='utf-8') as f:
            json.dump(viz_data, f, indent=2, ensure_ascii=False)
        
        return viz_path
    
    def _get_chart_configs(self) -> Dict[str, Any]:
        """获取图表配置"""
        return {
            'equity_curve': {
                'type': 'line',
                'title': '权益曲线',
                'x_field': 'timestamps',
                'y_field': 'values',
                'color': '#1f77b4'
            },
            'ic_series': {
                'type': 'line',
                'title': 'IC时间序列',
                'x_field': 'timestamps', 
                'y_field': 'ic_values',
                'color': '#ff7f0e'
            },
            'returns_histogram': {
                'type': 'histogram',
                'title': '收益率分布',
                'bins': 50,
                'color': '#2ca02c'
            }
        }
    
    def get_report_summary(self) -> Dict[str, Any]:
        """获取报告摘要"""
        return {
            'mode': self.mode.value,
            'reports_directory': self.reports_dir,
            'registered_sources': len(self._data_sources),
            'data_sources': list(self._data_sources.keys()),
            'config': self._report_config
        }
    
    def _collect_current_positions(self) -> Dict[str, Any]:
        """收集当前持仓信息"""
        positions = {}
        
        # 从投资组合管理器获取当前持仓
        if 'portfolio' in self._data_sources:
            portfolio_manager = self._data_sources['portfolio']
            
            # 获取活跃持仓
            if hasattr(portfolio_manager, 'position_tracker'):
                active_positions = portfolio_manager.position_tracker.get_active_positions()
                for symbol, position in active_positions.items():
                    positions[symbol] = {
                        'quantity': position.quantity,
                        'avg_cost': getattr(position, 'avg_price', 0.0),
                        'market_value': getattr(position, 'market_value', 0.0),
                        'unrealized_pnl': getattr(position, 'unrealized_pnl', 0.0)
                    }
        
        return positions
    
    def _collect_latest_prices(self) -> Dict[str, float]:
        """收集最新价格信息"""
        latest_prices = {}
        
        # 从投资组合管理器获取最新价格（更可靠）
        if 'portfolio' in self._data_sources:
            portfolio_manager = self._data_sources['portfolio']
            
            # 获取市场价格缓存
            if hasattr(portfolio_manager, 'market_prices'):
                latest_prices.update(portfolio_manager.market_prices)
        
        # 备用：从数据引擎获取最新价格
        if not latest_prices and 'data_engine' in self._data_sources:
            data_engine = self._data_sources['data_engine']
            
            # 尝试获取最新价格
            if hasattr(data_engine, 'get_latest_price'):
                # 获取所有交易过的股票代码
                if hasattr(data_engine, 'get_available_symbols'):
                    symbols = data_engine.get_available_symbols()
                    for symbol in symbols:
                        try:
                            price = data_engine.get_latest_price(symbol)
                            if price is not None:
                                latest_prices[symbol] = float(price)
                        except Exception:
                            pass
            
            # 或者从历史数据的最后一个点获取
            elif hasattr(data_engine, '_historical_data'):
                historical_data = data_engine._historical_data
                for symbol, data_list in historical_data.items():
                    if data_list and len(data_list) > 0:
                        latest_data = data_list[-1]  # 最后一个数据点
                        if hasattr(latest_data, 'close'):
                            latest_prices[symbol] = float(latest_data.close)
                        elif hasattr(latest_data, 'price'):
                            latest_prices[symbol] = float(latest_data.price)
        
        return latest_prices