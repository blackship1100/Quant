#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
因子有效性评估 - 使用ClickHouse真实数据

从ClickHouse获取BTC和ETH的半年1分钟数据，评估340个因子的有效性
"""

import sys
import os
import asyncio
from typing import Dict, List, Tuple
from datetime import datetime, timedelta
import time

sys.path.insert(0, '/home/jovyan/work/lxk/quant')

try:
    import clickhouse_connect
except ImportError:
    print("正在安装 clickhouse_connect...")
    os.system("pip install clickhouse-connect -q")
    import clickhouse_connect

from legacy_adapter import create_legacy_factor
from events import KlineEvent


class ClickHouseDataFetcher:
    """ClickHouse数据获取器"""

    def __init__(self, host: str, port: int, database: str, password: str):
        self.client = clickhouse_connect.get_client(
            host=host,
            port=port,
            database=database,
            password=password
        )

    def get_kline_data(
        self,
        symbol: str,
        start_time: str,
        end_time: str,
        limit: int = None
    ) -> List[Dict]:
        """
        获取K线数据

        Args:
            symbol: 交易对，如 'BTCUSDT'
            start_time: 开始时间 '2024-01-01 00:00:00'
            end_time: 结束时间 '2024-06-30 23:59:59'
            limit: 限制条数
        """
        query = f"""
        SELECT
            timestamp,
            open,
            high,
            low,
            close,
            volume
        FROM crypto_spot_history_data_1min
        WHERE symbol = '{symbol}'
          AND timestamp >= '{start_time}'
          AND timestamp <= '{end_time}'
        ORDER BY timestamp ASC
        """

        if limit:
            query += f" LIMIT {limit}"

        result = self.client.query(query)

        data = []
        for row in result.result_rows:
            data.append({
                'timestamp': row[0].timestamp() if hasattr(row[0], 'timestamp') else row[0],
                'open': float(row[1]),
                'high': float(row[2]),
                'low': float(row[3]),
                'close': float(row[4]),
                'volume': float(row[5])
            })

        return data


class FactorEvaluator:
    """因子评估器"""

    def __init__(self, db_fetcher: ClickHouseDataFetcher):
        self.db_fetcher = db_fetcher
        self.factor_names = self._get_all_factor_names()
        self.results = []

    def _get_all_factor_names(self) -> List[str]:
        """获取所有因子名称"""
        factors_dir = '/home/jovyan/work/lxk/quant/market/factors/library/缘分因子'

        skip_files = {
            '__init__.py', 'legacy_adapter.py', '智能转换器.py',
            'factor_converter.py', '快速开始示例.py',
            '因子有效性评估.py', '评估最有效因子.py',
            'README.md', '转换方案总结.md', '推荐重写因子列表.md'
        }

        factors = []
        for file in os.listdir(factors_dir):
            if file.endswith('.py') and file not in skip_files:
                factor_name = file.replace('.py', '')
                factors.append(factor_name)

        return sorted(factors)

    def evaluate_factor(
        self,
        factor_name: str,
        kline_data: List[Dict],
        period: int = 14,
        forward_periods: int = 5
    ) -> Dict:
        """
        评估单个因子

        Args:
            factor_name: 因子名称
            kline_data: K线数据
            period: 因子周期
            forward_periods: 未来收益周期（5分钟后）
        """
        try:
            # 创建因子
            factor = create_legacy_factor(
                factor_name,
                period=period,
                window_size=max(500, period * 20),
                update_interval=1
            )

            symbol = 'BTCUSDT'  # 临时symbol

            # 计算因子值和未来收益
            factor_values = []
            future_returns = []

            for i, kline in enumerate(kline_data):
                # 创建KlineEvent
                event = KlineEvent(
                    symbol=symbol,
                    timestamp=kline['timestamp'],
                    open=kline['open'],
                    high=kline['high'],
                    low=kline['low'],
                    close=kline['close'],
                    volume=kline['volume']
                )

                # 计算因子值
                factor_value = factor.calculate(symbol, event)

                # 计算未来收益
                if i + forward_periods < len(kline_data):
                    current_price = kline['close']
                    future_price = kline_data[i + forward_periods]['close']
                    future_return = (future_price - current_price) / current_price

                    if factor_value is not None and not (
                        factor_value != factor_value or  # NaN
                        factor_value == float('inf') or
                        factor_value == float('-inf')
                    ):
                        factor_values.append(factor_value)
                        future_returns.append(future_return)

            if len(factor_values) < 100:
                return {
                    'factor_name': factor_name,
                    'status': 'insufficient_data',
                    'valid_samples': len(factor_values)
                }

            # 计算IC
            ic_mean, ic_std, ic_ir, ic_positive_ratio = self._calculate_metrics(
                factor_values, future_returns
            )

            coverage = len(factor_values) / len(kline_data)

            return {
                'factor_name': factor_name,
                'status': 'success',
                'ic_mean': ic_mean,
                'ic_std': ic_std,
                'ic_ir': ic_ir,
                'ic_positive_ratio': ic_positive_ratio,
                'coverage': coverage,
                'valid_samples': len(factor_values)
            }

        except Exception as e:
            return {
                'factor_name': factor_name,
                'status': 'error',
                'error': str(e)[:100]
            }

    def _calculate_metrics(
        self,
        factor_values: List[float],
        returns: List[float]
    ) -> Tuple[float, float, float, float]:
        """计算IC指标"""
        if len(factor_values) < 20:
            return 0, 0, 0, 0

        # 分段计算IC（每100个样本一组）
        window = 100
        ic_list = []

        for i in range(0, len(factor_values) - window, window):
            fv = factor_values[i:i+window]
            ret = returns[i:i+window]

            ic = self._spearman_correlation(fv, ret)
            if ic is not None:
                ic_list.append(ic)

        if not ic_list:
            return 0, 0, 0, 0

        ic_mean = sum(ic_list) / len(ic_list)
        ic_std = (sum((x - ic_mean) ** 2 for x in ic_list) / len(ic_list)) ** 0.5
        ic_ir = ic_mean / ic_std if ic_std > 0 else 0
        ic_positive_ratio = sum(1 for x in ic_list if x > 0) / len(ic_list)

        return ic_mean, ic_std, ic_ir, ic_positive_ratio

    def _spearman_correlation(self, x: List[float], y: List[float]) -> float:
        """Spearman秩相关系数"""
        if len(x) != len(y) or len(x) < 2:
            return None

        n = len(x)

        # 计算秩次
        def rank(values):
            indexed = list(enumerate(values))
            indexed.sort(key=lambda x: x[1])
            ranks = [0] * len(values)
            for i, (original_idx, _) in enumerate(indexed):
                ranks[original_idx] = i + 1
            return ranks

        rank_x = rank(x)
        rank_y = rank(y)

        # Spearman公式
        d_squared_sum = sum((rx - ry) ** 2 for rx, ry in zip(rank_x, rank_y))
        rho = 1 - (6 * d_squared_sum) / (n * (n ** 2 - 1))

        return rho

    def batch_evaluate(
        self,
        symbols: List[str],
        start_time: str,
        end_time: str,
        max_factors: int = None,
        period: int = 14
    ):
        """批量评估所有因子"""
        print(f"\n{'='*80}")
        print(f"因子有效性评估 - 真实数据测试".center(80))
        print(f"{'='*80}")
        print(f"数据源: ClickHouse crypto_spot_history_data_1min")
        print(f"测试标的: {', '.join(symbols)}")
        print(f"时间范围: {start_time} ~ {end_time}")
        print(f"因子周期: {period}")
        print(f"{'='*80}\n")

        # 先获取数据
        print("正在获取历史数据...")
        symbol_data = {}
        for symbol in symbols:
            print(f"  加载 {symbol}... ", end='', flush=True)
            data = self.db_fetcher.get_kline_data(symbol, start_time, end_time)
            symbol_data[symbol] = data
            print(f"✓ {len(data):,} 条")

        print(f"\n{'='*80}\n")

        # 测试因子
        factors_to_test = self.factor_names[:max_factors] if max_factors else self.factor_names

        print(f"开始评估 {len(factors_to_test)} 个因子...\n")

        all_results = []

        for i, factor_name in enumerate(factors_to_test, 1):
            print(f"[{i:3d}/{len(factors_to_test)}] {factor_name:30s} ", end='', flush=True)

            start = time.time()

            # 对每个标的测试
            symbol_results = []
            for symbol, data in symbol_data.items():
                result = self.evaluate_factor(factor_name, data, period=period)
                if result['status'] == 'success':
                    symbol_results.append(result)

            elapsed = time.time() - start

            if symbol_results:
                # 平均结果
                avg_result = {
                    'factor_name': factor_name,
                    'status': 'success',
                    'ic_mean': sum(r['ic_mean'] for r in symbol_results) / len(symbol_results),
                    'ic_std': sum(r['ic_std'] for r in symbol_results) / len(symbol_results),
                    'ic_ir': sum(r['ic_ir'] for r in symbol_results) / len(symbol_results),
                    'ic_positive_ratio': sum(r['ic_positive_ratio'] for r in symbol_results) / len(symbol_results),
                    'coverage': sum(r['coverage'] for r in symbol_results) / len(symbol_results),
                    'valid_samples': sum(r['valid_samples'] for r in symbol_results)
                }

                all_results.append(avg_result)

                # 显示结果
                ic_str = f"IC={avg_result['ic_mean']:+.4f}"
                ir_str = f"IR={avg_result['ic_ir']:+.3f}"
                marker = "⭐" if abs(avg_result['ic_ir']) > 1.0 else "  "

                print(f"✓ {ic_str} {ir_str} ({elapsed:.1f}s) {marker}")
            else:
                print(f"✗ 失败 ({elapsed:.1f}s)")

        self.results = all_results
        return all_results

    def display_top_factors(self, top_n: int = 20):
        """显示Top因子"""
        if not self.results:
            print("\n没有评估结果")
            return

        # 按|IC_IR|排序
        sorted_results = sorted(self.results, key=lambda x: abs(x['ic_ir']), reverse=True)

        print(f"\n{'='*80}")
        print(f"Top {top_n} 因子 (按|IC_IR|排序)".center(80))
        print(f"{'='*80}")
        print(f"{'排名':<6} {'因子名':<30} {'IC均值':<12} {'IC_IR':<10} {'正IC%':<10} {'覆盖率':<10}")
        print("-" * 80)

        for i, r in enumerate(sorted_results[:top_n], 1):
            marker = "⭐⭐⭐" if abs(r['ic_ir']) > 1.5 else "⭐⭐" if abs(r['ic_ir']) > 1.0 else "⭐" if abs(r['ic_ir']) > 0.5 else ""

            print(f"{i:<6} {r['factor_name']:<30} {r['ic_mean']:+.4f}      {r['ic_ir']:+.3f}     "
                  f"{r['ic_positive_ratio']*100:5.1f}%     {r['coverage']*100:5.1f}%    {marker}")

        # 统计
        print(f"\n{'='*80}")
        print("统计信息:")
        print(f"  评估成功: {len(self.results)} 个因子")
        print(f"  平均IC: {sum(r['ic_mean'] for r in self.results) / len(self.results):+.4f}")
        print(f"  平均IR: {sum(r['ic_ir'] for r in self.results) / len(self.results):+.4f}")
        print(f"  |IC_IR| > 1.5: {sum(1 for r in self.results if abs(r['ic_ir']) > 1.5)} 个")
        print(f"  |IC_IR| > 1.0: {sum(1 for r in self.results if abs(r['ic_ir']) > 1.0)} 个")
        print(f"  |IC_IR| > 0.5: {sum(1 for r in self.results if abs(r['ic_ir']) > 0.5)} 个")
        print(f"{'='*80}\n")

    def export_results(self, filename: str = '因子评估结果.csv'):
        """导出结果"""
        if not self.results:
            return

        import csv

        output_path = f'/home/jovyan/work/lxk/quant/market/factors/library/缘分因子/{filename}'

        sorted_results = sorted(self.results, key=lambda x: abs(x['ic_ir']), reverse=True)

        with open(output_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['排名', '因子名', 'IC均值', 'IC标准差', 'IC_IR', '正IC占比', '覆盖率', '有效样本数'])

            for i, r in enumerate(sorted_results, 1):
                writer.writerow([
                    i,
                    r['factor_name'],
                    f"{r['ic_mean']:.6f}",
                    f"{r['ic_std']:.6f}",
                    f"{r['ic_ir']:.6f}",
                    f"{r['ic_positive_ratio']:.4f}",
                    f"{r['coverage']:.4f}",
                    r['valid_samples']
                ])

        print(f"✅ 结果已导出: {output_path}\n")

    def get_top_factors(self, n: int = 10) -> List[str]:
        """获取Top N因子名称"""
        if not self.results:
            return []

        sorted_results = sorted(self.results, key=lambda x: abs(x['ic_ir']), reverse=True)
        return [r['factor_name'] for r in sorted_results[:n]]


def main():
    """主函数"""
    # 连接ClickHouse
    print("连接ClickHouse数据库...")
    db_fetcher = ClickHouseDataFetcher(
        host='192.168.2.20',
        port=8123,
        database='default',
        password='qIU197346852'
    )
    print("✓ 连接成功\n")

    # 创建评估器
    evaluator = FactorEvaluator(db_fetcher)

    # 配置测试参数
    symbols = ['BTCUSDT', 'ETHUSDT']

    # 半年数据
    end_time = '2024-06-30 23:59:59'
    start_time = '2024-01-01 00:00:00'

    # 先测试100个因子（快速筛选）
    print(f"将测试 {len(evaluator.factor_names)} 个因子中的前100个\n")

    # 批量评估
    evaluator.batch_evaluate(
        symbols=symbols,
        start_time=start_time,
        end_time=end_time,
        max_factors=100,
        period=14
    )

    # 显示Top 20
    evaluator.display_top_factors(20)

    # 导出结果
    evaluator.export_results('因子评估结果_半年数据.csv')

    # 获取Top 10并显示
    top_10 = evaluator.get_top_factors(10)

    print("="*80)
    print("推荐优先重写的Top 10因子:".center(80))
    print("="*80)
    for i, factor_name in enumerate(top_10, 1):
        print(f"{i:2d}. {factor_name}")
    print("="*80)
    print("\n✅ 评估完成！下一步将重写这些核心因子。\n")


if __name__ == '__main__':
    main()
