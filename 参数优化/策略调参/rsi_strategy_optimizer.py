#!/usr/bin/env python3
"""
RSI策略参数优化脚本

基于现有的回测系统进行参数优化
支持多种参数组合的系统化测试
"""

import asyncio
import sys
from pathlib import Path
from datetime import datetime

# 添加项目路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from optimizer.parameter_optimizer import ParameterOptimizer, create_param_grid
from market.data.providers.clickhouse import ClickHouseProvider
from backtest import BacktestEngine
from trading.strategies.registry import create_strategy, strategy_registry
from trading.portfolio.portfolio_managers import BacktestPortfolioManager
from trading.portfolio.position_sizer import SizingMethod, PercentageSizer
from risk import RiskManager
from risk.risk_rules import PositionConcentrationRule, ComplianceRule, SignalFrequencyRule
from trading.execution import BacktestExecutionEngine
from analysis import PerformanceAnalyzer
from events import event_bus, KlineEvent
from market.factors import factor_engine
from market.factors.registry import factor_registry


class RSIBacktestRunner:
    """RSI策略回测运行器 - 支持参数优化"""

    def __init__(
        self,
        data_source: str = 'crypto',  # 'crypto' 或 'hk_stock'
        symbols: list = None,
        start_time: str = "2025-09-01 00:00:00",
        end_time: str = "2025-09-30 23:59:59",
        initial_capital: float = 1000000.0
    ):
        self.data_source = data_source
        self.symbols = symbols or (['BTCUSDT', 'ETHUSDT'] if data_source == 'crypto' else ['00001.HK'])
        self.start_time = start_time
        self.end_time = end_time
        self.initial_capital = initial_capital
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
        else:  # hk_stock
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

    async def run_single_backtest(
        self,
        rsi_period: int,
        rsi_oversold: int = 30,
        rsi_overbought: int = 70,
        **kwargs
    ) -> dict:
        """
        运行单次回测

        Args:
            rsi_period: RSI周期
            rsi_oversold: 超卖阈值
            rsi_overbought: 超买阈值

        Returns:
            包含所有评价指标的字典
        """
        # 清理事件总线和因子引擎
        event_bus.clear_history()
        factor_engine.clear_all_states()

        # 1. 初始化数据源
        if self.provider is None:
            self._init_provider()

        # 2. 创建RSI因子
        rsi_factor = factor_registry.create_factor('rsi', period=rsi_period)
        factor_engine.register_factor(rsi_factor, resolution="1min")

        # 3. 创建RSI策略
        # 动态创建带参数的RSI策略
        from trading.strategies.library.rsi_strategy import RSIStrategy

        class DynamicRSIStrategy(RSIStrategy):
            """动态参数RSI策略"""
            def __init__(self, name, period, oversold, overbought):
                super().__init__(name)
                self.rsi_period = period
                self.oversold_threshold = oversold
                self.overbought_threshold = overbought

            def get_required_factors(self):
                return {
                    'rsi': {'period': self.rsi_period, 'resolution': '1min'}
                }

            def _on_factor_update(self, event):
                """根据RSI值生成信号"""
                from events import DirectionalSignal

                rsi_value = event.factors.get('rsi')
                if rsi_value is None:
                    return None

                symbol = event.symbol
                current_position = self.positions.get(symbol, 'none')

                # 超卖买入
                if rsi_value < self.oversold_threshold and current_position == 'none':
                    self.positions[symbol] = 'long'
                    return DirectionalSignal(
                        symbol=symbol,
                        direction='long',
                        strength=1.0,
                        strategy_id=self.name,
                        timestamp=event.timestamp
                    )

                # 超买卖出
                elif rsi_value > self.overbought_threshold and current_position == 'long':
                    self.positions[symbol] = 'none'
                    return DirectionalSignal(
                        symbol=symbol,
                        direction='close_long',
                        strength=1.0,
                        strategy_id=self.name,
                        timestamp=event.timestamp
                    )

                return None

        # 创建策略实例
        strategy_name = f'rsi_{rsi_period}_{rsi_oversold}_{rsi_overbought}'
        strategy = DynamicRSIStrategy(
            name=strategy_name,
            period=rsi_period,
            oversold=rsi_oversold,
            overbought=rsi_overbought
        )

        # 手动订阅事件
        from trading.strategies import strategy_engine as strat_engine
        strat_engine.register_strategy(strategy)

        # 4. 创建Portfolio Manager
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

        # 5. 创建Risk Manager
        risk_manager = RiskManager()
        risk_manager.risk_rules = [
            PositionConcentrationRule(max_position_pct=1.0, max_positions_count=1000),
            ComplianceRule(),
            SignalFrequencyRule(max_orders_per_hour=10000, max_orders_per_symbol_per_hour=10000)
        ]

        # 6. 创建Execution Engine
        execution_engine = BacktestExecutionEngine()

        # 7. 创建Performance Analyzer
        performance_analyzer = PerformanceAnalyzer(initial_capital=self.initial_capital)
        event_bus.subscribe(KlineEvent, performance_analyzer)
        portfolio_manager._performance_analyzer = performance_analyzer

        # 8. 创建并运行Backtest Engine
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

        # 运行回测
        await backtest_engine.run()

        # 9. 获取结果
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

        # 10. 清理
        backtest_engine.stop()
        strategy.reset()
        strat_engine.clear_all_states()
        factor_engine.clear_all_states()

        # 11. 返回评价指标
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
                'rsi_period': rsi_period,
                'rsi_oversold': rsi_oversold,
                'rsi_overbought': rsi_overbought
            }
        }


async def main():
    """主函数 - RSI参数优化"""

    print("=" * 80)
    print("RSI策略参数优化系统")
    print("=" * 80)
    print("基于现有回测框架的参数优化")
    print("=" * 80)

    # ========================================================================
    # 配置区域 - 根据需要修改
    # ========================================================================

    # 数据源配置
    DATA_SOURCE = 'crypto'  # 'crypto' 或 'hk_stock'
    SYMBOLS = ['BTCUSDT', 'ETHUSDT'] if DATA_SOURCE == 'crypto' else ['00001.HK', '00700.HK']

    # 回测时间范围
    START_TIME = "2025-09-01 00:00:00"
    END_TIME = "2025-09-30 23:59:59"

    # 初始资金
    INITIAL_CAPITAL = 1000000.0

    # 参数空间定义
    # 方案1: 小范围快速测试（推荐入门）
    param_space_quick = {
        'rsi_period': [7, 14, 21],          # 3个值
        'rsi_oversold': [20, 30],           # 2个值
        'rsi_overbought': [70, 80]          # 2个值
    }
    # 总组合: 3 × 2 × 2 = 12

    # 方案2: 中等范围全面测试
    param_space_medium = {
        'rsi_period': [5, 7, 10, 14, 20, 30],    # 6个值
        'rsi_oversold': [20, 25, 30, 35],        # 4个值
        'rsi_overbought': [65, 70, 75, 80]       # 4个值
    }
    # 总组合: 6 × 4 × 4 = 96

    # 方案3: 使用范围生成（更灵活）
    param_space_range = create_param_grid({
        'rsi_period': (5, 30, 5),        # 5到30，步长5
        'rsi_oversold': (20, 40, 5),     # 20到40，步长5
        'rsi_overbought': (60, 80, 5)    # 60到80，步长5
    })
    # 总组合: 6 × 5 × 5 = 150

    # 选择使用的参数空间
    PARAM_SPACE = param_space_quick  # 可以改为 param_space_medium 或 param_space_range

    # 优化目标
    OBJECTIVE_METRIC = 'sharpe_ratio'  # 'sharpe_ratio', 'total_return_pct', 'calmar_ratio', 等

    # 优化方法
    OPTIMIZATION_METHOD = 'grid'  # 'grid' 或 'random'
    RANDOM_ITERATIONS = 20  # 如果使用随机搜索

    # ========================================================================
    # 执行优化
    # ========================================================================

    print(f"\n配置信息:")
    print(f"  数据源: {DATA_SOURCE}")
    print(f"  交易标的: {', '.join(SYMBOLS)}")
    print(f"  回测时间: {START_TIME} ~ {END_TIME}")
    print(f"  初始资金: ${INITIAL_CAPITAL:,.0f}")
    print(f"  参数空间: {len(PARAM_SPACE['rsi_period'])} × {len(PARAM_SPACE['rsi_oversold'])} × {len(PARAM_SPACE['rsi_overbought'])} = {len(PARAM_SPACE['rsi_period']) * len(PARAM_SPACE['rsi_oversold']) * len(PARAM_SPACE['rsi_overbought'])} 组合")
    print(f"  优化目标: {OBJECTIVE_METRIC}")
    print(f"  优化方法: {'网格搜索' if OPTIMIZATION_METHOD == 'grid' else '随机搜索'}")

    # 创建回测运行器
    runner = RSIBacktestRunner(
        data_source=DATA_SOURCE,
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
        maximize=True if OBJECTIVE_METRIC in ['sharpe_ratio', 'total_return_pct', 'calmar_ratio', 'profit_factor'] else False,
        save_dir=f'参数优化/结果分析/rsi_{DATA_SOURCE}'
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
    print(f"RSI周期: {best.params['rsi_period']}")
    print(f"超卖阈值: {best.params['rsi_oversold']}")
    print(f"超买阈值: {best.params['rsi_overbought']}")
    print(f"\n表现指标:")
    print(f"  {OBJECTIVE_METRIC}: {best.metrics[OBJECTIVE_METRIC]:.4f}")
    print(f"  总收益率: {best.metrics['total_return_pct']:.2f}%")
    print(f"  Sharpe比率: {best.metrics['sharpe_ratio']:.4f}")
    print(f"  Calmar比率: {best.metrics['calmar_ratio']:.4f}")
    print(f"  最大回撤: {best.metrics['max_drawdown_pct']:.2f}%")
    print(f"  胜率: {best.metrics['win_rate']:.1f}%")
    print(f"  盈亏比: {best.metrics['profit_factor']:.2f}")
    print(f"  总交易次数: {best.metrics['total_trades']}")

    # Top 10结果
    print(f"\n📊 Top 10 参数组合:")
    print("-" * 120)
    print(f"{'排名':<4} {'RSI周期':<8} {'超卖':<6} {'超买':<6} "
          f"{'Sharpe':<8} {'收益率':<10} {'最大回撤':<10} {'胜率':<8} {'盈亏比':<8} {'交易数':<8}")
    print("-" * 120)

    top10 = optimizer.get_best_result(top_n=10)
    for i, result in enumerate(top10, 1):
        p = result.params
        m = result.metrics
        print(f"{i:<4} {p['rsi_period']:<8} {p['rsi_oversold']:<6} {p['rsi_overbought']:<6} "
              f"{m['sharpe_ratio']:<8.3f} {m['total_return_pct']:>8.2f}% "
              f"{m['max_drawdown_pct']:>8.2f}% {m['win_rate']:>6.1f}% "
              f"{m['profit_factor']:>6.2f} {m['total_trades']:>6}")

    # 参数影响分析
    df = optimizer.get_results_dataframe()

    print(f"\n📈 参数影响分析:")
    print("-" * 80)

    # RSI周期影响
    print(f"\n1. RSI周期对{OBJECTIVE_METRIC}的影响:")
    for period in sorted(PARAM_SPACE['rsi_period']):
        period_df = df[df['param_rsi_period'] == period]
        avg_obj = period_df[f'metric_{OBJECTIVE_METRIC}'].mean()
        avg_return = period_df['metric_total_return_pct'].mean()
        count = len(period_df)
        print(f"  周期={period:2d}: 平均{OBJECTIVE_METRIC}={avg_obj:7.4f}, "
              f"平均收益={avg_return:6.2f}%, 样本数={count}")

    # 超卖阈值影响
    print(f"\n2. 超卖阈值对{OBJECTIVE_METRIC}的影响:")
    for threshold in sorted(PARAM_SPACE['rsi_oversold']):
        threshold_df = df[df['param_rsi_oversold'] == threshold]
        avg_obj = threshold_df[f'metric_{OBJECTIVE_METRIC}'].mean()
        avg_return = threshold_df['metric_total_return_pct'].mean()
        count = len(threshold_df)
        print(f"  阈值={threshold:2d}: 平均{OBJECTIVE_METRIC}={avg_obj:7.4f}, "
              f"平均收益={avg_return:6.2f}%, 样本数={count}")

    # 超买阈值影响
    print(f"\n3. 超买阈值对{OBJECTIVE_METRIC}的影响:")
    for threshold in sorted(PARAM_SPACE['rsi_overbought']):
        threshold_df = df[df['param_rsi_overbought'] == threshold]
        avg_obj = threshold_df[f'metric_{OBJECTIVE_METRIC}'].mean()
        avg_return = threshold_df['metric_total_return_pct'].mean()
        count = len(threshold_df)
        print(f"  阈值={threshold:2d}: 平均{OBJECTIVE_METRIC}={avg_obj:7.4f}, "
              f"平均收益={avg_return:6.2f}%, 样本数={count}")

    # 稳定性分析
    print(f"\n🔍 稳定性分析:")
    print("-" * 80)
    print(f"{OBJECTIVE_METRIC}统计:")
    print(f"  最大值: {df[f'metric_{OBJECTIVE_METRIC}'].max():.4f}")
    print(f"  最小值: {df[f'metric_{OBJECTIVE_METRIC}'].min():.4f}")
    print(f"  平均值: {df[f'metric_{OBJECTIVE_METRIC}'].mean():.4f}")
    print(f"  标准差: {df[f'metric_{OBJECTIVE_METRIC}'].std():.4f}")
    print(f"  中位数: {df[f'metric_{OBJECTIVE_METRIC}'].median():.4f}")

    # 过拟合检测
    print(f"\n⚠️  过拟合风险评估:")
    print("-" * 80)

    obj_std = df[f'metric_{OBJECTIVE_METRIC}'].std()
    obj_mean = df[f'metric_{OBJECTIVE_METRIC}'].mean()

    if obj_std > 0.3:
        print(f"  ⚠️  {OBJECTIVE_METRIC}波动较大(std={obj_std:.3f})，建议进行样本外验证")
    else:
        print(f"  ✅ {OBJECTIVE_METRIC}相对稳定(std={obj_std:.3f})")

    if best.metrics[OBJECTIVE_METRIC] > obj_mean * 1.5:
        print(f"  ⚠️  最优参数表现远超平均({best.metrics[OBJECTIVE_METRIC]:.3f} vs {obj_mean:.3f})，可能存在过拟合")
        print(f"     建议：在不同时间段进行验证")
    else:
        print(f"  ✅ 最优参数表现在合理范围内")

    # 清理
    if runner.provider:
        runner.provider.disconnect()

    print("\n" + "=" * 80)
    print("✅ 参数优化完成！")
    print("=" * 80)
    print(f"结果已保存至: {optimizer.save_dir}")
    print("\n📋 下一步建议:")
    print("1. 在不同时间段验证最优参数（避免过拟合）")
    print("2. 分析参数敏感性（参数微小变化对结果的影响）")
    print("3. 结合市场环境分析（牛市/熊市/震荡市表现）")
    print("4. 进行样本外测试（Walk-Forward Analysis）")
    print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())
