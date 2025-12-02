#!/usr/bin/env python3
"""
Ichimoku云图策略回测系统 - 带详细注释版

事件驱动的量化交易回测系统，专门用于测试Ichimoku策略

【重要】调整时间框架分辨率的两个位置：
1. 第51-52行：ClickHouseProvider的table和resolution参数
2. 第178行：resolutions列表
"""

import asyncio
from datetime import datetime
from market.data.providers.clickhouse import ClickHouseProvider
from trading.strategies import strategy_engine
from events import event_bus
from events import (
    SystemStartEvent, SystemStopEvent, ErrorEvent,
    KlineEvent, SignalEvent, OrderEvent, FillEvent
)
from events.base import EventHandler
from trading.strategies.registry import create_strategy
from backtest import BacktestEngine

# 核心模块
from trading.portfolio.portfolio_managers import BacktestPortfolioManager
from trading.portfolio.position_sizer import SizingMethod, PercentageSizer
from risk import RiskManager
from trading.execution import BacktestExecutionEngine
from analysis import PerformanceAnalyzer

print("=" * 80)
print("Ichimoku云图策略回测系统")
print("=" * 80)
print("事件流: KlineEvent -> SignalEvent -> OrderEvent -> FillEvent -> PerformanceUpdate")
print("=" * 80)


async def main():
    """Ichimoku策略回测主流程"""

    # ========================================================================
    # 系统启动事件
    # ========================================================================
    system_start_event = SystemStartEvent(
        mode='backtest',  # 回测模式
        config={'test_mode': True, 'initial_capital': 1000000.0}  # 初始资金100万
    )
    await event_bus.publish(system_start_event)

    print("\n系统初始化阶段")
    print("-" * 50)

    # ========================================================================
    # 1. 初始化数据源
    # ========================================================================
    print("1. 初始化数据源...")

    # 【重要】时间框架调整位置 #1
    # table: 数据表名（包含分辨率后缀）
    # resolution: 数据分辨率（必须与表名后缀匹配）
    #
    # 如果要改成15分钟数据：
    #   table='crypto_spot_history_data_15min'  或  table='hk_stock_history_data_15min'
    #   resolution='15min'
    provider = ClickHouseProvider(
        table='crypto_spot_history_data_1min',  # 👈 调整表名（加密货币现货1分钟数据）
        resolution='15min',  # 👈 调整分辨率：'1min', '5min', '15min', '1h', '1d'
        host='192.168.2.20',      # ClickHouse服务器地址
        port=8123,                # HTTP端口
        username='default',       # 用户名
        password='qIU197346852',  # 密码
        database='test'           # 数据库名
    )

    # 连接数据库
    if not provider.connect():
        print("❌ 数据库连接失败")
        return
    print("✅ 数据源连接成功")

    # ========================================================================
    # 2. 创建Ichimoku策略
    # ========================================================================
    print("\n2. 初始化Ichimoku策略...")

    # 导入Ichimoku策略类
    from trading.strategies.library.ichimoku_strategy import IchimokuStrategy
    from trading.strategies.registry import strategy_registry

    # 手动注册Ichimoku策略类到策略注册表
    strategy_registry.register_strategy_class('ichimoku', IchimokuStrategy)

    # 创建策略实例
    # Ichimoku云图策略基于以下5条线：
    #   - 转换线(Tenkan-sen): 9期中点
    #   - 基准线(Kijun-sen): 26期中点
    #   - 先行跨度A(Senkou Span A): (转换线+基准线)/2，向前移26期
    #   - 先行跨度B(Senkou Span B): 52期中点，向前移26期
    #   - 延迟线(Chikou Span): 收盘价，向后移26期
    ichimoku_strategy = create_strategy('ichimoku', name='ichimoku_backtest')

    # 注册策略
    # 注意：Ichimoku策略直接监听KlineEvent（不依赖因子）
    # 但我们仍然在strategy_engine中注册以保持一致性
    strategy_engine.register_strategy(ichimoku_strategy)
    print("✅ 策略注册: Ichimoku云图策略")

    # ========================================================================
    # 3. 初始化投资组合管理器
    # ========================================================================
    print("\n3. 初始化投资组合管理器...")

    # 创建回测专用的投资组合管理器
    portfolio_manager = BacktestPortfolioManager(
        initial_cash=10000,  # 初始资金
        sizing_method=SizingMethod.PERCENTAGE  # 头寸计算方法：百分比法
    )

    # 配置头寸计算器参数
    portfolio_manager.position_sizer.sizer = PercentageSizer(
        max_position_pct=0.33,  # 单股票最大持仓33%
        cash_usage_pct=0.95     # 使用95%现金，保留5%缓冲
    )

    # 设置风险参数
    portfolio_manager.set_risk_parameters(
        min_order_value=1.0,      # 最小单笔金额1元（几乎不限制）
        max_position_count=100    # 最多100只股票（几乎不限制）
    )

    print("✅ 投资组合管理器初始化完成")
    print(f"   💰 初始资金: ${10000:,.2f}")
    print(f"   📏 头寸计算: {SizingMethod.PERCENTAGE.value}")
    print(f"   📊 单股最大持仓: 33%")

    # ========================================================================
    # 4. 初始化风险管理器
    # ========================================================================
    print("\n4. 初始化风险管理系统...")
    risk_manager = RiskManager()

    # 导入风险规则
    from risk.risk_rules import (
        PositionConcentrationRule,  # 持仓集中度规则
        ComplianceRule,             # 合规规则（交易时间、黑名单）
        SignalFrequencyRule         # 信号频率规则
    )

    # 设置风险规则（测试环境放宽限制）
    risk_manager.risk_rules = [
        PositionConcentrationRule(
            max_position_pct=1.0,      # 单只股票最大持仓100%（不限制）
            max_positions_count=1000   # 最多1000只股票（不限制）
        ),
        ComplianceRule(),  # 合规规则（启用）
        SignalFrequencyRule(
            max_orders_per_hour=10000,           # 每小时最多10000笔（不限制）
            max_orders_per_symbol_per_hour=10000 # 单股每小时最多10000笔（不限制）
        )
    ]

    # 配置合规规则
    compliance_rule = risk_manager.get_compliance_rule()
    if compliance_rule:
        # 添加黑名单股票（示例）
        compliance_rule.add_to_blacklist(['RISK.HK'])

        # 设置交易时间限制（港股时间）
        # 时间单位：分钟（从0点开始计算）
        compliance_rule.trading_hours = [
            {'start': 0 * 60, 'end': 23 * 60 + 59}
        ]

    print("✅ 风险管理系统初始化完成")

    # ========================================================================
    # 5. 初始化执行引擎
    # ========================================================================
    print("\n5. 初始化执行引擎...")
    execution_engine = BacktestExecutionEngine()
    print("✅ 回测执行引擎启动")

    # ========================================================================
    # 6. 初始化绩效分析器
    # ========================================================================
    print("\n6. 初始化绩效分析系统...")

    # 创建绩效分析器
    performance_analyzer = PerformanceAnalyzer(initial_capital=1000000.0)

    # 让绩效分析器订阅市场数据事件
    event_bus.subscribe(KlineEvent, performance_analyzer)

    # 设置portfolio_manager与performance_analyzer的关联
    portfolio_manager._performance_analyzer = performance_analyzer

    print("✅ 绩效分析系统启动")

    # ========================================================================
    # 7. 添加信号监控
    # ========================================================================
    print("\n7. 添加信号监控...")

    class SignalMonitor(EventHandler):
        """信号监控器 - 记录所有交易信号"""
        def __init__(self):
            self.signals = []  # 存储所有信号

        def can_handle(self, event):
            """判断是否能处理该事件"""
            return isinstance(event, SignalEvent)

        async def handle(self, event):
            """处理信号事件"""
            if isinstance(event, SignalEvent):
                self.signals.append(event)

    signal_monitor = SignalMonitor()
    event_bus.subscribe(SignalEvent, signal_monitor)
    print("✅ 信号监控已启用")

    # ========================================================================
    # 8. 创建回测引擎
    # ========================================================================
    print("\n8. 准备回测引擎...")
    backtest_engine = BacktestEngine()

    # 回测股票池
    # 港股代码：00001.HK=长和, 00002.HK=中电控股, 00003.HK=香港中华煤气
    # 加密货币代码：BTCUSDT, ETHUSDT, BNBUSDT 等
    symbols = ['BTCUSDT', 'ETHUSDT']

    # 设置回测时间范围
    # 注意：确保数据库中有这个时间段的数据
    start_time_str = "2025-05-30 00:00:00"
    end_time_str = "2025-10-12 23:59:59"

    print(f"📊 初始化回测引擎...")

    # 【重要】时间框架调整位置 #2
    # 支持多分辨率回测
    # 可以同时使用多个时间框架进行多周期策略
    resolutions = ['15min']  # 👈 调整时间框架：改为['15min']使用15分钟数据

    # 初始化回测引擎
    success = await backtest_engine.initialize(
        provider=provider,     # 数据提供者
        symbols=symbols,       # 股票/币种列表
        start_time=start_time_str,  # 开始时间
        end_time=end_time_str,      # 结束时间
        resolutions=resolutions,    # 时间分辨率列表
        timezone='Asia/Shanghai'    # 时区
    )

    if not success:
        print("❌ 回测引擎初始化失败")
        return

    print("✅ 回测引擎准备完毕")
    print(f"   📅 时间范围: {start_time_str} ~ {end_time_str}")
    print(f"   📈 股票池: {', '.join(symbols)}")
    print(f"   🔀 分辨率: {', '.join(resolutions)}")

    # ========================================================================
    # 9. 开始回测
    # ========================================================================
    print("\n" + "=" * 80)
    print("🔥 启动Ichimoku策略回测")
    print("=" * 80)
    print("事件链: KlineEvent -> SignalEvent -> OrderEvent -> FillEvent -> PerformanceUpdate")
    print("-" * 80)

    # ========================================================================
    # 事件统计初始化
    # ========================================================================
    event_stats = {
        'KlineEvent': 0,       # 市场数据事件（K线）
        'SignalEvent': 0,      # 交易信号事件
        'OrderEvent': 0,       # 订单事件
        'FillEvent': 0,        # 成交事件
        'ErrorEvent': 0,       # 错误事件
        'OrderRejected': 0,    # 订单拒绝
        'OrderApproved': 0     # 订单批准
    }

    # ========================================================================
    # 创建系统监控器
    # ========================================================================
    class SystemMonitor(EventHandler):
        """系统监控器 - 追踪所有事件并统计"""
        def __init__(self):
            self.signal_ids = set()  # 唯一信号ID集合
            self.order_ids = set()   # 唯一订单ID集合

        def can_handle(self, event):
            """所有事件都处理"""
            return True

        async def handle(self, event):
            """处理事件并更新统计"""
            nonlocal event_stats

            if isinstance(event, KlineEvent):
                # K线事件：每个时间点的市场数据
                event_stats['KlineEvent'] += 1

            elif isinstance(event, SignalEvent):
                # 信号事件：策略生成的交易信号
                event_stats['SignalEvent'] += 1
                self.signal_ids.add(event.id)

            elif isinstance(event, OrderEvent):
                # 订单事件：投资组合管理器生成的订单
                event_stats['OrderEvent'] += 1
                self.order_ids.add(event.id)

            elif isinstance(event, FillEvent):
                # 成交事件：执行引擎完成订单成交
                event_stats['FillEvent'] += 1

                # 更新组合价值到绩效分析器
                portfolio_value = portfolio_manager.get_total_portfolio_value()
                performance_analyzer.update_equity_curve(portfolio_value, event.timestamp)

                # 更新风险管理器的组合价值
                risk_manager.set_portfolio_value(portfolio_value)

            elif isinstance(event, ErrorEvent):
                # 错误事件
                event_stats['ErrorEvent'] += 1

            # 统计风险事件
            from events import OrderRejectedEvent, OrderApprovedEvent
            if isinstance(event, OrderRejectedEvent):
                # 订单被风险管理器拒绝
                event_stats['OrderRejected'] += 1
            elif isinstance(event, OrderApprovedEvent):
                # 订单被风险管理器批准
                event_stats['OrderApproved'] = event_stats.get('OrderApproved', 0) + 1

    # 创建监控器实例并订阅所有事件
    monitor = SystemMonitor()
    event_bus.subscribe(KlineEvent, monitor)
    event_bus.subscribe(SignalEvent, monitor)
    event_bus.subscribe(OrderEvent, monitor)
    event_bus.subscribe(FillEvent, monitor)
    event_bus.subscribe(ErrorEvent, monitor)

    # 添加风险事件订阅
    from events import OrderRejectedEvent, OrderApprovedEvent
    event_bus.subscribe(OrderRejectedEvent, monitor)
    event_bus.subscribe(OrderApprovedEvent, monitor)

    # ========================================================================
    # 10. 运行回测
    # ========================================================================
    try:
        print("⏳ 系统运行中...")
        print("   监控指标: 📊事件统计 💰组合价值 ⚖️风险状态 📈绩效指标")
        print()

        # 启动回测引擎 - 开始播放历史数据
        print("🚀 启动回测引擎...")
        await backtest_engine.run()
        print("✅ 回测引擎执行完成")

        # ====================================================================
        # 获取最终系统状态
        # ====================================================================
        portfolio_summary = portfolio_manager.get_portfolio_summary()
        portfolio_value = portfolio_summary['total_value']
        cash_ratio = portfolio_summary['cash_ratio']
        positions_count = portfolio_summary['positions_count']

        # 获取绩效指标
        current_metrics = performance_analyzer.get_current_metrics()

        # 获取风险摘要
        risk_summary = risk_manager.get_risk_summary()

        # 获取订单管理状态
        order_manager = execution_engine.get_order_manager()
        order_summary = order_manager.get_order_summary()

        print(f"\n📊 最终系统状态报告")
        print(f"   🏪 事件统计: Kline:{event_stats['KlineEvent']} | "
              f"Signal:{event_stats['SignalEvent']} | "
              f"Order:{event_stats['OrderEvent']} | "
              f"Fill:{event_stats['FillEvent']}")

        print(f"   💼 组合状态: 价值${portfolio_value:,.0f} | "
              f"现金{cash_ratio:.1%} | "
              f"持仓{positions_count}只")

        print(f"   📈 绩效指标: 收益{current_metrics['total_return_pct']:+.2f}% | "
              f"夏普{current_metrics['sharpe_ratio']:.2f} | "
              f"最大回撤{current_metrics['max_drawdown_pct']:.2f}%")

        print(f"   🛡️  风险控制: 违规{risk_summary['total_violations_1h']}次 | "
              f"规则{risk_summary['active_rules_count']}个")

        print(f"   ⚡ 订单执行: 总计{order_summary['total_orders']}笔 | "
              f"活跃{order_summary['active_orders']}笔 | "
              f"完成{order_summary['completed_orders']}笔")

        # 显示最终持仓
        if positions_count > 0:
            print(f"   💎 最终持仓:")
            for symbol, pos_info in list(portfolio_summary['positions'].items())[:3]:
                print(f"      {symbol}: {pos_info['quantity']:,}股 "
                      f"市值${pos_info['market_value']:,.0f} "
                      f"盈亏{pos_info['unrealized_pnl']:+,.0f}")

    except KeyboardInterrupt:
        print("\n⏹️ 用户中断测试")

    # ========================================================================
    # 11. 生成最终报告
    # ========================================================================
    print("\n" + "=" * 80)
    print("📋 最终系统报告")
    print("=" * 80)

    # 事件处理统计
    print("📊 事件处理统计:")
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
    print(f"   持仓数量: {final_summary['positions_count']} 只股票")

    # 绩效分析报告
    # 重要：在获取最终指标前，先更新权益曲线为最新的组合价值
    import time
    current_timestamp = int(time.time() * 1000)
    performance_analyzer.update_equity_curve(final_summary['total_value'], current_timestamp)

    final_metrics = performance_analyzer.get_current_metrics()

    print(f"\n📈 绩效分析报告:")
    print(f"   总收益率:     {final_metrics['total_return_pct']:+.2f}%")
    print(f"   夏普比率:     {final_metrics['sharpe_ratio']:.3f}")
    print(f"   最大回撤:     {final_metrics['max_drawdown_pct']:.2f}%")
    print(f"   波动率:       {final_metrics['volatility_pct']:.2f}%")
    print(f"   胜率(净):     {final_metrics['win_rate']:.1f}%")
    print(f"   盈亏比:       {final_metrics['profit_factor']:.2f}")
    print(f"   总交易数:     {final_metrics['total_trades']} 笔")
    print(f"   手续费:       ${final_metrics['total_commission']:,.2f}")

    # 风险控制报告
    final_risk_summary = risk_manager.get_risk_summary()
    print(f"\n🛡️  风险控制报告:")
    print(f"   风险规则数: {final_risk_summary['active_rules_count']} 个")
    print(f"   违规次数:   {final_risk_summary['total_violations_1h']} 次")
    if final_risk_summary['violation_breakdown']:
        print(f"   违规分布:")
        for violation_type, count in final_risk_summary['violation_breakdown'].items():
            print(f"     {violation_type}: {count} 次")

    # 订单执行报告
    final_order_summary = execution_engine.get_order_manager().get_order_summary()
    print(f"\n⚡ 订单执行报告:")
    print(f"   总订单数:   {final_order_summary['total_orders']} 笔")
    print(f"   完成订单:   {final_order_summary['completed_orders']} 笔")
    print(f"   成交订单:   {final_order_summary['filled_orders_count']} 笔")
    print(f"   执行成功率: {(final_order_summary['filled_orders_count']/max(final_order_summary['total_orders'],1)*100):.1f}%")

    # ========================================================================
    # Ichimoku策略统计
    # ========================================================================
    print(f"\n📊 Ichimoku策略统计:")
    print(f"   总信号数:     {len(signal_monitor.signals)}")

    # 分析信号类型
    if signal_monitor.signals:
        long_signals = sum(1 for s in signal_monitor.signals if s.direction == 'long')
        close_signals = sum(1 for s in signal_monitor.signals if s.direction == 'close_long')
        print(f"   做多信号:     {long_signals}")
        print(f"   平仓信号:     {close_signals}")

        # Ichimoku策略说明：
        # - 做多信号：价格突破云图上方 + 转换线上穿基准线
        # - 平仓信号：价格跌破云图下方 或 转换线下穿基准线

    # ========================================================================
    # 系统评估
    # ========================================================================
    print(f"\n🎯 系统评估:")

    # 转化率分析
    if event_stats['SignalEvent'] > 0:
        signal_to_order_rate = event_stats['OrderEvent'] / event_stats['SignalEvent']
        print(f"   信号转化率: {signal_to_order_rate:.1%} (信号→订单)")

    if event_stats['OrderEvent'] > 0:
        order_success_rate = event_stats['FillEvent'] / event_stats['OrderEvent']
        print(f"   订单成功率: {order_success_rate:.1%} (订单→成交)")

    # ========================================================================
    # 导出报告
    # ========================================================================
    print(f"\n📄 导出报告...")
    from analysis.report_manager import ReportManager, ReportMode

    # 创建回测模式的报告管理器
    report_manager = ReportManager(mode=ReportMode.BACKTEST)

    # 注册数据源
    report_manager.register_data_source('performance', performance_analyzer)
    report_manager.register_data_source('backtest_engine', backtest_engine)

    # 设置数据频率（使用原始数据）
    report_manager.set_data_frequency('raw')

    # 生成综合报告（包含权益曲线、交易记录等）
    report_path = report_manager.generate_report()
    print(f"   📊 报告: {report_path}")
    print("   ✅ 报告包含权益曲线和所有可视化数据")

    # ========================================================================
    # 清理资源
    # ========================================================================
    print(f"\n🧹 清理系统资源...")

    # 清理绩效分析器数据（防止内存泄漏）
    performance_analyzer.clear_data()

    # 清理事件总线历史
    event_bus.clear_history()

    # 清理策略引擎状态
    strategy_engine.clear_all_states()

    # 重置Ichimoku策略状态
    ichimoku_strategy.reset()

    # 停止回测引擎和数据提供者
    backtest_engine.stop()
    provider.disconnect()

    # ========================================================================
    # 发送系统关闭事件
    # ========================================================================
    system_stop_event = SystemStopEvent(
        reason='normal',
        stats={
            'total_events': total_events,
            'final_portfolio_value': final_summary['total_value'],
            'total_return_pct': performance_metrics['total_return_pct']
        }
    )
    await event_bus.publish(system_stop_event)

    # ========================================================================
    # 最终总结
    # ========================================================================
    print("\n" + "=" * 80)
    print("✅ Ichimoku策略回测完成!")
    print("=" * 80)
    print("🎉 系统验证功能:")
    print("   ✅ 模块化架构 - 核心模块完全解耦")
    print("   ✅ 事件驱动 - 完整的异步事件流")
    print("   ✅ 风险控制 - 多层安全网保护")
    print("   ✅ 实时绩效 - 专业量化指标监控")
    print("   ✅ Ichimoku云图 - 经典技术指标策略")
    print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())
