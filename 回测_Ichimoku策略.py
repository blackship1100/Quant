#!/usr/bin/env python3
"""
Ichimoku一目均衡表策略回测程序

策略逻辑：
1. 入场条件（所有条件必须同时满足）：
   - 云图看涨：先行带A > 先行带B (41周期前)
   - 突破确认：当前收盘价 > 25周期高点
   - 市川看涨信号：转换线 > 基准线
   - 趋势一致性：当前收盘价 > 171周期EMA
   - 状态记忆：没有先前的买入信号仍然有效

2. 出场条件（任一条件满足即平仓）：
   - 转换线 < 基准线
   - 当前收盘价 < 171周期EMA
"""

import asyncio
from datetime import datetime
from market.data.providers.clickhouse import ClickHouseProvider
from trading.strategies.library.ichimoku_strategy import IchimokuStrategy
from events import event_bus, KlineEvent
from events.base import EventHandler

# 新的模块
from trading.portfolio.portfolio_managers import BacktestPortfolioManager
from trading.portfolio.position_sizer import SizingMethod, PercentageSizer
from risk import RiskManager
from trading.execution import BacktestExecutionEngine
from analysis import PerformanceAnalyzer
from backtest import BacktestEngine

print("🎯 Ichimoku一目均衡表策略回测")
print("=" * 80)
print("📊 策略逻辑：多重确认入场 + 趋势跟踪出场")
print("=" * 80)


async def main():
    """Ichimoku策略回测主函数"""

    print("\n🏗️  系统初始化阶段")
    print("-" * 50)

    # 1. 初始化数据源
    print("1️⃣ 初始化数据源...")
    provider = ClickHouseProvider(
        table='crypto_spot_history_data_1min',  # 加密货币数据表
        resolution='1min',
        host='192.168.2.20',
        port=8123,
        username='default',
        password='qIU197346852',
        database='test'
    )

    if not provider.connect():
        print("❌ 数据库连接失败")
        return
    print("✅ 数据源连接成功")

    # 2. 创建Ichimoku策略
    print("\n2️⃣ 初始化Ichimoku策略...")

    # 使用默认参数（适合1分钟K线）
    ichimoku_strategy = IchimokuStrategy(
        name='ichimoku_strategy',
        tenkan_period=7,          # 转换线周期
        kijun_period=211,         # 基准线周期
        senkou_span_b_period=120, # 先行带B周期
        displacement=41,          # 位移周期
        breakout_period=25,       # 突破确认周期
        ema_period=171            # 趋势EMA周期
    )

    # 手动初始化策略（因为它不通过策略引擎注册）
    ichimoku_strategy.initialize()

    print("✅ Ichimoku策略初始化完成")
    print(f"   参数: 转换线={ichimoku_strategy.signal_generator.tenkan_period}, "
          f"基准线={ichimoku_strategy.signal_generator.kijun_period}")
    print(f"   先行带B={ichimoku_strategy.signal_generator.senkou_span_b_period}, "
          f"位移={ichimoku_strategy.signal_generator.displacement}")
    print(f"   突破周期={ichimoku_strategy.signal_generator.breakout_period}, "
          f"EMA周期={ichimoku_strategy.signal_generator.ema_period}")

    # 3. 初始化投资组合管理器
    print("\n3️⃣ 初始化投资组合管理器...")

    initial_capital = 100000.0  # 初始资金10万
    portfolio_manager = BacktestPortfolioManager(
        initial_cash=initial_capital,
        sizing_method=SizingMethod.PERCENTAGE
    )

    # 配置头寸计算器参数
    portfolio_manager.position_sizer.sizer = PercentageSizer(
        max_position_pct=0.95,  # 单个交易最大持仓95%（一次只做一个）
        cash_usage_pct=0.95     # 使用95%现金
    )

    # 设置风险参数
    portfolio_manager.set_risk_parameters(
        min_order_value=10.0,    # 最小单笔金额10元
        max_position_count=10    # 最多10个持仓
    )

    print("✅ 投资组合管理器初始化完成")
    print(f"   💰 初始资金: ${initial_capital:,.2f}")
    print(f"   📏 头寸计算: {SizingMethod.PERCENTAGE.value}")
    print(f"   📊 单笔最大持仓: 95%")

    # 4. 初始化风险管理器
    print("\n4️⃣ 初始化风险管理系统...")
    risk_manager = RiskManager()

    # 使用默认风险规则
    print("✅ 风险管理系统初始化完成")

    # 5. 初始化执行引擎
    print("\n5️⃣ 初始化执行引擎...")
    execution_engine = BacktestExecutionEngine()

    print("✅ 回测执行引擎启动")

    # 6. 初始化绩效分析器
    print("\n6️⃣ 初始化绩效分析系统...")
    performance_analyzer = PerformanceAnalyzer(initial_capital=initial_capital)
    event_bus.subscribe(KlineEvent, performance_analyzer)

    # 设置portfolio_manager与performance_analyzer的关联
    portfolio_manager._performance_analyzer = performance_analyzer

    print("✅ 绩效分析系统启动")

    # 7. 创建回测引擎
    print("\n7️⃣ 准备回测引擎...")
    backtest_engine = BacktestEngine()

    # 设置回测参数
    symbols = ['BTCUSDT', 'ETHUSDT']  # 测试BTC和ETH

    # 设置回测时间范围（根据实际数据可用性调整）
    start_time_str = "2025-06-14 00:00:00"  # 6个月数据
    end_time_str = "2025-07-14 23:59:59"

    print(f"📊 初始化回测引擎...")
    resolutions = ['1min']
    success = await backtest_engine.initialize(
        provider=provider,
        symbols=symbols,
        start_time=start_time_str,
        end_time=end_time_str,
        resolutions=resolutions,
        timezone='UTC'
    )

    if not success:
        print("❌ 回测引擎初始化失败")
        return

    print("✅ 回测引擎准备完毕")
    print(f"   📅 时间范围: {start_time_str} ~ {end_time_str}")
    print(f"   📈 币种: {', '.join(symbols)}")
    print(f"   🔀 分辨率: {', '.join(resolutions)}")

    # 8. 事件统计
    print("\n" + "=" * 80)
    print("🔥 启动Ichimoku策略回测")
    print("=" * 80)

    event_stats = {
        'KlineEvent': 0,
        'SignalEvent': 0,
        'OrderEvent': 0,
        'FillEvent': 0,
        'ErrorEvent': 0
    }

    # 创建事件监控器
    class SystemMonitor(EventHandler):
        def __init__(self):
            self.signal_count = 0
            self.buy_signals = 0
            self.sell_signals = 0

        def can_handle(self, event):
            return True

        async def handle(self, event):
            nonlocal event_stats

            if isinstance(event, KlineEvent):
                event_stats['KlineEvent'] += 1

                # 每1000个K线打印一次进度
                if event_stats['KlineEvent'] % 1000 == 0:
                    portfolio_summary = portfolio_manager.get_portfolio_summary()
                    print(f"\n📊 回测进度: 已处理 {event_stats['KlineEvent']} 个K线")
                    print(f"   💼 组合价值: ${portfolio_summary['total_value']:,.2f}")
                    print(f"   📈 信号统计: 买入={self.buy_signals}, 卖出={self.sell_signals}")

            from events.trading import SignalEvent
            if isinstance(event, SignalEvent):
                event_stats['SignalEvent'] += 1
                self.signal_count += 1

                if event.direction == "long":
                    self.buy_signals += 1
                    print(f"\n🔔 买入信号 #{self.buy_signals}")
                    print(f"   Symbol: {event.symbol}")
                    print(f"   Strength: {event.strength}")
                elif event.direction == "close_long":
                    self.sell_signals += 1
                    print(f"\n🔔 平仓信号 #{self.sell_signals}")
                    print(f"   Symbol: {event.symbol}")

            from events.trading import OrderEvent, FillEvent
            if isinstance(event, OrderEvent):
                event_stats['OrderEvent'] += 1
            elif isinstance(event, FillEvent):
                event_stats['FillEvent'] += 1
                # 更新绩效分析
                portfolio_value = portfolio_manager.get_total_portfolio_value()
                performance_analyzer.update_equity_curve(portfolio_value, event.timestamp)
                risk_manager.set_portfolio_value(portfolio_value)

    monitor = SystemMonitor()
    event_bus.subscribe(KlineEvent, monitor)
    from events.trading import SignalEvent, OrderEvent, FillEvent
    event_bus.subscribe(SignalEvent, monitor)
    event_bus.subscribe(OrderEvent, monitor)
    event_bus.subscribe(FillEvent, monitor)

    # 9. 开始回测
    try:
        print("⏳ 回测运行中...")
        print()

        await backtest_engine.run()

        print("\n✅ 回测执行完成")

    except KeyboardInterrupt:
        print("\n⏹️ 用户中断回测")

    # 10. 生成最终报告
    print("\n" + "=" * 80)
    print("📋 回测结果报告")
    print("=" * 80)

    # 事件处理统计
    print("\n📊 事件处理统计:")
    total_events = sum(event_stats.values())

    for event_type, count in event_stats.items():
        pct = (count / total_events * 100) if total_events > 0 else 0
        print(f"   {event_type:<18}: {count:>6} ({pct:>5.1f}%)")

    print(f"   {'总事件数':<15}: {total_events:>6}")

    # 投资组合最终状态
    final_summary = portfolio_manager.get_portfolio_summary()
    performance_metrics = portfolio_manager.get_performance_metrics()

    print(f"\n💼 投资组合最终状态:")
    print(f"   初始资金: ${performance_metrics['initial_capital']:,.2f}")
    print(f"   最终价值: ${final_summary['total_value']:,.2f}")
    print(f"   总收益:   ${performance_metrics['total_pnl']:,.2f}")
    print(f"   收益率:   {performance_metrics['total_return_pct']:+.2f}%")
    print(f"   现金余额: ${final_summary['cash_balance']:,.2f} ({final_summary['cash_ratio']:.1%})")
    print(f"   持仓价值: ${final_summary['positions_value']:,.2f}")
    print(f"   持仓数量: {final_summary['positions_count']} 个")

    # 绩效分析报告
    import time
    current_timestamp = int(time.time() * 1000)
    performance_analyzer.update_equity_curve(final_summary['total_value'], current_timestamp)

    final_metrics = performance_analyzer.get_current_metrics()

    print(f"\n📈 绩效分析报告:")
    print(f"   总收益率:   {final_metrics['total_return_pct']:+.2f}%")
    print(f"   夏普比率:   {final_metrics['sharpe_ratio']:.3f}")
    print(f"   最大回撤:   {final_metrics['max_drawdown_pct']:.2f}%")
    print(f"   波动率:     {final_metrics['volatility_pct']:.2f}%")
    print(f"   胜率:       {final_metrics['win_rate']:.1f}%")
    print(f"   盈亏比:     {final_metrics['profit_factor']:.2f}")
    print(f"   总交易数:   {final_metrics['total_trades']} 笔")
    print(f"   手续费:     ${final_metrics['total_commission']:,.2f}")

    # Ichimoku策略统计
    print(f"\n📊 Ichimoku策略统计:")
    print(f"   买入信号数: {monitor.buy_signals}")
    print(f"   平仓信号数: {monitor.sell_signals}")
    print(f"   信号转化率: {(event_stats['OrderEvent'] / max(event_stats['SignalEvent'], 1) * 100):.1f}%")
    print(f"   订单成交率: {(event_stats['FillEvent'] / max(event_stats['OrderEvent'], 1) * 100):.1f}%")

    # 显示最终持仓
    if final_summary['positions_count'] > 0:
        print(f"\n💎 最终持仓:")
        for symbol, pos_info in final_summary['positions'].items():
            print(f"   {symbol}: {pos_info['quantity']:,.8f} 个")
            print(f"      市值: ${pos_info['market_value']:,.2f}")
            print(f"      盈亏: ${pos_info['unrealized_pnl']:+,.2f}")

    # 导出报告
    print(f"\n📄 导出报告...")
    from analysis.report_manager import ReportManager, ReportMode

    report_manager = ReportManager(mode=ReportMode.BACKTEST)
    report_manager.register_data_source('performance', performance_analyzer)
    report_manager.register_data_source('backtest_engine', backtest_engine)
    report_manager.set_data_frequency('1min')  # 使用原始1分钟K线，精确显示交易信号

    report_path = report_manager.generate_report()
    print(f"   📊 报告已保存: {report_path}")

    # 清理资源
    print(f"\n🧹 清理系统资源...")

    performance_analyzer.clear_data()
    event_bus.clear_history()
    ichimoku_strategy.reset()

    backtest_engine.stop()
    provider.disconnect()

    print("\n" + "=" * 80)
    print("✅ Ichimoku策略回测完成!")
    print("=" * 80)
    print("🎉 策略特点:")
    print("   ✅ 多重确认入场 - 5个条件同时满足")
    print("   ✅ 趋势跟踪出场 - 转换线或EMA破位")
    print("   ✅ 云图支撑阻力 - 先行带判断趋势")
    print("   ✅ 突破确认 - 避免假突破")
    print("   ✅ EMA趋势过滤 - 确保与大趋势一致")
    print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())
