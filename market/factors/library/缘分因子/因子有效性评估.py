#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
因子有效性评估工具

批量测试340个因子，计算IC、IR等指标，找出最有效的因子
"""

import sys
import os
import asyncio
from typing import Dict, List, Tuple
from collections import defaultdict
import time
from datetime import datetime

sys.path.insert(0, '/home/jovyan/work/lxk/quant')

from legacy_adapter import create_legacy_factor
from market.data.clickhouse_provider import ClickHouseProvider
from events import KlineEvent


class FactorEffectivenessEvaluator:
    """因子有效性评估器"""

    def __init__(self, provider: ClickHouseProvider):
        self.provider = provider
        self.factor_names = self._get_all_factor_names()
        self.results = {}

    def _get_all_factor_names(self) -> List[str]:
        """获取所有因子名称"""
        factors_dir = '/home/jovyan/work/lxk/quant/market/factors/library/缘分因子'

        factors = []
        for file in os.listdir(factors_dir):
            if file.endswith('.py') and file not in [
                '__init__.py', 'legacy_adapter.py', '智能转换器.py',
                'factor_converter.py', '快速开始示例.py', '因子有效性评估.py'
            ]:
                factor_name = file.replace('.py', '')
                factors.append(factor_name)

        return sorted(factors)

    async def evaluate_factor(
        self,
        factor_name: str,
        symbol: str,
        start_time: str,
        end_time: str,
        period: int = 14,
        forward_periods: int = 1
    ) -> Dict:
        """
        评估单个因子的有效性

        计算指标:
        - IC (Information Coefficient): 因子值与未来收益的相关性
        - IC均值、标准差、IR (IC_mean / IC_std)
        - 正IC占比
        - 因子覆盖率
        """
        try:
            # 创建因子实例
            factor = create_legacy_factor(
                factor_name,
                period=period,
                window_size=500,
                update_interval=1
            )

            # 获取历史数据
            kline_data = await self.provider.get_kline_data(
                symbol=symbol,
                interval='1m',
                start_time=start_time,
                end_time=end_time,
                limit=10000
            )

            if not kline_data or len(kline_data) < 100:
                return {
                    'factor_name': factor_name,
                    'status': 'insufficient_data',
                    'error': 'Not enough data'
                }

            # 计算因子值
            factor_values = []
            future_returns = []
            valid_count = 0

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

                    if factor_value is not None:
                        factor_values.append(factor_value)
                        future_returns.append(future_return)
                        valid_count += 1

            if len(factor_values) < 50:
                return {
                    'factor_name': factor_name,
                    'status': 'insufficient_valid_data',
                    'error': f'Only {len(factor_values)} valid samples'
                }

            # 计算IC
            ic = self._calculate_ic(factor_values, future_returns)
            ic_mean = sum(ic) / len(ic) if ic else 0
            ic_std = self._calculate_std(ic) if ic else 0
            ic_ir = ic_mean / ic_std if ic_std > 0 else 0
            ic_positive_ratio = sum(1 for x in ic if x > 0) / len(ic) if ic else 0

            # 计算因子覆盖率
            coverage = valid_count / len(kline_data) if kline_data else 0

            return {
                'factor_name': factor_name,
                'status': 'success',
                'ic_mean': ic_mean,
                'ic_std': ic_std,
                'ic_ir': ic_ir,
                'ic_positive_ratio': ic_positive_ratio,
                'coverage': coverage,
                'valid_samples': valid_count,
                'total_samples': len(kline_data)
            }

        except Exception as e:
            return {
                'factor_name': factor_name,
                'status': 'error',
                'error': str(e)
            }

    def _calculate_ic(self, factor_values: List[float], returns: List[float]) -> List[float]:
        """
        计算滚动IC (分段计算相关性)

        每20个样本计算一次IC
        """
        if len(factor_values) != len(returns) or len(factor_values) < 20:
            return []

        window = 20
        ic_list = []

        for i in range(0, len(factor_values) - window, window):
            fv = factor_values[i:i+window]
            ret = returns[i:i+window]

            # 计算Spearman相关系数（秩相关）
            ic = self._spearman_correlation(fv, ret)
            if ic is not None:
                ic_list.append(ic)

        return ic_list

    def _spearman_correlation(self, x: List[float], y: List[float]) -> float:
        """计算Spearman秩相关系数（简化版）"""
        if len(x) != len(y) or len(x) < 2:
            return None

        n = len(x)

        # 计算秩次
        def rank(values):
            sorted_indexed = sorted(enumerate(values), key=lambda x: x[1])
            ranks = [0] * len(values)
            for i, (original_index, _) in enumerate(sorted_indexed):
                ranks[original_index] = i + 1
            return ranks

        rank_x = rank(x)
        rank_y = rank(y)

        # 计算d^2之和
        d_squared_sum = sum((rx - ry) ** 2 for rx, ry in zip(rank_x, rank_y))

        # Spearman相关系数
        rho = 1 - (6 * d_squared_sum) / (n * (n ** 2 - 1))

        return rho

    def _calculate_std(self, values: List[float]) -> float:
        """计算标准差"""
        if not values:
            return 0

        mean = sum(values) / len(values)
        variance = sum((x - mean) ** 2 for x in values) / len(values)
        return variance ** 0.5

    async def batch_evaluate(
        self,
        symbols: List[str],
        start_time: str,
        end_time: str,
        max_factors: int = None,
        period: int = 14
    ):
        """
        批量评估所有因子

        Args:
            symbols: 测试的标的列表
            start_time: 开始时间
            end_time: 结束时间
            max_factors: 最多测试多少个因子（None=全部）
            period: 因子周期
        """
        factors_to_test = self.factor_names[:max_factors] if max_factors else self.factor_names

        print(f"\n{'='*80}")
        print(f"因子有效性评估".center(80))
        print(f"{'='*80}")
        print(f"测试标的: {', '.join(symbols)}")
        print(f"测试时间: {start_time} ~ {end_time}")
        print(f"因子数量: {len(factors_to_test)} / {len(self.factor_names)}")
        print(f"因子周期: {period}")
        print(f"{'='*80}\n")

        all_results = []
        success_count = 0
        failed_count = 0

        for i, factor_name in enumerate(factors_to_test, 1):
            print(f"[{i}/{len(factors_to_test)}] 测试 {factor_name:30s} ", end='', flush=True)

            start = time.time()

            # 对每个标的测试，取平均
            factor_results = []
            for symbol in symbols:
                result = await self.evaluate_factor(
                    factor_name,
                    symbol,
                    start_time,
                    end_time,
                    period=period
                )
                if result['status'] == 'success':
                    factor_results.append(result)

            elapsed = time.time() - start

            if factor_results:
                # 计算平均指标
                avg_result = {
                    'factor_name': factor_name,
                    'status': 'success',
                    'ic_mean': sum(r['ic_mean'] for r in factor_results) / len(factor_results),
                    'ic_std': sum(r['ic_std'] for r in factor_results) / len(factor_results),
                    'ic_ir': sum(r['ic_ir'] for r in factor_results) / len(factor_results),
                    'ic_positive_ratio': sum(r['ic_positive_ratio'] for r in factor_results) / len(factor_results),
                    'coverage': sum(r['coverage'] for r in factor_results) / len(factor_results),
                    'valid_samples': sum(r['valid_samples'] for r in factor_results),
                    'symbols_tested': len(symbols),
                    'elapsed': elapsed
                }

                all_results.append(avg_result)
                success_count += 1

                # 打印结果
                print(f"✓ IC={avg_result['ic_mean']:+.4f} IR={avg_result['ic_ir']:+.3f} ({elapsed:.1f}s)")

            else:
                failed_count += 1
                print(f"✗ 失败 ({elapsed:.1f}s)")

        # 保存结果
        self.results = all_results

        # 排序并显示Top因子
        self._display_top_factors()

        return all_results

    def _display_top_factors(self):
        """显示最有效的因子"""
        if not self.results:
            print("\n没有成功评估的因子")
            return

        print(f"\n{'='*80}")
        print("评估结果汇总".center(80))
        print(f"{'='*80}")

        # 按IC_IR排序
        sorted_by_ir = sorted(self.results, key=lambda x: abs(x['ic_ir']), reverse=True)

        print(f"\nTop 20 因子 (按|IC_IR|排序):")
        print(f"{'排名':<6} {'因子名':<30} {'IC均值':<12} {'IC_IR':<10} {'正IC%':<10} {'覆盖率':<10}")
        print("-" * 80)

        for i, result in enumerate(sorted_by_ir[:20], 1):
            ic_mean_str = f"{result['ic_mean']:+.4f}"
            ic_ir_str = f"{result['ic_ir']:+.3f}"
            pos_ratio_str = f"{result['ic_positive_ratio']*100:.1f}%"
            coverage_str = f"{result['coverage']*100:.1f}%"

            # 标记特别好的因子
            marker = "⭐" if abs(result['ic_ir']) > 1.0 else "  "

            print(f"{i:<6} {result['factor_name']:<30} {ic_mean_str:<12} {ic_ir_str:<10} "
                  f"{pos_ratio_str:<10} {coverage_str:<10} {marker}")

        # 统计
        print(f"\n{'='*80}")
        print(f"统计信息:")
        print(f"  总测试因子: {len(self.results)} 个")
        print(f"  平均IC: {sum(r['ic_mean'] for r in self.results) / len(self.results):+.4f}")
        print(f"  平均IR: {sum(r['ic_ir'] for r in self.results) / len(self.results):+.4f}")
        print(f"  |IC_IR| > 1.0: {sum(1 for r in self.results if abs(r['ic_ir']) > 1.0)} 个 ⭐")
        print(f"  |IC_IR| > 0.5: {sum(1 for r in self.results if abs(r['ic_ir']) > 0.5)} 个")
        print(f"{'='*80}\n")

    def export_results(self, output_file: str = '因子评估结果.csv'):
        """导出结果到CSV"""
        if not self.results:
            print("没有结果可导出")
            return

        import csv

        output_path = f'/home/jovyan/work/lxk/quant/market/factors/library/缘分因子/{output_file}'

        with open(output_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=[
                'rank', 'factor_name', 'ic_mean', 'ic_std', 'ic_ir',
                'ic_positive_ratio', 'coverage', 'valid_samples'
            ])
            writer.writeheader()

            # 按IC_IR排序
            sorted_results = sorted(self.results, key=lambda x: abs(x['ic_ir']), reverse=True)

            for i, result in enumerate(sorted_results, 1):
                writer.writerow({
                    'rank': i,
                    'factor_name': result['factor_name'],
                    'ic_mean': f"{result['ic_mean']:.6f}",
                    'ic_std': f"{result['ic_std']:.6f}",
                    'ic_ir': f"{result['ic_ir']:.6f}",
                    'ic_positive_ratio': f"{result['ic_positive_ratio']:.4f}",
                    'coverage': f"{result['coverage']:.4f}",
                    'valid_samples': result['valid_samples']
                })

        print(f"✅ 结果已导出到: {output_path}")

    def get_top_factors(self, n: int = 10) -> List[Dict]:
        """获取前N个最有效的因子"""
        if not self.results:
            return []

        sorted_results = sorted(self.results, key=lambda x: abs(x['ic_ir']), reverse=True)
        return sorted_results[:n]


async def main():
    """主函数"""
    # 初始化数据提供者
    provider = ClickHouseProvider()

    # 创建评估器
    evaluator = FactorEffectivenessEvaluator(provider)

    # 配置测试参数
    symbols = ['BTCUSDT']  # 测试标的
    start_time = '2024-01-01 00:00:00'
    end_time = '2024-01-03 00:00:00'  # 先用2天数据快速测试

    # 批量评估
    # 先测试前50个因子，快速找出有效的
    results = await evaluator.batch_evaluate(
        symbols=symbols,
        start_time=start_time,
        end_time=end_time,
        max_factors=50,  # 先测试50个
        period=14
    )

    # 导出结果
    evaluator.export_results('因子评估结果_top50.csv')

    # 显示Top 10
    print("\n" + "="*80)
    print("推荐重写的Top 10因子:".center(80))
    print("="*80)

    top_10 = evaluator.get_top_factors(10)
    for i, factor in enumerate(top_10, 1):
        print(f"{i}. {factor['factor_name']:<30} (IC_IR: {factor['ic_ir']:+.3f}, IC: {factor['ic_mean']:+.4f})")

    print("\n建议: 从这10个因子开始手动重写！\n")


if __name__ == '__main__':
    asyncio.run(main())
