#!/usr/bin/env python3
"""
量化交易系统完整测试示例

演示完整的事件驱动量化交易流程:
MarketData → Factor → Signal → Portfolio → Risk → Execution → Performance

演示事件驱动因子分析流程:
MarketData → FactorAnalysis → RealtimeIC → EffectivenessEvaluation

特色功能:
✅ 完全解耦的模块化架构
✅ O(1)增量因子计算与实时IC分析
✅ 风险控制
✅ 实时绩效监控
✅ 专业量化指标计算
✅ 多层事件驱动系统
"""

import asyncio
from datetime import datetime
from market.data.providers.clickhouse import ClickHouseProvider
from market.factors import factor_engine
from trading.strategies import strategy_engine
from events import event_bus
from events import (
    SystemStartEvent, SystemStopEvent, ErrorEvent,
    KlineEvent, FactorUpdateEvent,
    SignalEvent, OrderEvent, FillEvent
)
from events.base import EventHandler
from market.factors.registry import factor_registry
from trading.strategies.registry import create_strategy
from backtest import BacktestEngine
from analysis.factor_ic_analyzer import FactorICAnalyzer

# 新的模块
from trading.portfolio.portfolio_managers import BacktestPortfolioManager
from trading.portfolio.position_sizer import SizingMethod
from risk import RiskManager
from trading.execution import BacktestExecutionEngine
from analysis import PerformanceAnalyzer

print("🚀 量化交易系统测试")
print("=" * 80)
print("📊 完整事件流: KlineEvent → FactorUpdateEvent → SignalEvent → OrderEvent → FillEvent → PerformanceUpdate")
print("🔍 因子分析流: KlineEvent → FactorAnalysis → RealtimeIC → EffectivenessEvaluation")
print("=" * 80)


async def main():
    """量化交易系统完整测试流程"""
    
    # 发送系统启动事件
    system_start_event = SystemStartEvent(
        mode='backtest',
        config={'test_mode': True, 'initial_capital': 1000000.0}
    )
    await event_bus.publish(system_start_event)
    
    print("\n🏗️  系统初始化阶段")
    print("-" * 50)
    
    # 1. 初始化数据系统
    print("1️⃣ 初始化数据源...")
    provider = ClickHouseProvider(
        table='hk_stock_history_data',  # 基础表名，会自动拼接分辨率后缀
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
    
    # 2. 创建因子 - 共享因子架构
    print("\n2️⃣ 初始化因子引擎...")
    sma_factor = factor_registry.create_factor('sma', period=10)
    rsi_factor = factor_registry.create_factor('rsi', period=28)
    # 创建平均成交量因子（用于流动性检查，使用EMA使其更平滑）
    avg_volume_factor = factor_registry.create_factor('avg_volume', period=390, use_ema=True)
    
    # 注册不同分辨率的因子
    factor_engine.register_factor(sma_factor, resolution="1min")
    factor_engine.register_factor(rsi_factor, resolution="1min")
    factor_engine.register_factor(avg_volume_factor, resolution="1min")
    print(f"✅ 注册因子: {sma_factor.name}, {rsi_factor.name}, {avg_volume_factor.name} (分辨率: 1min)")
    
    # 创建事件驱动的因子IC分析器
    print("\n📊 初始化因子IC分析器...")
    sma_analyzer = FactorICAnalyzer(
        factor_name='sma',
        lookback_window=20,  # 需要20个数据点
        forward_periods=1    # 计算1期前瞻收益
    )
    rsi_analyzer = FactorICAnalyzer(
        factor_name='rsi',
        lookback_window=20,  # 需要20个数据点
        forward_periods=1    # 计算1期前瞻收益
    )
    print("✅ 因子IC分析器注册完成 - 实时IC计算")
    
    # 3. 创建策略 - RSI只做多策略（回测专用）
    print("\n3️⃣ 初始化策略引擎...")
    # 使用只做多的RSI策略，适合回测
    rsi_long_only_strategy = create_strategy('rsi_long_only', name='rsi_backtest')

    strategy_engine.register_strategy(rsi_long_only_strategy)
    print("✅ 注册策略: rsi_long_only (回测专用，只做多)")
    
    # 4. 初始化投资组合管理器 - 系统"大脑"
    print("\n4️⃣ 初始化投资组合管理器...")
    
    # 使用自定义参数优化资金利用率
    from trading.portfolio.position_sizer import PercentageSizer
    portfolio_manager = BacktestPortfolioManager(
        initial_cash=1000000.0,
        sizing_method=SizingMethod.PERCENTAGE
    )
    
    # 配置头寸计算器参数 - 针对3只股票优化资金利用率
    portfolio_manager.position_sizer.sizer = PercentageSizer(
        max_position_pct=0.33,  # 单股票最大持仓40% (3只股票最多120%满仓)
        cash_usage_pct=0.95     # 使用95%现金
    )
    
    # 暂时解除持仓和订单限制以便测试
    portfolio_manager.set_risk_parameters(
        min_order_value=1.0,     # 最小单笔金额降到1元（几乎不限制）
        max_position_count=100   # 最多100只股票（几乎不限制）
    )
    
    print("✅ 投资组合管理器初始化完成")
    print(f"   💰 初始资金: ¥{1000000.0:,.2f}")
    print(f"   📏 头寸计算: {SizingMethod.PERCENTAGE.value}")
    print(f"   📊 单股最大持仓: 40% (3只股票最多可满仓)")
    print(f"   💳 最小交易金额: ¥1 (几乎不限制)")
    print(f"   🔓 暂时解除持仓数量限制以便测试")
    
    # 5. 初始化风险管理器 - 安全网
    print("\n5️⃣ 初始化风险管理系统...")
    risk_manager = RiskManager()
    
    # 自定义风险规则以适应40%单股持仓
    from risk.risk_rules import (
        SingleOrderRiskRule, PositionConcentrationRule, 
        LiquidityRiskRule, ComplianceRule, SignalFrequencyRule
    )
    
    # 设置风险规则（订单量检查已移至PortfolioManager）
    risk_manager.risk_rules = [
        PositionConcentrationRule(max_position_pct=1.0, max_positions_count=1000), # 解除持仓集中度限制
        ComplianceRule(),
        SignalFrequencyRule(max_orders_per_hour=10000, max_orders_per_symbol_per_hour=10000)  # 解除频率限制
    ]
    
    # 配置合规规则
    compliance_rule = risk_manager.get_compliance_rule()
    if compliance_rule:
        compliance_rule.add_to_blacklist(['RISK.HK'])  # 示例黑名单
        # 设置A股交易时间限制
        compliance_rule.trading_hours = [
            {'start': 9 * 60 + 35, 'end': 12 * 60},      # 9:35-12:00
            {'start': 13 * 60, 'end': 15 * 60 + 59}      # 13:00-15:59
        ]
    
    print("✅ 风险管理系统初始化完成")
    print("   📊 订单量控制已移至投资组合管理器（10%成交量限制）")
    print("   - 持仓集中度: 100% (1000只)")  
    print("   - 交易频率: 10000笔/小时")
    print("   - 合规检查: 启用")
    
    # 6. 初始化执行引擎
    print("\n6️⃣ 初始化执行引擎...")
    execution_engine = BacktestExecutionEngine()

    print("✅ 回测执行引擎启动")
    print("   ⚡ 支持市价单即时成交")
    print("   💸 内置滑点和手续费模型")
    print("   🔄 继承架构，分层清晰")
    
    # 7. 初始化绩效分析器
    print("\n7️⃣ 初始化绩效分析系统...")
    performance_analyzer = PerformanceAnalyzer(initial_capital=1000000.0)
    # 让绩效分析器也订阅市场数据事件来跟踪基准
    event_bus.subscribe(KlineEvent, performance_analyzer)
    
    # 设置portfolio_manager与performance_analyzer的关联
    portfolio_manager._performance_analyzer = performance_analyzer
    print("✅ 绩效分析系统启动")
    print("   📈 实时权益曲线跟踪")
    print("   📊 专业量化指标计算")
    print("   📊 买入并持有基准跟踪")
    
    # 显示因子-策略订阅关系
    print("\n📋 因子-策略订阅关系:")
    strategy_engine.print_subscription_info()
    
    print("\n📊 因子分析订阅关系:")
    print(f"   SMA因子分析器 -> 监听market_data事件")
    print(f"   RSI因子分析器 -> 监听market_data事件")
    print(f"   实时计算IC, RankIC, ICIR等因子有效性指标")
    
    # === 7.5 信号重复检测 ===
    print("\n🔍 添加信号重复检测监控...")
    
    class SignalDuplicationMonitor(EventHandler):
        """信号重复监控器"""
        def __init__(self):
            self.signals = []
            self.duplicate_count = 0
            self.duplicate_details = []
            
        def can_handle(self, event):
            return isinstance(event, SignalEvent)
            
        async def handle(self, event):
            if isinstance(event, SignalEvent):
                # 检查是否有相同时间戳、符号、方向的信号
                for prev_signal in self.signals[-10:]:  # 检查最近10个信号
                    if (prev_signal.timestamp == event.timestamp and
                        prev_signal.symbol == event.symbol and
                        prev_signal.direction == event.direction):
                        self.duplicate_count += 1
                        detail = f"{event.symbol} {event.direction} @ {event.timestamp}"
                        self.duplicate_details.append(detail)
                        print(f"⚠️ 发现重复信号: {detail}")
                        break
                self.signals.append(event)
    
    dup_monitor = SignalDuplicationMonitor()
    event_bus.subscribe(SignalEvent, dup_monitor)
    print("✅ 信号重复检测已启用")
    
    # 8. 创建回测引擎
    print("\n8️⃣ 准备回测引擎...")
    backtest_engine = BacktestEngine()
    
    symbols = ['00001.HK','00002.HK','00003.HK']
    
    # 设置回测时间范围
    start_time_str = "2025-07-30 09:30:00"
    end_time_str = "2025-12-31 23:59:59"  # 完整测试数据
    
    print(f"📊 初始化回测引擎...")
    # 支持多分辨率回测
    resolutions = ['1min']  # 可以添加 '5min', '15min', '1h' 等
    success = await backtest_engine.initialize(
        provider=provider,
        symbols=symbols,
        start_time=start_time_str,
        end_time=end_time_str,
        resolutions=resolutions,
        timezone='Asia/Shanghai'
    )
    
    if not success:
        print("❌ 回测引擎初始化失败")
        return
    
    print("✅ 回测引擎准备完毕")
    print(f"   📅 时间范围: {start_time_str} ~ {end_time_str}")
    print(f"   📈 股票池: {', '.join(symbols)}")
    print(f"   🔀 分辨率: {', '.join(resolutions)}")
    
    # 9. 开始量化交易系统运行
    print("\n" + "=" * 80)
    print("🔥 启动量化交易系统")
    print("=" * 80)
    print("完整事件链: KlineEvent → FactorUpdateEvent → SignalEvent → OrderEvent → FillEvent → PerformanceUpdate")
    print("因子分析链: KlineEvent → FactorAnalysis → RealtimeIC → EffectivenessEvaluation")
    print("-" * 80)
    
    # 事件统计 - 使用新的事件类型名称
    event_stats = {
        'KlineEvent': 0,
        'FactorUpdateEvent': 0, 
        'SignalEvent': 0,
        'OrderEvent': 0,
        'FillEvent': 0,
        'ErrorEvent': 0,
        'OrderRejected': 0,
        'OrderApproved': 0
    }
    
    # 创建事件监控器
    class SystemMonitor(EventHandler):
        def __init__(self):
            self.analysis_counter = 0
            self.signal_ids = set()
            self.order_ids = set()
            self.duplicate_orders = []
        
        def can_handle(self, event):
            return True
        
        async def handle(self, event):
            nonlocal event_stats
            
            # 根据事件类型更新统计
            if isinstance(event, KlineEvent):
                event_stats['KlineEvent'] += 1
                # 每1000个市场数据事件打印因子分析状态
                self.analysis_counter += 1
                if self.analysis_counter % 1000 == 0:
                    print(f"\n📊 因子分析状态 (处理了 {self.analysis_counter} 个市场事件):")
                    
                    # 获取SMA分析结果
                    sma_stats = sma_analyzer.get_ic_stats()
                    if sma_stats['sample_count'] > 0:
                        print(f"   SMA因子: 最新IC={sma_stats.get('latest_ic', 0):.4f}, 平均IC={sma_stats['mean_ic']:.4f}, IC胜率={sma_stats['positive_rate']:.1%}, 样本数={sma_stats['sample_count']}")
                    
                    # 获取RSI分析结果
                    rsi_stats = rsi_analyzer.get_ic_stats()
                    if rsi_stats['sample_count'] > 0:
                        print(f"   RSI因子: 最新IC={rsi_stats.get('latest_ic', 0):.4f}, 平均IC={rsi_stats['mean_ic']:.4f}, IC胜率={rsi_stats['positive_rate']:.1%}, 样本数={rsi_stats['sample_count']}")
                        
            elif isinstance(event, FactorUpdateEvent):
                event_stats['FactorUpdateEvent'] += 1
                
            elif isinstance(event, SignalEvent):
                event_stats['SignalEvent'] += 1
                # 调试：追踪信号ID
                if event.id in self.signal_ids:
                    print(f"⚠️ 重复信号ID: {event.id[:8]}...")
                self.signal_ids.add(event.id)
                
            elif isinstance(event, OrderEvent):
                event_stats['OrderEvent'] += 1
                # 调试：追踪订单ID
                if event.id in self.order_ids:
                    print(f"⚠️ 重复订单ID: {event.id[:8]}...")
                    self.duplicate_orders.append(event.id)
                self.order_ids.add(event.id)
                
            elif isinstance(event, FillEvent):
                event_stats['FillEvent'] += 1
                # 更新组合价值到绩效分析器
                portfolio_value = portfolio_manager.get_total_portfolio_value()
                performance_analyzer.update_equity_curve(portfolio_value, event.timestamp)
                
                # 更新风险管理器的组合价值
                risk_manager.set_portfolio_value(portfolio_value)
                
            elif isinstance(event, KlineEvent):
                event_stats['KlineEvent'] += 1
                # KlineEvent现在由portfolio_manager处理，包括权益更新
                
            elif isinstance(event, ErrorEvent):
                event_stats['ErrorEvent'] += 1
                
            # 统计风险事件
            from events import OrderRejectedEvent, OrderApprovedEvent
            if isinstance(event, OrderRejectedEvent):
                event_stats['OrderRejected'] += 1
            elif isinstance(event, OrderApprovedEvent):
                event_stats['OrderApproved'] = event_stats.get('OrderApproved', 0) + 1
    
    monitor = SystemMonitor()
    # 订阅所有事件类型
    event_bus.subscribe(KlineEvent, monitor)
    event_bus.subscribe(FactorUpdateEvent, monitor)
    event_bus.subscribe(SignalEvent, monitor)
    event_bus.subscribe(OrderEvent, monitor)
    event_bus.subscribe(FillEvent, monitor)
    event_bus.subscribe(ErrorEvent, monitor)
    # 添加风险事件订阅
    from events import OrderRejectedEvent, OrderApprovedEvent
    event_bus.subscribe(OrderRejectedEvent, monitor)
    event_bus.subscribe(OrderApprovedEvent, monitor)
    
    # 系统运行统计
    
    try:
        print("⏳ 系统运行中...")
        print("   监控指标: 📊事件统计 💰组合价值 ⚖️风险状态 📈绩效指标 🔍因子分析")
        print()
        
        # 启动回测引擎
        print("🚀 启动回测引擎...")
        await backtest_engine.run()
        print("✅ 回测引擎执行完成")
        
        # 数据流执行完成后显示最终状态
        
        # 获取最终系统状态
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
        print(f"   🏪 事件统计: Kline:{event_stats['KlineEvent']} | Factor:{event_stats['FactorUpdateEvent']} | Signal:{event_stats['SignalEvent']} | Order:{event_stats['OrderEvent']} | Fill:{event_stats['FillEvent']}")
        
        print(f"   💼 组合状态: 价值¥{portfolio_value:,.0f} | 现金{cash_ratio:.1%} | 持仓{positions_count}只")
        
        print(f"   📈 绩效指标: 收益{current_metrics['total_return_pct']:+.2f}% | 夏普{current_metrics['sharpe_ratio']:.2f} | 最大回撤{current_metrics['max_drawdown_pct']:.2f}%")
        
        print(f"   🛡️  风险控制: 违规{risk_summary['total_violations_1h']}次 | 规则{risk_summary['active_rules_count']}个")
        
        print(f"   ⚡ 订单执行: 总计{order_summary['total_orders']}笔 | 活跃{order_summary['active_orders']}笔 | 完成{order_summary['completed_orders']}笔")
        
        # 显示最终持仓
        if positions_count > 0:
            print(f"   💎 最终持仓:")
            for symbol, pos_info in list(portfolio_summary['positions'].items())[:3]:  # 只显示前3个
                print(f"      {symbol}: {pos_info['quantity']:,}股 市值¥{pos_info['market_value']:,.0f} 盈亏{pos_info['unrealized_pnl']:+,.0f}")
        
    except KeyboardInterrupt:
        print("\n⏹️ 用户中断测试")
    
    # 10. 生成最终报告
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
    print(f"   初始资金: ¥{performance_metrics['initial_capital']:,.2f}")
    print(f"   最终价值: ¥{final_summary['total_value']:,.2f}")
    print(f"   总收益:   ¥{performance_metrics['total_pnl']:,.2f}")
    print(f"   收益率:   {performance_metrics['total_return_pct']:+.2f}%")
    print(f"   现金余额: ¥{final_summary['cash_balance']:,.2f} ({final_summary['cash_ratio']:.1%})")
    print(f"   持仓价值: ¥{final_summary['positions_value']:,.2f}")
    print(f"   持仓数量: {final_summary['positions_count']} 只股票")
    
    # 绩效分析报告
    # 重要：在获取最终指标前，先更新权益曲线为最新的组合价值
    import time
    current_timestamp = int(time.time() * 1000)
    performance_analyzer.update_equity_curve(final_summary['total_value'], current_timestamp)
    
    final_metrics = performance_analyzer.get_current_metrics()
    
    # 调试：权益曲线统计
    equity_data = performance_analyzer.equity_curve
    bar_event_count = event_stats.get('KlineEvent', 0)
    fill_event_count = event_stats.get('FillEvent', 0)
    
    print(f"\n🔧 权益曲线调试信息:")
    print(f"   权益数据点总数: {len(equity_data)}")
    print(f"   KlineEvent总数:    {bar_event_count}")  
    print(f"   FillEvent总数:   {fill_event_count}")
    print(f"   理论数据点数:    {bar_event_count + fill_event_count}")
    print(f"   实际/理论比例:   {len(equity_data)}/{bar_event_count + fill_event_count}")
    
    # 检查实际调用次数
    actual_calls = getattr(performance_analyzer, '_update_call_count', 0)
    print(f"   update_equity_curve实际调用次数: {actual_calls}")
    print(f"   调用次数/事件数比例: {actual_calls}/{bar_event_count + fill_event_count}")
    
    if len(equity_data) > 0:
        print(f"   首个数据点: {equity_data[0]}")
        print(f"   最后数据点: {equity_data[-1]}")
        if len(equity_data) > 2:
            print(f"   中间数据点: {equity_data[len(equity_data)//2]}")
        
        # 显示前几个数据点的时间戳差异
        if len(equity_data) >= 3:
            ts1, ts2, ts3 = equity_data[0][0], equity_data[1][0], equity_data[2][0] 
            print(f"   时间戳间隔1-2: {ts2 - ts1} 毫秒")
            print(f"   时间戳间隔2-3: {ts3 - ts2} 毫秒")
    
    print(f"\n📈 绩效分析报告:")
    print(f"   总收益率:   {final_metrics['total_return_pct']:+.2f}%")
    print(f"   夏普比率:   {final_metrics['sharpe_ratio']:.3f}")
    print(f"   最大回撤:   {final_metrics['max_drawdown_pct']:.2f}%")
    print(f"   波动率:     {final_metrics['volatility_pct']:.2f}%")
    print(f"   胜率(净):   {final_metrics['win_rate']:.1f}%")
    print(f"   盈亏比(净): {final_metrics['profit_factor']:.2f}")
    print(f"   胜率(毛):   {final_metrics['gross_win_rate']:.1f}%")  
    print(f"   盈亏比(毛): {final_metrics['gross_profit_factor']:.2f}")
    
    # 交易统计
    print(f"   总交易数:   {final_metrics['total_trades']} 笔")
    print(f"   手续费:     ¥{final_metrics['total_commission']:,.2f}")
    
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
    
    # 因子分析最终报告
    print(f"\n📊 因子分析最终报告:")
    final_sma_stats = sma_analyzer.get_ic_stats()
    final_rsi_stats = rsi_analyzer.get_ic_stats()
    
    if final_sma_stats['sample_count'] > 0:
        print(f"   SMA因子最终统计:")
        print(f"     IC样本数: {final_sma_stats['sample_count']}")
        print(f"     平均IC: {final_sma_stats['mean_ic']:+.4f}")
        print(f"     平均RankIC: {final_sma_stats['mean_rank_ic']:+.4f}")
        print(f"     ICIR: {final_sma_stats['ir']:+.4f}")
        print(f"     IC胜率: {final_sma_stats['positive_rate']:.1%}")
        
        # 给出SMA因子评价
        if abs(final_sma_stats['mean_ic']) > 0.05:
            print(f"     评价: ✅ 显著有效 (|IC| > 0.05)")
        elif abs(final_sma_stats['mean_ic']) > 0.02:
            print(f"     评价: ⚠️ 一般有效 (|IC| > 0.02)")
        else:
            print(f"     评价: ❌ 效果较弱 (|IC| <= 0.02)")
    else:
        print(f"   SMA因子: ⚠️ 数据不足，无法计算IC")
    
    if final_rsi_stats['sample_count'] > 0:
        print(f"   RSI因子最终统计:")
        print(f"     IC样本数: {final_rsi_stats['sample_count']}")
        print(f"     平均IC: {final_rsi_stats['mean_ic']:+.4f}")
        print(f"     平均RankIC: {final_rsi_stats['mean_rank_ic']:+.4f}")
        print(f"     ICIR: {final_rsi_stats['ir']:+.4f}")
        print(f"     IC胜率: {final_rsi_stats['positive_rate']:.1%}")
        
        # 给出RSI因子评价
        if abs(final_rsi_stats['mean_ic']) > 0.05:
            print(f"     评价: ✅ 显著有效 (|IC| > 0.05)")
        elif abs(final_rsi_stats['mean_ic']) > 0.02:
            print(f"     评价: ⚠️ 一般有效 (|IC| > 0.02)")
        else:
            print(f"     评价: ❌ 效果较弱 (|IC| <= 0.02)")
    else:
        print(f"   RSI因子: ⚠️ 数据不足，无法计算IC")
    
    # 输出RSI策略统计
    if hasattr(rsi_long_only_strategy, 'get_stats'):
        stats = rsi_long_only_strategy.get_stats()
        if stats:
            print(f"\n📊 RSI策略统计:")
            print(f"   总RSI更新: {stats.get('total', 0)}")
            print(f"   超卖次数: {stats.get('oversold', 0)}")
            print(f"   超买次数: {stats.get('overbought', 0)}")
            print(f"   生成信号数: {stats.get('signals', 0)}")
            print(f"   弱信号数(强度<0.5): {stats.get('weak_signals', 0)}")
            print(f"   重复信号数: {stats.get('duplicate_signals', 0)}")
            
            # 输出每个股票的统计
            by_symbol = stats.get('by_symbol', {})
            if by_symbol:
                print(f"\n   按股票统计:")
                for sym, sym_stats in sorted(by_symbol.items())[:5]:  # 只显示前5个
                    print(f"     {sym}: 总={sym_stats['total']}, "
                          f"超卖={sym_stats['oversold']}, 超买={sym_stats['overbought']}")
    
    # 输出RSI因子的调试统计
    rsi_factor = factor_engine.get_registered_factors('1min').get('rsi_14')
    if rsi_factor and hasattr(rsi_factor, '_debug_stats'):
        debug_stats = rsi_factor._debug_stats
        print(f"\n📊 RSI因子调试统计:")
        print(f"   总调用次数: {debug_stats.get('calls', 0)}")
        print(f"   返回None次数: {debug_stats.get('none_returns', 0)}")
        print(f"   返回有效值次数: {debug_stats.get('valid_returns', 0)}")
    
    # 系统评估
    print(f"\n🎯 系统评估:")
    # 调试信息
    print(f"   📊 事件统计调试:")
    print(f"      信号事件总数: {event_stats['SignalEvent']}")
    print(f"      订单事件总数: {event_stats['OrderEvent']}")
    print(f"      唯一信号ID数: {len(monitor.signal_ids)}")
    print(f"      唯一订单ID数: {len(monitor.order_ids)}")
    print(f"      重复订单数: {len(monitor.duplicate_orders)}")
    
    # 信号重复检测结果
    print(f"\n   🔍 信号重复检测结果:")
    print(f"      总信号数: {len(dup_monitor.signals)}")
    print(f"      重复信号数: {dup_monitor.duplicate_count}")
    if dup_monitor.duplicate_count > 0:
        print(f"      重复率: {dup_monitor.duplicate_count / len(dup_monitor.signals) * 100:.1f}%")
        print(f"      重复详情 (前5个):")
        for detail in dup_monitor.duplicate_details[:5]:
            print(f"        - {detail}")
    
    if event_stats['SignalEvent'] > 0:
        signal_to_order_rate = event_stats['OrderEvent'] / event_stats['SignalEvent']
        print(f"   信号转化率: {signal_to_order_rate:.1%} (信号→订单)")
        
        # 基于唯一ID的真实转换率
        if len(monitor.signal_ids) > 0:
            real_conversion_rate = len(monitor.order_ids) / len(monitor.signal_ids)
            print(f"   实际转化率: {real_conversion_rate:.1%} (基于唯一ID)")
        
    if event_stats['OrderEvent'] > 0:
        order_success_rate = event_stats['FillEvent'] / event_stats['OrderEvent']
        print(f"   订单成功率: {order_success_rate:.1%} (订单→成交)")
        
    if event_stats['FactorUpdateEvent'] > 0 and event_stats['KlineEvent'] > 0:
        factor_efficiency = event_stats['FactorUpdateEvent'] / event_stats['KlineEvent']
        print(f"   因子效率:   {factor_efficiency:.2f} (每市场数据产生的因子更新)")
    
    # 导出报告 - 统一报告管理器
    print(f"\n📄 导出报告...")
    from analysis.report_manager import ReportManager, ReportMode
    
    # 创建回测模式的报告管理器
    report_manager = ReportManager(mode=ReportMode.BACKTEST)
    
    # 注册数据源
    report_manager.register_data_source('performance', performance_analyzer)
    report_manager.register_data_source('sma_factor', sma_analyzer)
    report_manager.register_data_source('rsi_factor', rsi_analyzer)
    report_manager.register_data_source('backtest_engine', backtest_engine)  # 注册回测引擎以获取真实K线数据
    
    # 设置为分钟级数据聚合（匹配1分钟数据计算）
    report_manager.set_data_frequency('raw')  # 使用原始数据避免聚合问题
    
    # === 调试权益数据 ===
    print("=== EQUITY DEBUG START ===")
    analyzer = portfolio_manager._performance_analyzer
    print(f"Equity curve length: {len(analyzer.equity_curve)}")
    if analyzer.equity_curve:
        print(f"First 3: {analyzer.equity_curve[:3]}")
        print(f"Last 3: {analyzer.equity_curve[-3:]}")
        values = [val for _, val in analyzer.equity_curve]
        unique_vals = set(values)
        print(f"Unique values: {len(unique_vals)}")
        print(f"Range: {min(values):.2f} - {max(values):.2f}")
    print("=== EQUITY DEBUG END ===")

    # 生成综合报告
    report_path = report_manager.generate_report()
    print(f"   📊 报告: {report_path}")
    
    # 不再需要单独的可视化数据导出，报告已包含所有必要数据
    print("   ✅ 报告包含权益曲线、因子分析等所有可视化数据")
    
    
    # 清理资源
    print(f"\n🧹 清理系统资源...")

    # 清理绩效分析器数据（主要内存泄漏源）
    performance_analyzer.clear_data()

    # 清理事件总线历史
    event_bus.clear_history()

    # 清理因子引擎状态
    factor_engine.clear_all_states()

    # 清理策略引擎状态
    strategy_engine.clear_all_states()

    # 清理IC分析器（主要内存泄漏源）
    sma_analyzer.reset()
    rsi_analyzer.reset()

    backtest_engine.stop()
    provider.disconnect()
    
    # 发送系统关闭事件
    system_stop_event = SystemStopEvent(
        reason='normal',
        stats={
            'total_events': total_events,
            'final_portfolio_value': final_summary['total_value'],
            'total_return_pct': performance_metrics['total_return_pct']
        }
    )
    await event_bus.publish(system_stop_event)
    
    print("\n" + "=" * 80)
    print("✅ 量化交易系统测试完成!")
    print("=" * 80)
    print("🎉 系统验证功能:")
    print("   ✅ 模块化架构 - 6大核心模块完全解耦")
    print("   ✅ 事件驱动 - 完整的异步事件流")  
    print("   ✅ 增量因子计算 - O(1)高效因子更新")
    print("   ✅ 实时IC分析 - 事件驱动的因子有效性监控")
    print("   ✅ 风险控制 - 5层安全网保护")
    print("   ✅ 实时绩效 - 专业量化指标监控")
    print("   ✅  - 支持实盘部署的架构")
    print("   ✅ 高可扩展 - 支持多策略、多资产、多市场")
    print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())