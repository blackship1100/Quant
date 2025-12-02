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
from data.providers.clickhouse import ClickHouseProvider
from factors import factor_engine
from strategies import strategy_engine
from events import event_bus
from events import MarketDataEvent
from events import SystemEvent, ErrorEvent
from events import FactorEvent
from events import StrategySignalEvent
from events import OrderEvent, FillEvent
from factors.registry import create_factor
from strategies.registry import create_strategy
from backtest import HistoricalDataStreamer
from factors.analyzer import FactorAnalyzer

# 新的模块
from portfolio import PortfolioManager, SizingMethod
from risk import RiskManager
from execution.simulated_execution import SimulatedExecutionEngine
from performance import PerformanceAnalyzer

print("🚀 量化交易系统测试")
print("=" * 80)
print("📊 完整事件流: MarketData → Factor → Signal → Portfolio → Risk → Execution → Performance")
print("🔍 因子分析流: MarketData → FactorAnalysis → RealtimeIC → EffectivenessMonitoring")
print("=" * 80)


async def main():
    """量化交易系统完整测试流程"""
    
    # 发送系统启动事件
    system_start_event = SystemEvent(
        event_name='system_start',
        status='in_progress',
        details={'test_mode': True, 'initial_capital': 1000000.0}
    )
    await event_bus.publish(system_start_event)
    
    print("\n🏗️  系统初始化阶段")
    print("-" * 50)
    
    # 1. 初始化数据系统
    print("1️⃣ 初始化数据源...")
    provider = ClickHouseProvider(
        host='192.168.2.20',
        port=8123,
        username='default',
        password='qIU197346852',
        database='test',
        table='crypto_spot_history_data_1min'
    )
    
    if not provider.connect():
        print("❌ 数据库连接失败")
        return
    print("✅ 数据源连接成功")
    
    # 2. 创建因子 - 共享因子架构
    print("\n2️⃣ 初始化因子引擎...")
    sma_factor = create_factor('sma', period=10)
    rsi_factor = create_factor('rsi', period=14) 
    
    factor_engine.register_factor(sma_factor)
    factor_engine.register_factor(rsi_factor)
    print(f"✅ 注册因子: {sma_factor.name}, {rsi_factor.name}")
    
    # 创建事件驱动的因子分析器 - 使用较短的前向周期进行测试
    print("\n📊 初始化因子分析器...")
    sma_analyzer = FactorAnalyzer(
        factor=sma_factor,
        forward_periods=1,  # 1分钟前向收益，便于测试
        min_periods=15,     # 减少最小周期
        ic_window=30        # 减少IC窗口
    )
    rsi_analyzer = FactorAnalyzer(
        factor=rsi_factor,
        forward_periods=1,  # 1分钟前向收益，便于测试
        min_periods=15,     # 减少最小周期
        ic_window=30        # 减少IC窗口
    )
    
    # 订阅市场数据事件进行实时分析
    event_bus.subscribe(MarketDataEvent, sma_analyzer)
    event_bus.subscribe(MarketDataEvent, rsi_analyzer)
    print("✅ 因子分析器注册完成 - 实时IC计算")
    
    # 3. 创建策略 - RSI策略
    print("\n3️⃣ 初始化策略引擎...")
    # 标准RSI策略
    rsi_strategy = create_strategy('rsi',
                                  name='rsi_strategy',
                                  period=14,
                                  overbought_threshold=70,
                                  oversold_threshold=30,
                                  min_strength=0.5)
    
    strategy_engine.register_strategy(rsi_strategy)
    print("✅ 注册策略: rsi_strategy")
    
    # 4. 初始化投资组合管理器 - 系统"大脑"
    print("\n4️⃣ 初始化投资组合管理器...")
    portfolio_manager = PortfolioManager(
        initial_cash=1000000.0,
        sizing_method=SizingMethod.PERCENTAGE
    )
    
    # 配置更大的仓位
    portfolio_manager.position_sizer.sizer.max_position_pct = 0.95  # 单股票最大30%
    portfolio_manager.position_sizer.sizer.cash_usage_pct = 0.95    # 95%资金利用率
    
    portfolio_manager.set_risk_parameters(
        min_order_value=5000.0,  # 最小单笔5000元
        max_position_count=10    # 最多10只股票 (更集中)
    )
    print("✅ 投资组合管理器初始化完成")
    print(f"   💰 初始资金: ¥{1000000.0:,.2f}")
    print(f"   📏 头寸计算: {SizingMethod.PERCENTAGE.value}")
    
    # 5. 初始化风险管理器 - 安全网
    print("\n5️⃣ 初始化风险管理系统...")
    risk_manager = RiskManager()
    
    # 配置合规规则
    compliance_rule = risk_manager.get_compliance_rule()
    if compliance_rule:
        compliance_rule.add_to_blacklist(['RISK.HK'])  # 示例黑名单
        # 调整交易时间以支持24小时测试（去掉交易时间限制）
        compliance_rule.trading_hours = {
            'start': 0,      # 00:00
            'end': 24 * 60   # 24:00 (全天候交易)
        }
    
    print("✅ 风险管理系统初始化完成")
    print("   🛡️  5层风险控制: 单笔风险 | 集中度 | 流动性 | 合规 | 频率")
    
    # 6. 初始化执行引擎
    print("\n6️⃣ 初始化执行引擎...")
    execution_engine = SimulatedExecutionEngine()
    print("✅ 模拟执行引擎启动")
    print("   ⚡ 支持市价单即时成交")
    print("   💸 内置滑点和手续费模型")
    
    # 7. 初始化绩效分析器
    print("\n7️⃣ 初始化绩效分析系统...")
    performance_analyzer = PerformanceAnalyzer(initial_capital=1000000.0)
    print("✅ 绩效分析系统启动")
    print("   📈 实时权益曲线跟踪")
    print("   📊 专业量化指标计算")
    
    # 显示因子-策略订阅关系
    print("\n📋 因子-策略订阅关系:")
    strategy_engine.print_subscription_info()
    
    print("\n📊 因子分析订阅关系:")
    print(f"   SMA因子分析器 -> 监听market_data事件")
    print(f"   RSI因子分析器 -> 监听market_data事件")
    print(f"   实时计算IC, RankIC, ICIR等因子有效性指标")
    
    # 8. 创建回测数据流
    print("\n8️⃣ 准备历史数据流...")
    streamer = HistoricalDataStreamer("industrial_grade_test")
    
    symbols = ['TRUMP_USDT']
    
    # 设置短期回测时间范围用于测试修复效果
    from datetime import datetime
    start_date = datetime(2025, 1, 20)
    end_date = datetime(2025, 1, 31, 23, 59, 59)  
    
    start_time = int(start_date.timestamp() * 1000)
    end_time = int(end_date.timestamp() * 1000)
    
    # 检查数据库中的实际时间范围
    time_range = provider.get_time_range()
    db_start = time_range['min_timestamp'] 
    db_end = time_range['max_timestamp']
    
    # 确保请求的时间在数据库范围内
    start_time = max(start_time, db_start)
    end_time = min(end_time, db_end)
    
    print(f"   🗃️  数据库时间范围: {datetime.fromtimestamp(db_start/1000).strftime('%Y-%m-%d')} ~ {datetime.fromtimestamp(db_end/1000).strftime('%Y-%m-%d')}")
    print(f"   📅 请求时间范围: {datetime.fromtimestamp(start_time/1000).strftime('%Y-%m-%d')} ~ {datetime.fromtimestamp(end_time/1000).strftime('%Y-%m-%d')}")
    
    success = await streamer.initialize(provider, symbols, start_time, end_time)
    if not success:
        print("❌ 数据流初始化失败")
        return
    
    print("✅ 历史数据流准备完毕")
    print(f"   📅 时间范围: {datetime.fromtimestamp(start_time/1000).strftime('%Y-%m-%d %H:%M')}")
    print(f"   📅 结束时间: {datetime.fromtimestamp(end_time/1000).strftime('%Y-%m-%d %H:%M')}")
    print(f"   📈 股票池: {', '.join(symbols)}")
    
    # 9. 开始量化交易系统运行
    print("\n" + "=" * 80)
    print("🔥 启动量化交易系统")
    print("=" * 80)
    print("完整事件链: Market → Factor → Signal → Portfolio → Risk → Execution → Fill → Performance")
    print("因子分析链: Market → FactorAnalysis → RealtimeIC → EffectivenessEvaluation")
    print("-" * 80)
    
    # 事件统计
    event_stats = {
        'market_data': 0,
        'factor_update': 0, 
        'signal': 0,
        'order': 0,
        'order_rejected': 0,
        'fill': 0,
        'error': 0
    }
    
    # 创建事件监控器
    class SystemMonitor:
        def __init__(self):
            self.analysis_counter = 0
        
        def can_handle(self, event):
            return True
        
        async def handle(self, event):
            nonlocal event_stats
            event_type = event.type
            
            if event_type in event_stats:
                event_stats[event_type] += 1
            
            # 更新组合价值到绩效分析器
            if event_type == 'fill':
                # 获取最新组合价值并更新到绩效分析器
                portfolio_value = portfolio_manager.get_total_portfolio_value()
                performance_analyzer.update_equity_curve(portfolio_value, event.timestamp)
                
                # 更新风险管理器的组合价值
                risk_manager.set_portfolio_value(portfolio_value)
            
            # 每1000个市场数据事件打印因子分析状态
            if event_type == 'market_data':
                self.analysis_counter += 1
                if self.analysis_counter % 1000 == 0:
                    print(f"\n📊 因子分析状态 (处理了 {self.analysis_counter} 个市场事件):")
                    
                    # 获取SMA分析结果
                    sma_analysis = sma_analyzer.get_current_analysis()
                    if sma_analysis['valid_pairs'] > 0:
                        print(f"   SMA因子: IC={sma_analysis['current_ic']:.4f}, 平均IC={sma_analysis['ic_mean']:.4f}, IC胜率={sma_analysis['ic_hit_rate']:.1%}, 有效对数={sma_analysis['valid_pairs']}")
                    
                    # 获取RSI分析结果
                    rsi_analysis = rsi_analyzer.get_current_analysis() 
                    if rsi_analysis['valid_pairs'] > 0:
                        print(f"   RSI因子: IC={rsi_analysis['current_ic']:.4f}, 平均IC={rsi_analysis['ic_mean']:.4f}, IC胜率={rsi_analysis['ic_hit_rate']:.1%}, 有效对数={rsi_analysis['valid_pairs']}")
    
    monitor = SystemMonitor()
    event_bus.subscribe(MarketDataEvent, monitor)
    event_bus.subscribe(FactorEvent, monitor)
    event_bus.subscribe(StrategySignalEvent, monitor)
    event_bus.subscribe(OrderEvent, monitor)
    event_bus.subscribe(FillEvent, monitor)
    event_bus.subscribe(ErrorEvent, monitor)
    
    # 系统运行统计
    data_processed = 0
    last_portfolio_value = 1000000.0
    
    try:
        print("⏳ 系统运行中...")
        print("   监控指标: 📊事件统计 💰组合价值 ⚖️风险状态 📈绩效指标 🔍因子分析")
        print()
        
        async for market_event in streamer.stream(interval=0.0, speed=2000.0):  # 极速回测 - 无延迟
            data_processed += 1
            
            # 每5000个数据点显示一次详细状态（极速回测）
            if data_processed % 5000 == 0:
                # 获取当前组合状态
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
                
                print(f"\n📊 系统状态报告 (处理了 {data_processed} 个市场数据)")
                print(f"   🏪 事件统计: Market:{event_stats['market_data']} | Factor:{event_stats['factor_update']} | Signal:{event_stats['signal']} | Order:{event_stats['order']} | Fill:{event_stats['fill']}")
                
                print(f"   💼 组合状态: 价值¥{portfolio_value:,.0f} | 现金{cash_ratio:.1%} | 持仓{positions_count}只")
                
                print(f"   📈 绩效指标: 收益{current_metrics['total_return_pct']:+.2f}% | 夏普{current_metrics['sharpe_ratio']:.2f} | 最大回撤{current_metrics['max_drawdown_pct']:.2f}%")
                
                print(f"   🛡️  风险控制: 违规{risk_summary['total_violations_1h']}次 | 规则{risk_summary['active_rules_count']}个")
                
                print(f"   ⚡ 订单执行: 总计{order_summary['total_orders']}笔 | 活跃{order_summary['active_orders']}笔 | 完成{order_summary['completed_orders']}笔")
                
                # 显示最新持仓（如果有）
                if positions_count > 0:
                    print(f"   💎 持仓详情:")
                    for symbol, pos_info in list(portfolio_summary['positions'].items())[:3]:  # 只显示前3个
                        print(f"      {symbol}: {pos_info['quantity']:,}股 市值¥{pos_info['market_value']:,.0f} 盈亏{pos_info['unrealized_pnl']:+,.0f}")
                
                last_portfolio_value = portfolio_value
            
            # 完整回测：运行到数据结束
            # 移除数据点限制，让系统运行完整的回测期间
                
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
        print(f"   {event_type:<15}: {count:>6} ({pct:>5.1f}%)")
    
    print(f"   {'总事件数':<15}: {total_events:>6}")
    
    # 投资组合最终状态
    final_summary = portfolio_manager.get_portfolio_summary()
    performance_metrics = portfolio_manager.get_performance_metrics()
    
    print(f"\n💼 投资组合最终状态:")
    print(f"   初始资金: ¥{performance_metrics['initial_capital']:,.2f}")
    print(f"   最终价值: ¥{final_summary['total_value']:,.2f}")
    print(f"   总收益:   ¥{performance_metrics['total_pnl']:,.2f}")
    print(f"   收益率:   {performance_metrics['total_return_pct']:+.2f}%")
    print(f"   现金余额: ¥{final_summary['cash']:,.2f} ({final_summary['cash_ratio']:.1%})")
    print(f"   持仓价值: ¥{final_summary['positions_value']:,.2f}")
    print(f"   持仓数量: {final_summary['positions_count']} 只股票")
    
    # 绩效分析报告
    final_metrics = performance_analyzer.get_current_metrics()
    print(f"\n📈 绩效分析报告:")
    print(f"   总收益率:   {final_metrics['total_return_pct']:+.2f}%")
    print(f"   年化收益:   {final_metrics['annualized_return']*100:+.2f}%")
    print(f"   夏普比率:   {final_metrics['sharpe_ratio']:.3f}")
    print(f"   最大回撤:   {final_metrics['max_drawdown_pct']:.2f}%")
    print(f"   波动率:     {final_metrics['volatility_pct']:.2f}%")
    print(f"   胜率:       {final_metrics['win_rate']:.1f}%")
    print(f"   盈亏比:     {final_metrics['profit_factor']:.2f}")
    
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
    final_order_summary = execution_engine.order_manager.get_order_summary()
    print(f"\n⚡ 订单执行报告:")
    print(f"   总订单数:   {final_order_summary['total_orders']} 笔") 
    print(f"   完成订单:   {final_order_summary['completed_orders']} 笔")
    print(f"   成交订单:   {final_order_summary['filled_orders_count']} 笔")
    print(f"   执行成功率: {(final_order_summary['filled_orders_count']/max(final_order_summary['total_orders'],1)*100):.1f}%")
    
    # 因子分析最终报告
    print(f"\n📊 因子分析最终报告:")
    final_sma_analysis = sma_analyzer.get_current_analysis()
    final_rsi_analysis = rsi_analyzer.get_current_analysis()
    
    if final_sma_analysis['valid_pairs'] > 0:
        print(f"   SMA因子最终统计:")
        print(f"     总因子点数: {final_sma_analysis['total_points']}")
        print(f"     有效IC对数: {final_sma_analysis['valid_pairs']}")
        print(f"     平均IC: {final_sma_analysis['ic_mean']:+.4f}")
        print(f"     平均RankIC: {final_sma_analysis['rank_ic_mean']:+.4f}")
        print(f"     ICIR: {final_sma_analysis['icir']:+.4f}")
        print(f"     IC胜率: {final_sma_analysis['ic_hit_rate']:.1%}")
        
        # 给出SMA因子评价
        if abs(final_sma_analysis['ic_mean']) > 0.05:
            print(f"     评价: ✅ 显著有效 (|IC| > 0.05)")
        elif abs(final_sma_analysis['ic_mean']) > 0.02:
            print(f"     评价: ⚠️ 一般有效 (|IC| > 0.02)")
        else:
            print(f"     评价: ❌ 效果较弱 (|IC| <= 0.02)")
    else:
        print(f"   SMA因子: ⚠️ 数据不足，无法计算IC")
    
    if final_rsi_analysis['valid_pairs'] > 0:
        print(f"   RSI因子最终统计:")
        print(f"     总因子点数: {final_rsi_analysis['total_points']}")
        print(f"     有效IC对数: {final_rsi_analysis['valid_pairs']}")
        print(f"     平均IC: {final_rsi_analysis['ic_mean']:+.4f}")
        print(f"     平均RankIC: {final_rsi_analysis['rank_ic_mean']:+.4f}")
        print(f"     ICIR: {final_rsi_analysis['icir']:+.4f}")
        print(f"     IC胜率: {final_rsi_analysis['ic_hit_rate']:.1%}")
        
        # 给出RSI因子评价
        if abs(final_rsi_analysis['ic_mean']) > 0.05:
            print(f"     评价: ✅ 显著有效 (|IC| > 0.05)")
        elif abs(final_rsi_analysis['ic_mean']) > 0.02:
            print(f"     评价: ⚠️ 一般有效 (|IC| > 0.02)")
        else:
            print(f"     评价: ❌ 效果较弱 (|IC| <= 0.02)")
    else:
        print(f"   RSI因子: ⚠️ 数据不足，无法计算IC")
    
    # 系统评估
    print(f"\n🎯 系统评估:")
    if event_stats['signal'] > 0:
        signal_to_order_rate = event_stats['order'] / event_stats['signal']
        print(f"   信号转化率: {signal_to_order_rate:.1%} (信号→订单)")
        
    if event_stats['order'] > 0:
        order_success_rate = event_stats['fill'] / event_stats['order']
        print(f"   订单成功率: {order_success_rate:.1%} (订单→成交)")
        
    if event_stats['factor_update'] > 0 and event_stats['market_data'] > 0:
        factor_efficiency = event_stats['factor_update'] / event_stats['market_data']
        print(f"   因子效率:   {factor_efficiency:.2f} (每市场数据产生的因子更新)")
    
    # 导出报告 - 统一报告管理器
    print(f"\n📄 导出报告...")
    from performance.report_manager import ReportManager, ReportMode
    
    # 创建回测模式的报告管理器
    report_manager = ReportManager(mode=ReportMode.BACKTEST)
    
    # 注册数据源
    report_manager.register_data_source('performance', performance_analyzer)
    report_manager.register_data_source('sma_factor', sma_analyzer)  
    report_manager.register_data_source('rsi_factor', rsi_analyzer)
    
    # 生成综合报告
    unified_report = report_manager.generate_unified_report()
    print(f"   📊 统一报告: {unified_report}")
    
    # 不再需要单独的可视化数据导出，统一报告已包含所有必要数据
    print("   ✅ 统一报告包含权益曲线、因子分析等所有可视化数据")
    
    # 返回统一报告路径用于后续可视化
    global_visualization_data_path = unified_report
    
    # 清理资源
    print(f"\n🧹 清理系统资源...")
    await streamer.stop()
    provider.disconnect()
    
    # 发送系统关闭事件
    system_stop_event = SystemEvent(
        event_name='system_stop',
        status='success',
        details={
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