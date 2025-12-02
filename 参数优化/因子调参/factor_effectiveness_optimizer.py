#!/usr/bin/env python3
"""
因子有效性参数优化脚本

测试不同因子参数对IC (Information Coefficient) 的影响
评估因子的预测能力
"""

import asyncio
import sys
from pathlib import Path
import numpy as np
import pandas as pd

# 添加项目路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from optimizer.parameter_optimizer import ParameterOptimizer, ICAnalyzer
from market.data.providers.clickhouse import ClickHouseProvider
from backtest import BacktestEngine
from market.factors import factor_engine
from market.factors.registry import factor_registry
from analysis.factor_ic_analyzer import FactorICAnalyzer
from events import event_bus, KlineEvent


class FactorICTester:
    """因子IC测试器 - 评估因子有效性"""

    def __init__(
        self,
        data_source: str = 'crypto',
        symbols: list = None,
        start_time: str = "2025-09-01 00:00:00",
        end_time: str = "2025-09-30 23:59:59"
    ):
        self.data_source = data_source
        self.symbols = symbols or (['BTCUSDT', 'ETHUSDT'] if data_source == 'crypto' else ['00001.HK'])
        self.start_time = start_time
        self.end_time = end_time
        self.provider = None

    def _init_provider(self):
        """初始化数据源"""
        if self.data_source == 'crypto':
            self.provider = ClickHouseProvider(
                table='crypto_spot_history_data',
                resolution='1min',
                host='192.168.2.20',
                port=8123,
                username='default',
                password='qIU197346852',
                database='test'
            )
        else:
            self.provider = ClickHouseProvider(
                table='hk_stock_history_data',
                resolution='1min',
                host='192.168.2.20',
                port=8123,
                username='default',
                password='qIU197346852',
                database='test'
            )

        if not self.provider.connect():
            raise RuntimeError("数据库连接失败")

    async def test_rsi_factor(
        self,
        rsi_period: int,
        lookback_window: int = 20,
        forward_periods: int = 1
    ) -> dict:
        """
        测试RSI因子的有效性

        Args:
            rsi_period: RSI计算周期
            lookback_window: IC计算的回溯窗口
            forward_periods: 前瞻收益期数

        Returns:
            IC分析结果
        """
        return await self._test_factor(
            factor_type='rsi',
            factor_params={'period': rsi_period},
            lookback_window=lookback_window,
            forward_periods=forward_periods
        )

    async def test_sma_factor(
        self,
        sma_period: int,
        lookback_window: int = 20,
        forward_periods: int = 1
    ) -> dict:
        """测试SMA因子的有效性"""
        return await self._test_factor(
            factor_type='sma',
            factor_params={'period': sma_period},
            lookback_window=lookback_window,
            forward_periods=forward_periods
        )

    async def test_ema_factor(
        self,
        ema_period: int,
        lookback_window: int = 20,
        forward_periods: int = 1
    ) -> dict:
        """测试EMA因子的有效性"""
        return await self._test_factor(
            factor_type='ema',
            factor_params={'period': ema_period},
            lookback_window=lookback_window,
            forward_periods=forward_periods
        )

    async def _test_factor(
        self,
        factor_type: str,
        factor_params: dict,
        lookback_window: int,
        forward_periods: int
    ) -> dict:
        """
        通用因子测试方法

        Returns:
            包含IC指标的字典
        """
        # 清理
        event_bus.clear_history()
        factor_engine.clear_all_states()

        # 初始化数据源
        if self.provider is None:
            self._init_provider()

        # 创建因子
        factor = factor_registry.create_factor(factor_type, **factor_params)
        factor_engine.register_factor(factor, resolution="1min")

        # 创建IC分析器
        ic_analyzer = FactorICAnalyzer(
            factor_name=factor.name,
            lookback_window=lookback_window,
            forward_periods=forward_periods
        )
        event_bus.subscribe(KlineEvent, ic_analyzer)

        # 创建并运行回测引擎（只用于数据回放）
        backtest_engine = BacktestEngine()

        success = await backtest_engine.initialize(
            provider=self.provider,
            symbols=self.symbols,
            start_time=self.start_time,
            end_time=self.end_time,
            resolutions=['1min'],
            timezone='UTC' if self.data_source == 'crypto' else 'Asia/Shanghai'
        )

        if not success:
            raise RuntimeError("Backtest engine initialization failed")

        # 运行回测（数据回放）
        await backtest_engine.run()

        # 获取IC分析结果
        ic_summary = ic_analyzer.get_ic_summary()

        # 清理
        backtest_engine.stop()
        factor_engine.clear_all_states()

        # 返回IC指标
        return {
            # IC指标
            'ic_mean': ic_summary.get('ic_mean', 0.0),
            'ic_std': ic_summary.get('ic_std', 0.0),
            'ic_ir': ic_summary.get('ic_ir', 0.0),  # IC信息比率
            'ic_positive_ratio': ic_summary.get('ic_positive_ratio', 0.0),

            # 样本信息
            'sample_count': ic_summary.get('sample_count', 0),
            'valid_ic_count': ic_summary.get('valid_ic_count', 0),

            # 参数记录
            'factor_type': factor_type,
            'factor_params': factor_params,
            'lookback_window': lookback_window,
            'forward_periods': forward_periods
        }


async def main():
    """主函数 - 因子有效性参数优化"""

    print("=" * 80)
    print("因子有效性参数优化系统")
    print("=" * 80)
    print("评估不同参数下因子的预测能力 (IC分析)")
    print("=" * 80)

    # ========================================================================
    # 配置区域
    # ========================================================================

    # 数据源配置
    DATA_SOURCE = 'crypto'
    SYMBOLS = ['BTCUSDT', 'ETHUSDT']

    # 回测时间范围
    START_TIME = "2025-09-01 00:00:00"
    END_TIME = "2025-09-30 23:59:59"

    # 因子类型选择
    FACTOR_TYPE = 'rsi'  # 'rsi', 'sma', 'ema'

    # 参数空间定义
    if FACTOR_TYPE == 'rsi':
        param_space = {
            'rsi_period': [5, 7, 10, 14, 20, 28, 30, 50],  # RSI周期
            'lookback_window': [20],  # IC计算窗口（固定）
            'forward_periods': [1]    # 前瞻期数（固定）
        }
        test_func_name = 'test_rsi_factor'

    elif FACTOR_TYPE == 'sma':
        param_space = {
            'sma_period': [5, 10, 20, 30, 50, 100, 200],
            'lookback_window': [20],
            'forward_periods': [1]
        }
        test_func_name = 'test_sma_factor'

    elif FACTOR_TYPE == 'ema':
        param_space = {
            'ema_period': [5, 10, 20, 30, 50, 100, 200],
            'lookback_window': [20],
            'forward_periods': [1]
        }
        test_func_name = 'test_ema_factor'

    # 优化目标
    OBJECTIVE_METRIC = 'ic_ir'  # 'ic_mean', 'ic_ir', 'ic_positive_ratio'

    # ========================================================================
    # 执行优化
    # ========================================================================

    print(f"\n配置信息:")
    print(f"  因子类型: {FACTOR_TYPE.upper()}")
    print(f"  数据源: {DATA_SOURCE}")
    print(f"  交易标的: {', '.join(SYMBOLS)}")
    print(f"  回测时间: {START_TIME} ~ {END_TIME}")
    print(f"  参数范围: {list(param_space.keys())[0]} = {param_space[list(param_space.keys())[0]]}")
    print(f"  优化目标: {OBJECTIVE_METRIC}")

    # 创建测试器
    tester = FactorICTester(
        data_source=DATA_SOURCE,
        symbols=SYMBOLS,
        start_time=START_TIME,
        end_time=END_TIME
    )

    # 获取测试函数
    test_func = getattr(tester, test_func_name)

    # 创建优化器
    optimizer = ParameterOptimizer(
        backtest_func=test_func,
        param_space=param_space,
        objective_metric=OBJECTIVE_METRIC,
        maximize=True,  # IC指标都是越大越好
        save_dir=f'参数优化/结果分析/factor_{FACTOR_TYPE}'
    )

    # 运行网格搜索
    print("\n" + "=" * 80)
    print("开始因子有效性测试...")
    print("=" * 80)

    results = await optimizer.grid_search()

    # ========================================================================
    # 结果分析
    # ========================================================================

    print("\n" + "=" * 80)
    print("因子有效性分析结果")
    print("=" * 80)

    # 获取最佳结果
    best = optimizer.get_best_result()

    print(f"\n🏆 最优参数:")
    print("-" * 80)
    if FACTOR_TYPE == 'rsi':
        print(f"RSI周期: {best.params['rsi_period']}")
    elif FACTOR_TYPE == 'sma':
        print(f"SMA周期: {best.params['sma_period']}")
    elif FACTOR_TYPE == 'ema':
        print(f"EMA周期: {best.params['ema_period']}")

    print(f"\nIC分析结果:")
    print(f"  IC均值: {best.metrics['ic_mean']:.6f}")
    print(f"  IC标准差: {best.metrics['ic_std']:.6f}")
    print(f"  IC信息比率 (IR): {best.metrics['ic_ir']:.6f}")
    print(f"  IC正值比例: {best.metrics['ic_positive_ratio']:.2%}")
    print(f"  有效样本数: {best.metrics['sample_count']}")

    # 解释IC值
    print(f"\n📊 IC值解释:")
    ic_mean = best.metrics['ic_mean']
    ic_ir = best.metrics['ic_ir']

    if abs(ic_mean) < 0.03:
        ic_level = "极弱"
    elif abs(ic_mean) < 0.05:
        ic_level = "弱"
    elif abs(ic_mean) < 0.10:
        ic_level = "中等"
    elif abs(ic_mean) < 0.15:
        ic_level = "较强"
    else:
        ic_level = "强"

    print(f"  IC均值 {ic_mean:.6f} 表示因子预测能力: {ic_level}")

    if ic_ir > 1.0:
        ir_level = "优秀"
    elif ic_ir > 0.5:
        ir_level = "良好"
    elif ic_ir > 0.3:
        ir_level = "一般"
    else:
        ir_level = "较弱"

    print(f"  IC信息比率 {ic_ir:.6f} 表示IC稳定性: {ir_level}")

    # Top 5结果
    print(f"\n📊 Top 5 参数:")
    print("-" * 100)
    print(f"{'排名':<4} {'周期':<8} {'IC均值':<12} {'IC标准差':<12} {'IC IR':<12} {'IC正比例':<10} {'样本数':<8}")
    print("-" * 100)

    top5 = optimizer.get_best_result(top_n=min(5, len(results)))
    for i, result in enumerate(top5, 1):
        param_key = list(param_space.keys())[0]  # 第一个参数（period）
        period = result.params[param_key]
        m = result.metrics

        print(f"{i:<4} {period:<8} {m['ic_mean']:<12.6f} {m['ic_std']:<12.6f} "
              f"{m['ic_ir']:<12.6f} {m['ic_positive_ratio']:<10.2%} {m['sample_count']:<8}")

    # 参数对IC的影响
    df = optimizer.get_results_dataframe()

    print(f"\n📈 参数对IC的影响:")
    print("-" * 80)

    param_key = list(param_space.keys())[0]
    for period in sorted(param_space[param_key]):
        period_df = df[df[f'param_{param_key}'] == period]
        avg_ic_mean = period_df['metric_ic_mean'].mean()
        avg_ic_ir = period_df['metric_ic_ir'].mean()
        print(f"  周期={period:3d}: IC均值={avg_ic_mean:8.6f}, IC IR={avg_ic_ir:8.6f}")

    # IC可视化建议
    print(f"\n💡 进一步分析建议:")
    print("-" * 80)
    print("1. 绘制IC时间序列图，观察IC的时间稳定性")
    print("2. 计算IC的自相关性，检验IC是否具有持续性")
    print("3. 分析不同市场状态下的IC表现（牛市/熊市/震荡）")
    print("4. 测试不同前瞻期数(forward_periods)的IC")
    print("5. 组合多个因子，计算复合IC")

    # 清理
    if tester.provider:
        tester.provider.disconnect()

    print("\n" + "=" * 80)
    print("✅ 因子有效性分析完成！")
    print("=" * 80)
    print(f"结果已保存至: {optimizer.save_dir}")
    print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())
