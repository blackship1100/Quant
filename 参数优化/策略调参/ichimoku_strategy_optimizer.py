#!/usr/bin/env python3
"""
Ichimoku一目均衡表策略参数优化脚本

基于现有的回测系统进行参数优化
专门针对Ichimoku策略的6个核心参数进行优化
"""

import asyncio
import sys
from pathlib import Path

# 添加项目路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from optimizer.parameter_optimizer import ParameterOptimizer, create_param_grid
from market.data.providers.clickhouse import ClickHouseProvider
from backtest import BacktestEngine
from trading.strategies.registry import create_strategy, strategy_registry
from trading.strategies.library.ichimoku_strategy import IchimokuStrategy
from trading.portfolio.portfolio_managers import BacktestPortfolioManager
from trading.portfolio.position_sizer import SizingMethod, PercentageSizer
from risk import RiskManager
from risk.risk_rules import PositionConcentrationRule, ComplianceRule, SignalFrequencyRule
from trading.execution import BacktestExecutionEngine
from analysis import PerformanceAnalyzer
from events import event_bus, KlineEvent
from trading.strategies import strategy_engine


class IchimokuBacktestRunner:
    """Ichimoku策略回测运行器 - 支持参数优化"""

    def __init__(
        self,
        symbols: list = None,
        start_time: str = "2025-09-01 00:00:00",
        end_time: str = "2025-09-30 23:59:59",
        initial_capital: float = 1000000.0
    ):
        self.symbols = symbols or ['BTCUSDT', 'ETHUSDT']
        self.start_time = start_time
        self.end_time = end_time
        self.initial_capital = initial_capital
        self.provider = None

    def _init_provider(self):
        """初始化数据源"""
        self.provider = ClickHouseProvider(
            table='crypto_spot_history_data',
            resolution='1min',
            host='192.168.2.20',
            port=8123,
            username='default',
            password='qIU197346852',
            database='test'
        )

        if not self.provider.connect():
            raise RuntimeError("数据库连接失败")

    async def run_single_backtest(
        self,
        tenkan_period: int,
        kijun_period: int,
        senkou_span_b_period: int,
        displacement: int,
        breakout_period: int,
        ema_period: int
    ) -> dict:
        """
        运行单次回测

        Args:
            tenkan_period: 转换线周期
            kijun_period: 基准线周期
            senkou_span_b_period: 先行带B周期
            displacement: 位移周期
            breakout_period: 突破周期
            ema_period: EMA周期

        Returns:
            包含所有评价指标的字典
        """
        # 清理事件总线
        event_bus.clear_history()
        strategy_engine.clear_all_states()

        # 1. 初始化数据源
        if self.provider is None:
            self._init_provider()

        # 2. 创建Ichimoku策略
        class DynamicIchimokuStrategy(IchimokuStrategy):
            """动态参数Ichimoku策略"""
            def __init__(self, name, **params):
                # 直接调用父类__init__，传递所有参数
                super().__init__(
                    name=name,
                    tenkan_period=params['tenkan_period'],
                    kijun_period=params['kijun_period'],
                    senkou_span_b_period=params['senkou_span_b_period'],
                    displacement=params['displacement'],
                    breakout_period=params['breakout_period'],
                    ema_period=params['ema_period']
                )

        # 创建策略实例
        strategy_name = f'ichimoku_{tenkan_period}_{kijun_period}_{senkou_span_b_period}_{displacement}'
        strategy = DynamicIchimokuStrategy(
            name=strategy_name,
            tenkan_period=tenkan_period,
            kijun_period=kijun_period,
            senkou_span_b_period=senkou_span_b_period,
            displacement=displacement,
            breakout_period=breakout_period,
            ema_period=ema_period
        )

        # 注册策略
        strategy_engine.register_strategy(strategy)

        # 3. 创建Portfolio Manager
        portfolio_manager = BacktestPortfolioManager(
            initial_cash=self.initial_capital,
            sizing_method=SizingMethod.PERCENTAGE
        )

        portfolio_manager.position_sizer.sizer = PercentageSizer(
            max_position_pct=0.33,
            cash_usage_pct=0.95
        )

        portfolio_manager.set_risk_parameters(
            min_order_value=1.0,
            max_position_count=100
        )

        # 4. 创建Risk Manager
        risk_manager = RiskManager()
        risk_manager.risk_rules = [
            PositionConcentrationRule(max_position_pct=1.0, max_positions_count=1000),
            ComplianceRule(),
            SignalFrequencyRule(max_orders_per_hour=10000, max_orders_per_symbol_per_hour=10000)
        ]

        # 5. 创建Execution Engine
        execution_engine = BacktestExecutionEngine()

        # 6. 创建Performance Analyzer
        performance_analyzer = PerformanceAnalyzer(initial_capital=self.initial_capital)
        event_bus.subscribe(KlineEvent, performance_analyzer)
        portfolio_manager._performance_analyzer = performance_analyzer

        # 7. 创建并运行Backtest Engine
        backtest_engine = BacktestEngine()

        success = await backtest_engine.initialize(
            provider=self.provider,
            symbols=self.symbols,
            start_time=self.start_time,
            end_time=self.end_time,
            resolutions=['1min'],
            timezone='UTC'
        )

        if not success:
            raise RuntimeError("Backtest engine initialization failed")

        # 运行回测
        await backtest_engine.run()

        # 8. 获取结果
        final_summary = portfolio_manager.get_portfolio_summary()
        performance_metrics = portfolio_manager.get_performance_metrics()

        # 更新最终权益曲线
        import time
        current_timestamp = int(time.time() * 1000)
        performance_analyzer.update_equity_curve(
            final_summary['total_value'],
            current_timestamp
        )
        final_metrics = performance_analyzer.get_current_metrics()

        # 9. 清理
        backtest_engine.stop()
        strategy.reset()
        strategy_engine.clear_all_states()

        # 10. 返回评价指标
        return {
            # 收益指标
            'total_return_pct': performance_metrics['total_return_pct'],
            'total_pnl': performance_metrics['total_pnl'],
            'final_value': final_summary['total_value'],

            # 风险调整后收益
            'sharpe_ratio': final_metrics['sharpe_ratio'],
            'sortino_ratio': final_metrics.get('sortino_ratio', 0.0),
            'calmar_ratio': (performance_metrics['total_return_pct'] / 100) / max(abs(final_metrics['max_drawdown_pct']) / 100, 0.01),

            # 风险指标
            'max_drawdown_pct': final_metrics['max_drawdown_pct'],
            'volatility_pct': final_metrics['volatility_pct'],

            # 交易指标
            'total_trades': final_metrics['total_trades'],
            'win_rate': final_metrics['win_rate'],
            'profit_factor': final_metrics['profit_factor'],

            # 成本
            'total_commission': final_metrics['total_commission'],

            # 参数记录
            'params': {
                'tenkan_period': tenkan_period,
                'kijun_period': kijun_period,
                'senkou_span_b_period': senkou_span_b_period,
                'displacement': displacement,
                'breakout_period': breakout_period,
                'ema_period': ema_period
            }
        }


async def main():
    """主函数 - Ichimoku参数优化"""

    print("=" * 80)
    print("Ichimoku一目均衡表策略参数优化系统")
    print("=" * 80)

    # ========================================================================
    # 配置区域 - 根据需要修改
    # ========================================================================

    # 交易标的
    SYMBOLS = ['BTCUSDT', 'ETHUSDT']

    # 回测时间范围（使用较短时间段加快测试）
    START_TIME = "2025-09-01 00:00:00"
    END_TIME = "2025-09-30 23:59:59"

    # 初始资金
    INITIAL_CAPITAL = 1000000.0

    # 参数空间定义
    # 方案1: 测试倍数（快速）- 测试不同的参数倍数（基于经典参数）
    base_params = {
        'tenkan': 7,
        'kijun': 211,
        'senkou_b': 120,
        'displacement': 41,
        'breakout': 25,
        'ema': 171
    }

    multipliers = [1, 5, 10, 15, 20]  # 测试不同倍数

    param_space_multiplier = {
        'tenkan_period': [base_params['tenkan'] * m for m in multipliers],
        'kijun_period': [base_params['kijun'] * m for m in multipliers],
        'senkou_span_b_period': [base_params['senkou_b'] * m for m in multipliers],
        'displacement': [base_params['displacement'] * m for m in multipliers],
        'breakout_period': [base_params['breakout'] * m for m in multipliers],
        'ema_period': [base_params['ema'] * m for m in multipliers]
    }
    # 注意：这会产生 5^6 = 15,625 种组合，非常多！

    # 方案2: 固定倍数，只测试关键参数（推荐）
    MULTIPLIER = 15  # 使用15倍参数

    param_space_key_params = {
        'tenkan_period': [int(base_params['tenkan'] * MULTIPLIER)],  # 固定
        'kijun_period': [int(base_params['kijun'] * m) for m in [10, 15, 20]],  # 测试3个值
        'senkou_span_b_period': [int(base_params['senkou_b'] * m) for m in [10, 15, 20]],  # 测试3个值
        'displacement': [int(base_params['displacement'] * MULTIPLIER)],  # 固定
        'breakout_period': [int(base_params['breakout'] * MULTIPLIER)],  # 固定
        'ema_period': [int(base_params['ema'] * MULTIPLIER)]  # 固定
    }
    # 组合: 1 × 3 × 3 × 1 × 1 × 1 = 9

    # 方案3: 原始参数范围测试（经典配置）
    param_space_classic = {
        'tenkan_period': [7, 9, 11],           # 转换线
        'kijun_period': [20, 26, 30],          # 基准线
        'senkou_span_b_period': [40, 52, 60],  # 先行带B
        'displacement': [20, 26, 30],          # 位移
        'breakout_period': [20, 25, 30],       # 突破
        'ema_period': [50, 100, 150]           # EMA
    }
    # 组合: 3^6 = 729（较多，慎用）

    # 选择使用的参数空间
    PARAM_SPACE = param_space_key_params  # 推荐使用这个

    # 优化目标
    OBJECTIVE_METRIC = 'sharpe_ratio'

    # 优化方法
    OPTIMIZATION_METHOD = 'grid'  # 'grid' 或 'random'
    RANDOM_ITERATIONS = 50

    # ========================================================================
    # 执行优化
    # ========================================================================

    total_combinations = 1
    for values in PARAM_SPACE.values():
        total_combinations *= len(values)

    print(f"\n配置信息:")
    print(f"  交易标的: {', '.join(SYMBOLS)}")
    print(f"  回测时间: {START_TIME} ~ {END_TIME}")
    print(f"  初始资金: ${INITIAL_CAPITAL:,.0f}")
    print(f"  总参数组合: {total_combinations}")
    print(f"  优化目标: {OBJECTIVE_METRIC}")
    print(f"  优化方法: {'网格搜索' if OPTIMIZATION_METHOD == 'grid' else '随机搜索'}")

    if total_combinations > 100:
        print(f"\n⚠️  警告: 参数组合数({total_combinations})较多，可能需要很长时间！")
        print(f"  建议: 减少参数范围 或 使用随机搜索")
        response = input("\n是否继续？(y/n): ")
        if response.lower() != 'y':
            print("已取消")
            return

    # 创建回测运行器
    runner = IchimokuBacktestRunner(
        symbols=SYMBOLS,
        start_time=START_TIME,
        end_time=END_TIME,
        initial_capital=INITIAL_CAPITAL
    )

    # 创建优化器
    optimizer = ParameterOptimizer(
        backtest_func=runner.run_single_backtest,
        param_space=PARAM_SPACE,
        objective_metric=OBJECTIVE_METRIC,
        maximize=True,
        save_dir='参数优化/结果分析/ichimoku_crypto'
    )

    # 运行优化
    print("\n" + "=" * 80)
    print("开始参数优化...")
    print("=" * 80)

    if OPTIMIZATION_METHOD == 'grid':
        results = await optimizer.grid_search()
    else:
        results = await optimizer.random_search(n_iterations=RANDOM_ITERATIONS)

    # ========================================================================
    # 结果分析
    # ========================================================================

    print("\n" + "=" * 80)
    print("详细结果分析")
    print("=" * 80)

    # 获取最佳结果
    best = optimizer.get_best_result()

    print(f"\n🏆 最优参数组合:")
    print("-" * 80)
    print(f"转换线周期: {best.params['tenkan_period']}")
    print(f"基准线周期: {best.params['kijun_period']}")
    print(f"先行带B周期: {best.params['senkou_span_b_period']}")
    print(f"位移周期: {best.params['displacement']}")
    print(f"突破周期: {best.params['breakout_period']}")
    print(f"EMA周期: {best.params['ema_period']}")
    print(f"\n表现指标:")
    print(f"  {OBJECTIVE_METRIC}: {best.metrics[OBJECTIVE_METRIC]:.4f}")
    print(f"  总收益率: {best.metrics['total_return_pct']:.2f}%")
    print(f"  Sharpe比率: {best.metrics['sharpe_ratio']:.4f}")
    print(f"  最大回撤: {best.metrics['max_drawdown_pct']:.2f}%")
    print(f"  胜率: {best.metrics['win_rate']:.1f}%")
    print(f"  总交易次数: {best.metrics['total_trades']}")

    # Top 5结果
    print(f"\n📊 Top 5 参数组合:")
    print("-" * 140)

    top5 = optimizer.get_best_result(top_n=5)
    for i, result in enumerate(top5, 1):
        p = result.params
        m = result.metrics
        print(f"\n第{i}名: Sharpe={m['sharpe_ratio']:.3f}, 收益={m['total_return_pct']:.2f}%")
        print(f"  参数: 转换={p['tenkan_period']}, 基准={p['kijun_period']}, "
              f"先行B={p['senkou_span_b_period']}, 位移={p['displacement']}, "
              f"突破={p['breakout_period']}, EMA={p['ema_period']}")

    # 参数影响分析
    df = optimizer.get_results_dataframe()

    print(f"\n📈 参数影响分析:")
    print("-" * 80)

    # 分析每个参数的影响
    param_names = {
        'tenkan_period': '转换线周期',
        'kijun_period': '基准线周期',
        'senkou_span_b_period': '先行带B周期',
        'displacement': '位移周期',
        'breakout_period': '突破周期',
        'ema_period': 'EMA周期'
    }

    for param_key, param_name in param_names.items():
        if len(PARAM_SPACE[param_key]) > 1:  # 只分析有多个值的参数
            print(f"\n{param_name}:")
            for value in sorted(PARAM_SPACE[param_key]):
                value_df = df[df[f'param_{param_key}'] == value]
                avg_obj = value_df[f'metric_{OBJECTIVE_METRIC}'].mean()
                avg_return = value_df['metric_total_return_pct'].mean()
                count = len(value_df)
                print(f"  {value:5d}: {OBJECTIVE_METRIC}={avg_obj:7.4f}, "
                      f"收益={avg_return:6.2f}%, 样本={count}")

    # 稳定性分析
    print(f"\n🔍 稳定性分析:")
    print("-" * 80)
    obj_mean = df[f'metric_{OBJECTIVE_METRIC}'].mean()
    obj_std = df[f'metric_{OBJECTIVE_METRIC}'].std()
    print(f"{OBJECTIVE_METRIC}统计:")
    print(f"  平均值: {obj_mean:.4f}")
    print(f"  标准差: {obj_std:.4f}")
    print(f"  变异系数: {abs(obj_std/obj_mean):.2%}")

    # 清理
    if runner.provider:
        runner.provider.disconnect()

    print("\n" + "=" * 80)
    print("✅ 参数优化完成！")
    print("=" * 80)
    print(f"结果已保存至: {optimizer.save_dir}")
    print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())
