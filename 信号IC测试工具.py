#!/usr/bin/env python3
"""
信号IC测试工具

功能:
1. 测试交易信号的IC值(信号与未来收益的相关性)
2. 计算信号的夏普比率、胜率、盈亏比等指标
3. 支持Ichimoku等多种信号策略
4. 生成详细的HTML可视化报告

使用示例:
    python 信号IC测试工具.py --symbols BTC --signal ichimoku --days 100 --report signal_report.html
"""

import asyncio
import clickhouse_connect
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import argparse
import sys
import os

# 导入事件系统
from events import KlineEvent

# 导入信号生成器
from signals.ichimoku_signal import IchimokuSignalGenerator


class ClickHouseDataLoader:
    """ClickHouse数据加载器"""

    def __init__(self, host: str = '192.168.2.20', port: int = 8123,
                 username: str = 'default', password: str = 'qIU197346852',
                 database: str = 'test'):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.database = database
        self.client = None

    def connect(self):
        """建立连接"""
        try:
            self.client = clickhouse_connect.get_client(
                host=self.host,
                port=self.port,
                username=self.username,
                password=self.password,
                database=self.database
            )
            print(f"✅ 已连接到ClickHouse: {self.host}:{self.port}/{self.database}")
            return True
        except Exception as e:
            print(f"❌ 连接ClickHouse失败: {e}")
            return False

    def load_kline_data(self, symbol: str, days: int = 365, timeframe: str = '1min') -> pd.DataFrame:
        """
        加载K线数据

        Args:
            symbol: 交易对
            days: 回溯天数
            timeframe: 时间框架 ('1min', '5min', '15min', '1h', '4h', '1d')

        Returns:
            DataFrame with columns: timestamp, open, high, low, close, volume
        """
        if not self.client:
            raise Exception("未连接到ClickHouse，请先调用connect()")

        # 转换symbol格式
        if not symbol.endswith('USDT'):
            symbol_query = f"{symbol}USDT"
        else:
            symbol_query = symbol

        # 首先获取该币种的最新时间戳
        max_ts_query = f"""
        SELECT MAX(timestamp) as max_ts
        FROM crypto_spot_history_data_1min
        WHERE symbol = '{symbol_query}'
        """
        max_ts_result = self.client.query(max_ts_query)
        if not max_ts_result.result_rows or max_ts_result.result_rows[0][0] is None:
            raise Exception(f"未找到 {symbol_query} 的数据")

        end_time_ms = max_ts_result.result_rows[0][0]
        start_time_ms = end_time_ms - (days * 24 * 60 * 60 * 1000)

        # 构建查询
        query = f"""
        SELECT
            timestamp,
            toFloat64(open) as open,
            toFloat64(high) as high,
            toFloat64(low) as low,
            toFloat64(close) as close,
            toFloat64(volume) as volume
        FROM crypto_spot_history_data_1min
        WHERE symbol = '{symbol_query}'
        AND timestamp >= {start_time_ms}
        AND timestamp <= {end_time_ms}
        ORDER BY timestamp ASC
        """

        try:
            print(f"📊 正在加载 {symbol_query} 的K线数据 (最近{days}天, {timeframe})...")
            result = self.client.query(query)

            df = pd.DataFrame(
                result.result_rows,
                columns=['timestamp', 'open', 'high', 'low', 'close', 'volume']
            )

            if len(df) == 0:
                raise Exception(f"未找到 {symbol_query} 的数据")

            # 转换时间戳为秒
            df['timestamp'] = df['timestamp'] / 1000

            # 去重
            df = df.drop_duplicates(subset=['timestamp'], keep='first')

            # 如果需要，简单聚合到指定时间框架
            if timeframe != '1min':
                df = self._resample_kline(df, timeframe)

            print(f"✅ 成功加载 {len(df)} 条K线数据（{timeframe}）")
            print(f"   时间范围: {datetime.fromtimestamp(df['timestamp'].iloc[0])} ~ {datetime.fromtimestamp(df['timestamp'].iloc[-1])}")

            return df

        except Exception as e:
            print(f"❌ 加载数据失败: {e}")
            raise

    def _resample_kline(self, df: pd.DataFrame, timeframe: str) -> pd.DataFrame:
        """
        简单的K线时间框架转换（基于时间戳乘数）

        Args:
            df: 1分钟K线数据
            timeframe: 目标时间框架

        Returns:
            重采样后的DataFrame
        """
        # 时间框架到分钟数的映射
        timeframe_minutes = {
            '1min': 1,
            '5min': 5,
            '15min': 15,
            '30min': 30,
            '1h': 60,
            '4h': 240,
            '1d': 1440
        }

        if timeframe not in timeframe_minutes:
            print(f"⚠️ 不支持的时间框架: {timeframe}, 使用1min")
            return df

        minutes = timeframe_minutes[timeframe]

        # 简单方法：每N条取一条，并聚合OHLCV
        # 将时间戳对齐到时间框架
        df['aligned_ts'] = (df['timestamp'] // (minutes * 60)) * (minutes * 60)

        # 按对齐的时间戳分组聚合
        resampled = df.groupby('aligned_ts').agg({
            'open': 'first',
            'high': 'max',
            'low': 'min',
            'close': 'last',
            'volume': 'sum'
        }).reset_index()

        resampled.rename(columns={'aligned_ts': 'timestamp'}, inplace=True)

        print(f"   ⏱️  重采样: {len(df)}条 -> {len(resampled)}条 ({timeframe})")

        return resampled

    def close(self):
        """关闭连接"""
        if self.client:
            self.client.close()
            print("🔌 已断开ClickHouse连接")


class SignalICCalculator:
    """
    信号IC计算器

    计算信号与未来收益的相关性(Information Coefficient)
    """

    def __init__(self, forward_periods: int = 1):
        """
        Args:
            forward_periods: 前瞻期数(计算未来多少期的收益)
        """
        self.forward_periods = forward_periods
        self.ic_series = []  # [(timestamp, ic_value), ...]

    def calculate_signal_ic(self, signals: List[int], forward_returns: List[float],
                           timestamps: List[int]) -> Dict:
        """
        计算信号的IC统计

        Args:
            signals: 信号列表 (1=买入, -1=卖出, 0=无信号)
            forward_returns: 未来收益率列表
            timestamps: 时间戳列表

        Returns:
            IC统计结果
        """
        if len(signals) != len(forward_returns) or len(signals) == 0:
            return self._empty_stats()

        # 只选择有信号的点(非0)
        signal_indices = [i for i, s in enumerate(signals) if s != 0]

        if len(signal_indices) < 2:
            return self._empty_stats()

        selected_signals = [signals[i] for i in signal_indices]
        selected_returns = [forward_returns[i] for i in signal_indices]
        selected_timestamps = [timestamps[i] for i in signal_indices]

        # 计算IC (相关系数)
        correlation = np.corrcoef(selected_signals, selected_returns)[0, 1]

        if np.isnan(correlation):
            correlation = 0.0

        # 分段计算IC时间序列
        window_size = 20
        for i in range(0, len(selected_signals) - window_size + 1, window_size):
            window_signals = selected_signals[i:i+window_size]
            window_returns = selected_returns[i:i+window_size]
            window_ts = selected_timestamps[i + window_size // 2]

            ic = np.corrcoef(window_signals, window_returns)[0, 1]
            if not np.isnan(ic):
                self.ic_series.append((window_ts, ic))

        # 计算统计指标
        ic_values = [ic for _, ic in self.ic_series]

        if len(ic_values) == 0:
            return self._empty_stats()

        return {
            'mean_ic': np.mean(ic_values),
            'std_ic': np.std(ic_values),
            'ir': np.mean(ic_values) / np.std(ic_values) if np.std(ic_values) > 0 else 0,
            'positive_rate': np.sum(np.array(ic_values) > 0) / len(ic_values),
            'sample_count': len(ic_values),
            'max_ic': np.max(ic_values),
            'min_ic': np.min(ic_values)
        }

    def _empty_stats(self) -> Dict:
        """返回空统计结果"""
        return {
            'mean_ic': 0.0,
            'std_ic': 0.0,
            'ir': 0.0,
            'positive_rate': 0.0,
            'sample_count': 0,
            'max_ic': 0.0,
            'min_ic': 0.0
        }


class SignalPerformanceAnalyzer:
    """信号性能分析器 - 计算夏普、胜率、盈亏比等指标"""

    def __init__(self, initial_capital: float = 1000000.0):
        self.initial_capital = initial_capital
        self.trades = []
        self.equity_curve = []

    def calculate_performance(self, signals: List[int], prices: List[float],
                             timestamps: List[int], commission_rate: float = 0.001) -> Dict:
        """
        计算信号的交易性能

        Args:
            signals: 信号序列
            prices: 价格序列
            timestamps: 时间戳序列
            commission_rate: 手续费率

        Returns:
            性能指标字典
        """
        if len(signals) == 0:
            return self._empty_performance()

        # 模拟交易
        position = 0  # 0=空仓, 1=持仓
        entry_price = 0
        equity = self.initial_capital
        cash = self.initial_capital

        returns = []
        winning_trades = []
        losing_trades = []

        for i, signal in enumerate(signals):
            price = prices[i]

            # 买入信号
            if signal == 1 and position == 0:
                # 开仓
                shares = (cash * 0.95) / price  # 使用95%现金
                commission = shares * price * commission_rate
                cash -= (shares * price + commission)
                entry_price = price
                position = 1

            # 卖出信号
            elif signal == -1 and position == 1:
                # 平仓
                sell_value = shares * price
                commission = sell_value * commission_rate
                cash += (sell_value - commission)

                # 记录交易
                trade_return = (price - entry_price) / entry_price
                returns.append(trade_return)

                pnl = (price - entry_price) * shares - 2 * commission
                if pnl > 0:
                    winning_trades.append(pnl)
                else:
                    losing_trades.append(pnl)

                self.trades.append({
                    'entry_price': entry_price,
                    'exit_price': price,
                    'return': trade_return,
                    'pnl': pnl,
                    'timestamp': timestamps[i]
                })

                position = 0
                shares = 0

            # 更新权益
            if position == 1:
                equity = cash + shares * price
            else:
                equity = cash

            self.equity_curve.append((timestamps[i], equity))

        # 计算性能指标
        return self._calculate_metrics(returns, winning_trades, losing_trades, equity)

    def _calculate_metrics(self, returns: List[float], winning_trades: List[float],
                          losing_trades: List[float], final_equity: float) -> Dict:
        """计算性能指标"""
        if len(returns) == 0:
            return self._empty_performance()

        # 基础指标
        total_return = (final_equity - self.initial_capital) / self.initial_capital

        # 夏普比率 (假设无风险利率为0, 年化)
        if len(returns) > 1:
            returns_std = np.std(returns)
            sharpe_ratio = (np.mean(returns) / returns_std * np.sqrt(252)) if returns_std > 0 else 0
        else:
            sharpe_ratio = 0

        # 胜率和盈亏比
        total_trades = len(winning_trades) + len(losing_trades)
        win_rate = len(winning_trades) / total_trades if total_trades > 0 else 0

        avg_win = np.mean(winning_trades) if len(winning_trades) > 0 else 0
        avg_loss = abs(np.mean(losing_trades)) if len(losing_trades) > 0 else 0
        profit_factor = avg_win / avg_loss if avg_loss > 0 else 0

        # 最大回撤
        max_drawdown = self._calculate_max_drawdown()

        return {
            'total_return_pct': total_return * 100,
            'sharpe_ratio': sharpe_ratio,
            'max_drawdown_pct': max_drawdown * 100,
            'win_rate': win_rate * 100,
            'profit_factor': profit_factor,
            'total_trades': total_trades,
            'winning_trades': len(winning_trades),
            'losing_trades': len(losing_trades),
            'avg_win': avg_win,
            'avg_loss': avg_loss,
            'final_equity': final_equity
        }

    def _calculate_max_drawdown(self) -> float:
        """计算最大回撤"""
        if len(self.equity_curve) == 0:
            return 0.0

        equity_values = [e for _, e in self.equity_curve]
        peak = equity_values[0]
        max_dd = 0

        for equity in equity_values:
            if equity > peak:
                peak = equity
            dd = (peak - equity) / peak
            if dd > max_dd:
                max_dd = dd

        return max_dd

    def _empty_performance(self) -> Dict:
        """返回空性能结果"""
        return {
            'total_return_pct': 0.0,
            'sharpe_ratio': 0.0,
            'max_drawdown_pct': 0.0,
            'win_rate': 0.0,
            'profit_factor': 0.0,
            'total_trades': 0,
            'winning_trades': 0,
            'losing_trades': 0,
            'avg_win': 0.0,
            'avg_loss': 0.0,
            'final_equity': self.initial_capital
        }


class SignalICTester:
    """信号IC测试器"""

    def __init__(self, db_loader: ClickHouseDataLoader):
        self.db_loader = db_loader

    def test_signal(self, signal_generator, symbol: str, df: pd.DataFrame,
                   forward_periods: int = 1, timeframe: str = '1min') -> Tuple[Dict, Dict, Dict]:
        """
        测试单个信号在单个标的上的表现

        Args:
            signal_generator: 信号生成器
            symbol: 交易对
            df: K线数据
            forward_periods: 前瞻期数
            timeframe: 时间框架

        Returns:
            (ic_stats, performance_stats, signal_details)
        """
        print(f"\n🔬 测试信号: {signal_generator.name} on {symbol} ({timeframe})")

        # 重置信号生成器
        signal_generator.reset(symbol)

        # 计算信号
        signals = []
        timestamps = []
        prices = []
        signal_details_list = []

        for idx, row in df.iterrows():
            # 构造KlineEvent
            kline = KlineEvent(
                symbol=symbol,
                exchange='binance',
                market='spot',
                open=row['open'],
                high=row['high'],
                low=row['low'],
                close=row['close'],
                volume=row['volume'],
                resolution=timeframe,
                timestamp=int(row['timestamp'])
            )

            # 计算信号
            signal, details = signal_generator.calculate(symbol, kline)

            if signal is not None:
                signals.append(signal)
                timestamps.append(int(row['timestamp']))
                prices.append(row['close'])
                signal_details_list.append(details)

        print(f"   信号计算完成: {len(signals)} 个有效值")
        print(f"   买入信号数: {sum(1 for s in signals if s == 1)}")
        print(f"   卖出信号数: {sum(1 for s in signals if s == -1)}")

        # 计算收益率
        df['return'] = df['close'].pct_change(forward_periods).shift(-forward_periods)

        # 对齐信号和收益率
        aligned_signals = []
        aligned_returns = []
        aligned_timestamps = []
        aligned_prices = []

        for i, ts in enumerate(timestamps):
            mask = df['timestamp'] == ts
            if mask.any():
                ret = df.loc[mask, 'return'].values[0]
                if not np.isnan(ret):
                    aligned_signals.append(signals[i])
                    aligned_returns.append(ret)
                    aligned_timestamps.append(timestamps[i])
                    aligned_prices.append(prices[i])

        print(f"   对齐后的数据点: {len(aligned_signals)}")

        # 计算IC
        ic_calculator = SignalICCalculator(forward_periods=forward_periods)
        ic_stats = ic_calculator.calculate_signal_ic(aligned_signals, aligned_returns, aligned_timestamps)
        ic_stats['signal_name'] = signal_generator.name
        ic_stats['symbol'] = symbol
        ic_stats['data_points'] = len(aligned_signals)

        # 计算交易性能
        perf_analyzer = SignalPerformanceAnalyzer()
        perf_stats = perf_analyzer.calculate_performance(aligned_signals, aligned_prices, aligned_timestamps)
        perf_stats['signal_name'] = signal_generator.name
        perf_stats['symbol'] = symbol

        # IC时间序列详细数据
        ic_details = {
            'timestamps': [ts for ts, _ in ic_calculator.ic_series],
            'ic_values': [ic for _, ic in ic_calculator.ic_series]
        }

        return ic_stats, perf_stats, ic_details


def print_results_table(ic_results: pd.DataFrame, perf_results: pd.DataFrame):
    """打印结果表格"""
    print("\n" + "="*120)
    print("📊 信号IC测试结果汇总")
    print("="*120)

    if not ic_results.empty:
        print("\n🔍 IC统计:")
        print("-"*120)
        print(f"{'信号':<20} {'标的':<10} {'Mean IC':<12} {'Std IC':<12} {'IR':<10} {'IC胜率':<10} {'样本数':<10}")
        print("-"*120)

        for _, row in ic_results.iterrows():
            print(f"{row['signal_name']:<20} {row['symbol']:<10} "
                  f"{row['mean_ic']:>11.4f} {row['std_ic']:>11.4f} "
                  f"{row['ir']:>9.3f} {row['positive_rate']:>9.1%} "
                  f"{row['sample_count']:>9.0f}")

    if not perf_results.empty:
        print("\n📈 交易性能:")
        print("-"*120)
        print(f"{'信号':<20} {'标的':<10} {'收益率':<12} {'夏普':<10} {'最大回撤':<12} {'胜率':<10} {'盈亏比':<10} {'交易数':<10}")
        print("-"*120)

        for _, row in perf_results.iterrows():
            print(f"{row['signal_name']:<20} {row['symbol']:<10} "
                  f"{row['total_return_pct']:>11.2f}% {row['sharpe_ratio']:>9.2f} "
                  f"{row['max_drawdown_pct']:>11.2f}% {row['win_rate']:>9.1f}% "
                  f"{row['profit_factor']:>9.2f} {row['total_trades']:>9.0f}")

    print("="*120)


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='信号IC测试工具')
    parser.add_argument('--symbols', nargs='+', default=['BTC'],
                       help='测试标的列表，如: BTC ETH SOL')
    parser.add_argument('--signal', type=str, default='ichimoku',
                       help='信号类型: ichimoku')
    parser.add_argument('--days', type=int, default=100,
                       help='回溯天数 (默认: 100)')
    parser.add_argument('--forward', type=int, default=1,
                       help='前瞻期数 (默认: 1)')
    parser.add_argument('--timeframe', type=str, default='1min',
                       help='时间框架: 1min, 5min, 15min, 1h, 4h, 1d (默认: 1min)')
    parser.add_argument('--output', type=str, default=None,
                       help='输出CSV文件路径 (默认: IC_report/signal_ic_{timeframe}_{timestamp}.csv)')
    parser.add_argument('--report', type=str, default=None,
                       help='生成HTML报告文件路径 (可选)')

    args = parser.parse_args()

    # 创建IC_report目录
    report_dir = 'IC_report'
    os.makedirs(report_dir, exist_ok=True)

    # 生成默认输出文件名
    timestamp_str = datetime.now().strftime('%Y%m%d_%H%M%S')
    if args.output is None:
        args.output = os.path.join(report_dir, f'signal_ic_{args.timeframe}_{timestamp_str}.csv')

    print("="*100)
    print("🚀 信号IC测试工具")
    print("="*100)
    print(f"📋 测试配置:")
    print(f"   标的: {args.symbols}")
    print(f"   信号: {args.signal}")
    print(f"   时间框架: {args.timeframe}")
    print(f"   回溯天数: {args.days}")
    print(f"   前瞻期数: {args.forward}")
    print(f"   报告目录: {report_dir}/")
    print("="*100)

    # 1. 连接数据库
    db_loader = ClickHouseDataLoader()
    if not db_loader.connect():
        return

    try:
        # 2. 创建信号生成器
        if args.signal.lower() == 'ichimoku':
            signal_generator = IchimokuSignalGenerator()
        else:
            print(f"❌ 未知信号类型: {args.signal}")
            return

        print(f"✅ 加载信号生成器: {signal_generator}")

        # 3. 创建测试器
        tester = SignalICTester(db_loader)

        # 4. 执行测试
        ic_results = []
        perf_results = []
        ic_details_all = {}

        for symbol in args.symbols:
            try:
                df = db_loader.load_kline_data(symbol, days=args.days, timeframe=args.timeframe)
                ic_stats, perf_stats, ic_details = tester.test_signal(
                    signal_generator, symbol, df, forward_periods=args.forward, timeframe=args.timeframe
                )
                ic_results.append(ic_stats)
                perf_results.append(perf_stats)

                if signal_generator.name not in ic_details_all:
                    ic_details_all[signal_generator.name] = {}
                ic_details_all[signal_generator.name][symbol] = ic_details

            except Exception as e:
                print(f"❌ 测试失败 {symbol}: {e}")
                import traceback
                traceback.print_exc()

        # 5. 显示结果
        ic_df = pd.DataFrame(ic_results)
        perf_df = pd.DataFrame(perf_results)

        print_results_table(ic_df, perf_df)

        # 6. 保存结果
        if args.output:
            # 合并IC和性能数据
            combined_df = pd.merge(ic_df, perf_df, on=['signal_name', 'symbol'], how='outer')
            combined_df.to_csv(args.output, index=False)
            print(f"\n💾 结果已保存到: {args.output}")

        # 7. 生成HTML报告 (如果需要)
        if args.report:
            report_path = os.path.join(report_dir, args.report)
            print(f"\n📊 生成HTML报告: {report_path}")
            # TODO: 实现HTML报告生成
            print(f"⚠️ HTML报告功能待实现")

    finally:
        db_loader.close()


if __name__ == "__main__":
    main()
