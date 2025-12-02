#!/usr/bin/env python3
"""
数据聚合器 - 将分钟级数据聚合为日级数据 (使用Polars)
"""

import polars as pl
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
import numpy as np

class DataAggregator:
    """数据聚合器 - 使用Polars进行高性能时间序列数据聚合"""
    
    def __init__(self):
        self.supported_frequencies = ['1min', '1h', '4h', '1d', '1w', '1mo']
        # Polars 频率映射
        self.polars_freq_map = {
            '1min': '1m',  # 1分钟
            '1h': '1h',    # 1小时
            '4h': '4h',    # 4小时
            '1d': '1d',    # 1天
            '1w': '1w',    # 1周
            '1mo': '1mo'   # 1月
        }

    def _get_polars_freq(self, target_freq: str) -> str:
        """将我们的频率格式转换为Polars支持的格式"""
        return self.polars_freq_map.get(target_freq, target_freq)

    def _validate_and_clean_timestamps(self, timestamps):
        """验证和清理时间戳数据"""
        if not timestamps:
            return []
        
        cleaned_timestamps = []
        current_time = datetime.now().timestamp()
        min_valid_timestamp = datetime(1970, 1, 1).timestamp()
        max_valid_timestamp = datetime(2050, 12, 31).timestamp()
        
        # Debug: 检查是否有非常大的时间戳
        very_large_timestamps = [ts for ts in timestamps if isinstance(ts, (int, float)) and ts > 1e15]
        if very_large_timestamps:
            print(f"🚨 发现超大时间戳: {very_large_timestamps[:3]}...")
        
        for ts in timestamps:
            try:
                # 处理不同的时间戳格式
                if isinstance(ts, (int, float)):
                    # 检查是否是微秒时间戳 (更大的数字)
                    if ts > 1e15:  # 微秒级时间戳
                        ts = ts / 1e6
                    # 检查是否是毫秒时间戳
                    elif ts > 1e12:  # 毫秒级时间戳
                        ts = ts / 1000
                    
                    # 验证时间戳范围
                    if min_valid_timestamp <= ts <= max_valid_timestamp:
                        cleaned_timestamps.append(int(ts))
                    else:
                        try:
                            year = datetime.fromtimestamp(ts).year if ts > 0 else 'invalid'
                        except:
                            year = f"invalid_ts_{ts}"
                        print(f"⚠️ 跳过无效时间戳: {ts} (年份: {year})")
                        continue
                elif isinstance(ts, str):
                    # 尝试解析字符串时间戳
                    dt = datetime.fromisoformat(ts.replace('Z', '+00:00'))
                    cleaned_timestamps.append(int(dt.timestamp()))
                else:
                    print(f"⚠️ 跳过未知时间戳格式: {type(ts)} - {ts}")
                    continue
                    
            except Exception as e:
                print(f"⚠️ 时间戳解析错误: {ts} - {e}")
                continue
        
        if len(cleaned_timestamps) != len(timestamps):
            print(f"⚠️ 时间戳清理: {len(timestamps)} -> {len(cleaned_timestamps)} 个有效时间戳")
        
        return cleaned_timestamps
    
    def aggregate_kline_data(self, minute_data: List[Dict], target_freq: str = '1d') -> List[Dict]:
        """
        聚合K线数据到指定时间频率

        Args:
            minute_data: 分钟级K线数据 [{'time': timestamp, 'open': float, ...}]
            target_freq: 目标频率 ('1min'=分钟, '1h'=小时, '4h'=4小时, '1d'=日, '1w'=周, '1mo'=月)

        Returns:
            聚合后的K线数据
        """
        if not minute_data or len(minute_data) == 0:
            return []

        # 如果目标频率是1分钟，直接返回原始数据
        if target_freq == '1min':
            return minute_data
        
        try:
            # 清理时间戳数据
            cleaned_data = []
            for item in minute_data:
                if 'time' in item:
                    cleaned_timestamps = self._validate_and_clean_timestamps([item['time']])
                    if cleaned_timestamps:
                        item_copy = item.copy()
                        item_copy['time'] = cleaned_timestamps[0]
                        cleaned_data.append(item_copy)
            
            if not cleaned_data:
                print("⚠️ K线数据清理后为空")
                return []
            
            # 创建Polars DataFrame
            df = pl.DataFrame(cleaned_data)
            
            # 转换时间戳为datetime，添加错误处理
            df = df.with_columns([
                pl.from_epoch(pl.col("time"), time_unit="s").alias("datetime")
            ]).sort("datetime")  # 确保按时间排序
            
        except Exception as e:
            print(f"⚠️ K线数据预处理失败: {e}")
            return []
        
        # 按时间聚合K线数据
        aggregated = df.group_by_dynamic(
            "datetime",
            every=self._get_polars_freq(target_freq),
            period=self._get_polars_freq(target_freq),
            closed="left"
        ).agg([
            pl.col("open").first().alias("open"),        # 开盘价：第一个值
            pl.col("high").max().alias("high"),          # 最高价：最大值
            pl.col("low").min().alias("low"),            # 最低价：最小值
            pl.col("close").last().alias("close"),       # 收盘价：最后一个值
            pl.col("volume").sum().alias("volume")       # 成交量：求和
        ]).filter(
            # 过滤掉空数据
            pl.col("open").is_not_null()
        ).sort("datetime")
        
        # 转换回目标格式
        result = []
        try:
            for row in aggregated.iter_rows(named=True):
                # 安全地处理datetime转换
                dt = row['datetime']
                if dt is not None:
                    timestamp = int(dt.timestamp())
                    # 验证时间戳合理性
                    if 0 < timestamp < 4102444800:  # 1970-2100年范围
                        result.append({
                            'time': timestamp,
                            'open': round(float(row['open']), 2),
                            'high': round(float(row['high']), 2),
                            'low': round(float(row['low']), 2),
                            'close': round(float(row['close']), 2),
                            'volume': int(row['volume'])
                        })
        except Exception as e:
            print(f"⚠️ K线数据行迭代失败: {e}")
            return []
        
        return result
    
    def aggregate_equity_curve(self, minute_equity: Dict, target_freq: str = '1d') -> Dict:
        """
        聚合权益曲线数据
        
        Args:
            minute_equity: 分钟级权益数据 {'timestamps': [...], 'values': [...]}
            target_freq: 目标频率
            
        Returns:
            聚合后的权益数据
        """
        if not minute_equity or not minute_equity.get('timestamps'):
            return {'timestamps': [], 'values': []}
        
        try:
            # 验证和清理时间戳
            original_timestamps = minute_equity['timestamps']
            original_values = minute_equity['values']
            
            cleaned_timestamps = self._validate_and_clean_timestamps(original_timestamps)
            if not cleaned_timestamps:
                print("⚠️ 权益曲线时间戳清理后为空")
                return {'timestamps': [], 'values': []}
            
            # 确保values和timestamps长度一致
            if len(cleaned_timestamps) != len(original_timestamps):
                # 重新匹配有效的values
                cleaned_values = []
                cleaned_ts_set = set(cleaned_timestamps)
                for i, orig_ts in enumerate(original_timestamps):
                    # 检查清理后的时间戳
                    if orig_ts in cleaned_ts_set or (orig_ts > 1e12 and orig_ts/1000 in cleaned_ts_set):
                        if i < len(original_values):
                            cleaned_values.append(original_values[i])
                
                if len(cleaned_values) != len(cleaned_timestamps):
                    cleaned_values = original_values[:len(cleaned_timestamps)]
            else:
                cleaned_values = original_values
            
            # 创建Polars DataFrame
            df = pl.DataFrame({
                'timestamp': cleaned_timestamps,
                'value': cleaned_values
            }).with_columns([
                pl.from_epoch(pl.col("timestamp"), time_unit="s").alias("datetime")
            ]).sort("datetime")  # 确保按时间排序
            
        except Exception as e:
            print(f"⚠️ 权益曲线数据预处理失败: {e}")
            return {'timestamps': [], 'values': []}
        
        # 特殊处理：保留第一个数据点（初始资金）
        first_row = df.head(1)

        # 按时间聚合：取每个周期的最后值（收盘权益）
        aggregated = df.group_by_dynamic(
            "datetime",
            every=self._get_polars_freq(target_freq),
            closed="left"
        ).agg([
            pl.col("value").last().alias("value")
        ]).filter(
            pl.col("value").is_not_null()
        ).sort("datetime")

        # 确保第一个数据点是原始的初始资金
        if len(first_row) > 0 and len(aggregated) > 0:
            first_ts = first_row['datetime'][0]
            first_val = first_row['value'][0]
            agg_first_ts = aggregated['datetime'][0]

            # 如果聚合后第一个时间点不是原始第一个时间点，插入原始第一个点
            if first_ts < agg_first_ts:
                first_point = pl.DataFrame({
                    'datetime': [first_ts],
                    'value': [first_val]
                })
                aggregated = pl.concat([first_point, aggregated]).sort("datetime")
        
        result = {
            'timestamps': [],
            'values': []
        }

        try:
            for row in aggregated.iter_rows(named=True):
                # 安全地处理datetime转换
                dt = row['datetime']
                if dt is not None:
                    timestamp = int(dt.timestamp())
                    # 验证时间戳合理性
                    if 0 < timestamp < 4102444800:  # 1970-2100年范围
                        result['timestamps'].append(timestamp)
                        result['values'].append(round(float(row['value']), 2))

            # 调试：确认第一个数据点
            if result['values']:
                print(f"    🔧 权益聚合修复: 起始值 ¥{result['values'][0]:,.2f}")
                if abs(result['values'][0] - 1000000.0) > 0.01:
                    print(f"    ⚠️  起始资金偏差: 期望¥1,000,000.00, 实际¥{result['values'][0]:,.2f}")
        except Exception as e:
            print(f"⚠️ 权益曲线行迭代失败: {e}")
            # 返回空结果而不是崩溃
            return {'timestamps': [], 'values': []}
        
        return result
    
    def aggregate_returns(self, minute_returns: Dict, target_freq: str = '1d') -> Dict:
        """
        聚合收益率数据
        
        Args:
            minute_returns: 分钟级收益率 {'timestamps': [...], 'returns': [...], 'cumulative_returns': [...]}
            target_freq: 目标频率
            
        Returns:
            聚合后的收益率数据
        """
        if not minute_returns or not minute_returns.get('timestamps'):
            return {'timestamps': [], 'returns': [], 'cumulative_returns': []}
        
        try:
            # 验证和清理时间戳
            original_timestamps = minute_returns['timestamps']
            cleaned_timestamps = self._validate_and_clean_timestamps(original_timestamps)
            
            if not cleaned_timestamps:
                print("⚠️ 收益率数据时间戳清理后为空")
                return {'timestamps': [], 'returns': [], 'cumulative_returns': []}
            
            # 匹配数据长度
            original_returns = minute_returns['returns']
            original_cumulative = minute_returns.get('cumulative_returns', [])
            
            # 重新对齐数据
            cleaned_returns = original_returns[:len(cleaned_timestamps)]
            cleaned_cumulative = original_cumulative[:len(cleaned_timestamps)] if original_cumulative else []
            
            # 创建Polars DataFrame
            df_data = {
                'timestamp': cleaned_timestamps,
                'returns': cleaned_returns
            }
            if cleaned_cumulative:
                df_data['cumulative_returns'] = cleaned_cumulative
            
            df = pl.DataFrame(df_data).with_columns([
                pl.from_epoch(pl.col("timestamp"), time_unit="s").alias("datetime")
            ]).sort("datetime")  # 确保按时间排序
            
        except Exception as e:
            print(f"⚠️ 收益率数据预处理失败: {e}")
            return {'timestamps': [], 'returns': [], 'cumulative_returns': []}
        
        # 按时间聚合收益率
        if target_freq == '1d':
            # 日级：复合收益率 (1 + r1) * (1 + r2) * ... - 1
            aggregated = df.group_by_dynamic(
                "datetime",
                every=self._get_polars_freq(target_freq),
                closed="left"
            ).agg([
                # 复合收益率计算
                ((pl.col("returns") + 1).product() - 1).alias("returns"),
                pl.col("cumulative_returns").last().alias("cumulative_returns")
            ]).filter(
                pl.col("returns").is_not_null()
            ).sort("datetime")
        else:
            # 其他频率：平均收益率
            aggregated = df.group_by_dynamic(
                "datetime",
                every=self._get_polars_freq(target_freq),
                closed="left"
            ).agg([
                pl.col("returns").mean().alias("returns"),
                pl.col("cumulative_returns").last().alias("cumulative_returns")
            ]).filter(
                pl.col("returns").is_not_null()
            ).sort("datetime")
        
        result = {
            'timestamps': [],
            'returns': [],
            'cumulative_returns': []
        }
        
        try:
            for row in aggregated.iter_rows(named=True):
                # 安全地处理datetime转换
                dt = row['datetime']
                if dt is not None:
                    timestamp = int(dt.timestamp())
                    # 验证时间戳合理性
                    if 0 < timestamp < 4102444800:  # 1970-2100年范围
                        result['timestamps'].append(timestamp)
                        result['returns'].append(round(float(row['returns']), 6))
                        if 'cumulative_returns' in row and row['cumulative_returns'] is not None:
                            result['cumulative_returns'].append(round(float(row['cumulative_returns']), 6))
                        else:
                            result['cumulative_returns'].append(0.0)
        except Exception as e:
            print(f"⚠️ 收益率数据行迭代失败: {e}")
            return {'timestamps': [], 'returns': [], 'cumulative_returns': []}
        
        return result
    
    def aggregate_factor_data(self, minute_factor: Dict, target_freq: str = '1d') -> Dict:
        """
        聚合因子数据
        
        Args:
            minute_factor: 分钟级因子数据
            target_freq: 目标频率
            
        Returns:
            聚合后的因子数据
        """
        if not minute_factor or 'aggregated' not in minute_factor:
            return minute_factor
        
        aggregated_data = minute_factor['aggregated']
        if not aggregated_data.get('timestamps'):
            return minute_factor
        
        try:
            # 验证和清理时间戳
            original_timestamps = aggregated_data['timestamps']
            cleaned_timestamps = self._validate_and_clean_timestamps(original_timestamps)
            
            if not cleaned_timestamps:
                print("⚠️ 因子数据时间戳清理后为空")
                return minute_factor
            
            # 对齐数据长度
            original_ic_values = aggregated_data['ic_values']
            cleaned_ic_values = original_ic_values[:len(cleaned_timestamps)]
            
            # 创建Polars DataFrame
            df_data = {
                'timestamp': cleaned_timestamps,
                'ic_values': cleaned_ic_values
            }

            # 添加rank_ic_values如果存在
            if aggregated_data.get('rank_ic_values'):
                original_rank_ic = aggregated_data['rank_ic_values']
                cleaned_rank_ic = original_rank_ic[:len(cleaned_timestamps)]
                df_data['rank_ic_values'] = cleaned_rank_ic

            # 添加factor_values如果存在
            if aggregated_data.get('factor_values'):
                original_factor_values = aggregated_data['factor_values']
                cleaned_factor_values = original_factor_values[:len(cleaned_timestamps)]
                df_data['factor_values'] = cleaned_factor_values
            
            df = pl.DataFrame(df_data).with_columns([
                pl.from_epoch(pl.col("timestamp"), time_unit="s").alias("datetime")
            ]).sort("datetime")  # 确保按时间排序
            
        except Exception as e:
            print(f"⚠️ 因子数据预处理失败: {e}")
            return minute_factor
        
        # 聚合IC值：使用平均值
        agg_cols = [pl.col("ic_values").mean().alias("ic_values")]
        if 'rank_ic_values' in df_data:
            agg_cols.append(pl.col("rank_ic_values").mean().alias("rank_ic_values"))
        if 'factor_values' in df_data:
            agg_cols.append(pl.col("factor_values").mean().alias("factor_values"))
        
        aggregated = df.group_by_dynamic(
            "datetime",
            every=self._get_polars_freq(target_freq),
            closed="left"
        ).agg(agg_cols).filter(
            pl.col("ic_values").is_not_null()
        ).sort("datetime")
        
        result = minute_factor.copy()
        result_aggregated = {
            'timestamps': [],
            'ic_values': []
        }

        # 处理rank_ic_values
        has_rank_ic = 'rank_ic_values' in df_data
        if has_rank_ic:
            result_aggregated['rank_ic_values'] = []

        # 处理factor_values
        has_factor_values = 'factor_values' in df_data
        if has_factor_values:
            result_aggregated['factor_values'] = []
        
        try:
            for row in aggregated.iter_rows(named=True):
                # 安全地处理datetime转换
                dt = row['datetime']
                if dt is not None:
                    timestamp = int(dt.timestamp())
                    # 验证时间戳合理性
                    if 0 < timestamp < 4102444800:  # 1970-2100年范围
                        result_aggregated['timestamps'].append(timestamp)
                        result_aggregated['ic_values'].append(round(float(row['ic_values']), 6))
                        if has_rank_ic:
                            result_aggregated['rank_ic_values'].append(round(float(row['rank_ic_values']), 6))
                        if has_factor_values:
                            result_aggregated['factor_values'].append(round(float(row['factor_values']), 6))
        except Exception as e:
            print(f"⚠️ 因子数据行迭代失败: {e}")
            # 返回原数据而不是崩溃
            return minute_factor
        
        result['aggregated'] = result_aggregated

        # 处理by_symbol数据 - 对每个股票的因子值进行相同的聚合
        if 'by_symbol' in minute_factor:
            if target_freq == '1min':
                # 分钟级数据不需要聚合，直接复制
                result['by_symbol'] = minute_factor['by_symbol'].copy()
            else:
                # 其他频率需要聚合每个股票的数据
                result['by_symbol'] = {}
                for symbol, symbol_data in minute_factor['by_symbol'].items():
                    if symbol_data.get('timestamps') and symbol_data.get('factor_values'):
                        # 这里可以进行时间聚合，但目前保持原样
                        result['by_symbol'][symbol] = symbol_data.copy()

            # 调试输出
            if result.get('by_symbol'):
                for symbol in list(result['by_symbol'].keys())[:1]:  # 只输出第一个股票的信息
                    symbol_data = result['by_symbol'][symbol]
                    if symbol_data.get('timestamps'):
                        print(f"    • {minute_factor.get('factor_name', 'factor')} - {symbol}: "
                              f"{len(symbol_data['timestamps'])} 个数据点保留")

        # 同样处理timeseries数据
        if 'timeseries' in minute_factor:
            result['timeseries'] = result['aggregated'].copy()

        return result
    
    def aggregate_trades(self, minute_trades: Dict, target_freq: str = '1d') -> Dict:
        """
        聚合交易数据 - 交易数据通常保持原样，但可以按日汇总统计
        
        Args:
            minute_trades: 原始交易数据
            target_freq: 目标频率
            
        Returns:
            处理后的交易数据（通常保持原样）
        """
        # 交易数据通常保持原粒度，因为每笔交易都很重要
        result = minute_trades.copy()
        
        # 可以添加按日统计
        if target_freq == '1d' and minute_trades.get('buy_trades'):
            buy_trades = minute_trades['buy_trades']
            sell_trades = minute_trades.get('sell_trades', [])
            
            if buy_trades or sell_trades:
                # 创建所有交易的DataFrame，并验证时间戳
                all_trades = []
                for trade in buy_trades:
                    cleaned_ts = self._validate_and_clean_timestamps([trade['timestamp']])
                    if cleaned_ts:
                        all_trades.append({
                            'timestamp': cleaned_ts[0],
                            'side': 'buy',
                            'quantity': trade.get('quantity', 0),
                            'symbol': trade.get('symbol', ''),
                            'price': trade.get('price', 0)
                        })
                for trade in sell_trades:
                    cleaned_ts = self._validate_and_clean_timestamps([trade['timestamp']])
                    if cleaned_ts:
                        all_trades.append({
                            'timestamp': cleaned_ts[0],
                            'side': 'sell',
                            'quantity': trade.get('quantity', 0),
                            'symbol': trade.get('symbol', ''),
                            'price': trade.get('price', 0)
                        })
                
                if all_trades:
                    try:
                        df = pl.DataFrame(all_trades).with_columns([
                            pl.from_epoch(pl.col("timestamp"), time_unit="s").alias("datetime")
                        ]).sort("datetime")  # 确保数据按时间排序
                    except Exception as e:
                        print(f"⚠️ 交易数据DataFrame创建失败: {e}")
                        return result
                    
                    # 按日统计
                    daily_stats = df.group_by_dynamic(
                        "datetime",
                        every="1d",
                        closed="left"
                    ).agg([
                        pl.col("side").filter(pl.col("side") == "buy").count().alias("buy_count"),
                        pl.col("side").filter(pl.col("side") == "sell").count().alias("sell_count"),
                        pl.col("quantity").sum().alias("total_volume"),
                        pl.col("symbol").n_unique().alias("symbols_traded")
                    ])
                    
                    result['daily_summary'] = {}
                    try:
                        for row in daily_stats.iter_rows(named=True):
                            dt = row['datetime']
                            if dt is not None:
                                date_str = dt.strftime('%Y-%m-%d')
                                result['daily_summary'][date_str] = {
                                    'buy_count': int(row['buy_count']),
                                    'sell_count': int(row['sell_count']),
                                    'total_volume': int(row['total_volume']),
                                    'symbols_traded': int(row['symbols_traded'])
                                }
                    except Exception as e:
                        print(f"⚠️ 交易统计数据行迭代失败: {e}")
        
        return result

    def aggregate_all_data(self, raw_data: Dict, target_freq: str = '1d') -> Dict:
        """
        聚合所有类型的数据
        
        Args:
            raw_data: 原始报告数据
            target_freq: 目标频率 ('1min'=分钟级, '1h'=小时级, '4h'=4小时级, '1d'=日级)
            
        Returns:
            聚合后的完整报告数据
        """
        result = raw_data.copy()
        
        print(f"🔄 开始使用Polars聚合数据到 {target_freq} 级别...")
        
        # 聚合绩效数据
        if 'performance' in raw_data:
            perf = raw_data['performance']
            print("  📊 聚合绩效数据...")
            
            if 'equity_curve' in perf:
                original_count = len(perf['equity_curve'].get('timestamps', []))
                result['performance']['equity_curve'] = self.aggregate_equity_curve(
                    perf['equity_curve'], target_freq
                )
                new_count = len(result['performance']['equity_curve'].get('timestamps', []))
                print(f"    • 权益曲线: {original_count} -> {new_count} 个数据点")
            
            if 'strategy_returns' in perf:
                original_count = len(perf['strategy_returns'].get('timestamps', []))
                result['performance']['strategy_returns'] = self.aggregate_returns(
                    perf['strategy_returns'], target_freq
                )
                new_count = len(result['performance']['strategy_returns'].get('timestamps', []))
                print(f"    • 策略收益率: {original_count} -> {new_count} 个数据点")
        
        # 聚合基准数据
        if 'benchmarks' in raw_data:
            print("  📈 聚合基准数据...")
            for benchmark_name, benchmark_data in raw_data['benchmarks'].items():
                if isinstance(benchmark_data, dict) and 'timestamps' in benchmark_data:
                    original_count = len(benchmark_data.get('timestamps', []))
                    result['benchmarks'][benchmark_name] = self.aggregate_returns(
                        benchmark_data, target_freq
                    )
                    new_count = len(result['benchmarks'][benchmark_name].get('timestamps', []))
                    print(f"    • {benchmark_name}: {original_count} -> {new_count} 个数据点")
        
        # 聚合K线数据
        if 'kline_data' in raw_data:
            print(f"  📈 聚合K线数据 ({len(raw_data['kline_data'])} 只股票)...")
            result['kline_data'] = {}
            total_original = 0
            total_aggregated = 0
            
            for symbol, kline_list in raw_data['kline_data'].items():
                if kline_list and len(kline_list) > 0:
                    aggregated = self.aggregate_kline_data(kline_list, target_freq)
                    result['kline_data'][symbol] = aggregated
                    total_original += len(kline_list)
                    total_aggregated += len(aggregated)
                    print(f"    • {symbol}: {len(kline_list)} -> {len(aggregated)} 条K线")
            
            if total_original > 0:
                reduction_ratio = total_original / total_aggregated if total_aggregated > 0 else 1
                print(f"  📉 K线数据总量: {total_original:,} -> {total_aggregated:,} (减少 {reduction_ratio:.1f}x)")
        
        # 聚合因子数据
        if 'factors' in raw_data:
            print(f"  📊 聚合因子数据 ({len(raw_data['factors'])} 个因子)...")
            for factor_name, factor_data in raw_data['factors'].items():
                if factor_data.get('aggregated', {}).get('timestamps'):
                    original_count = len(factor_data['aggregated']['timestamps'])
                    result['factors'][factor_name] = self.aggregate_factor_data(factor_data, target_freq)
                    new_count = len(result['factors'][factor_name]['aggregated']['timestamps'])
                    print(f"    • {factor_name}: {original_count} -> {new_count} 个IC值")
                else:
                    result['factors'][factor_name] = factor_data
        
        # 交易数据通常保持原样
        if 'trades' in raw_data:
            print("  💼 处理交易数据...")
            result['trades'] = self.aggregate_trades(raw_data['trades'], target_freq)
            buy_count = len(raw_data['trades'].get('buy_trades', []))
            sell_count = len(raw_data['trades'].get('sell_trades', []))
            print(f"    • 保持原始交易记录: {buy_count} 买入 + {sell_count} 卖出")
        
        print("✅ Polars数据聚合完成！")
        
        return result