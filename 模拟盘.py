#!/usr/bin/env python3
"""
实盘交易系统 - 完整的事件驱动量化交易

流程：
WebSocket K线 → 因子计算 → 策略信号 → 风控审核 → 订单执行 → 仓位更新
"""

import asyncio
import time
import aiohttp
from datetime import datetime
from typing import Dict, List, Optional
import numpy as np

# 导入事件系统
from events import event_bus
from events import (
    SystemStartEvent, SystemStopEvent,
    KlineEvent, FactorUpdateEvent,
    SignalEvent, OrderEvent, FillEvent
)

# 导入市场数据和因子
from market.data.providers.ccxt_provider import CCXTProvider
from market.factors import factor_engine
from market.factors.registry import factor_registry

# 导入策略引擎
from trading.strategies import strategy_engine
from trading.strategies.registry import create_strategy

# 导入交易组件
from trading.brokers.ccxt import CCXTBroker
from trading.portfolio import LivePortfolioManager, SizingMethod
from trading.portfolio.position_sizer import AmountSizer, PercentageSizer
from trading.execution.ccxt_handler import CCXTHandler

# 导入风控和分析
from risk import RiskManager
from analysis import PerformanceAnalyzer


# 使用标准的因子和策略引擎，不需要自定义策略类


class LiveTradingSystem:
    """实盘交易系统"""

    def __init__(self, trading_hours=None, market_type='spot', symbols=None, leverage=1):
        """
        初始化实盘交易系统

        Args:
            trading_hours: 交易时间限制，支持以下格式：
                - None: 24小时交易（默认，适合加密货币）
                - dict: {'start': 570, 'end': 960}  # 9:30-16:00（分钟）
                - list: [{'start': 570, 'end': 720}, {'start': 780, 'end': 960}]  # 多时段
                - str: '24/7' 或 'disabled' 表示24小时交易
            market_type: 市场类型 'spot'(现货) 或 'future'(期货)
            symbols: 交易品种列表，如 ['BTC/USDT'] 或 ['BTC/USDT:USDT']
            leverage: 杠杆倍数（仅期货有效）
        """
        self.config = {
            'apiKey': 'cbfc2800-ca16-4e3a-9b97-f2f83cff7fee',
            'secretKey': '3FCF3A4DC0DC17793C10EF9CB328BEEA',
            'passphrase': 'Lxk398972.'
        }

        # 系统组件
        self.broker = None
        self.portfolio_manager = None
        self.execution_handler = None
        self.risk_manager = None
        self.performance_analyzer = None
        self.session = None

        # 交易参数
        # 期货交易：使用 BTC/USDT:USDT 表示永续合约
        # 现货交易：使用 BTC/USDT
        if symbols:
            self.symbols = symbols
        else:
            # 默认配置
            self.symbols = ['BTC/USDT:USDT'] if market_type == 'future' else ['BTC/USDT']

        self.market_type = market_type  # 'spot' 或 'future'
        self.initial_capital = None  # 将从API获取实际资金
        self.resolution = '1m'  # 使用1分钟K线（OKX最小支持）
        self.trading_hours = trading_hours  # 交易时间限制

        # 期货特有参数
        self.leverage = leverage  # 杠杆倍数（1-125）
        self.margin_mode = 'cross'  # 'cross'全仓 或 'isolated'逐仓

        # 运行状态
        self.is_running = False

        # 统计信息
        self.stats = {
            'kline_count': 0,
            'signal_count': 0,
            'order_count': 0,
            'fill_count': 0
        }

    async def setup_system(self):
        """初始化交易系统"""
        print("🚀 实盘交易系统初始化")
        print("=" * 60)

        # 发送系统启动事件
        await event_bus.publish(SystemStartEvent(
            mode='live',
            config={'initial_capital': self.initial_capital}
        ))

        # 创建跳过SSL的session
        connector = aiohttp.TCPConnector(ssl=False)
        self.session = aiohttp.ClientSession(connector=connector)
        config_with_session = self.config.copy()
        config_with_session['session'] = self.session

        # 1. 初始化数据提供商（WebSocket K线）
        print("\n1️⃣ 初始化数据提供商...")
        self.data_provider = CCXTProvider(
            exchange_id='okx',
            use_websocket=True,
            config={'session': self.session}
        )
        if not self.data_provider.connect():
            raise Exception("数据提供商连接失败")
        print("✅ OKX 数据源连接成功")

        # 2. 初始化交易券商
        print("\n2️⃣ 初始化交易券商...")
        # 根据市场类型配置broker
        broker_config = config_with_session.copy()
        if self.market_type == 'future':
            broker_config['options'] = {
                'defaultType': 'swap',  # 永续合约
            }
        self.broker = CCXTBroker('okx', broker_config, sandbox=True, use_websocket=True)
        if not await self.broker.connect():
            raise Exception("券商连接失败")

        # 设置期货参数（如果是期货交易）
        if self.market_type == 'future':
            try:
                # 设置杠杆
                for symbol in self.symbols:
                    await self.broker.exchange.set_leverage(self.leverage, symbol, {'mgnMode': self.margin_mode})
                    print(f"  ✅ {symbol} 杠杆设置: {self.leverage}x ({self.margin_mode})")
            except Exception as e:
                print(f"  ⚠️ 杠杆设置失败: {e}")

        print("✅ OKX 交易券商连接成功")

        # 获取真实可用资金
        print("\n💰 获取账户资金...")
        try:
            balance_info = await self.broker.get_account_balance()
            if balance_info and 'free' in balance_info:
                usdt_balance = balance_info['free'].get('USDT', 0)
                self.initial_capital = float(usdt_balance)
                print(f"✅ 账户可用资金: ${self.initial_capital:,.2f} USDT")
            else:
                raise Exception("无法获取账户资金信息")
        except Exception as e:
            print(f"❌ 获取资金失败: {e}")
            raise Exception("获取账户资金失败，系统无法启动")

        # 3. 初始化因子引擎
        print("\n3️⃣ 初始化因子引擎...")
        # 创建常用因子
        sma_factor = factor_registry.create_factor('sma', period=140)
        rsi_factor = factor_registry.create_factor('rsi', period=140)
        avg_volume_factor = factor_registry.create_factor('avg_volume', period=20, use_ema=True)

        # 注册因子
        factor_engine.register_factor(sma_factor, resolution=self.resolution)
        factor_engine.register_factor(rsi_factor, resolution=self.resolution)
        factor_engine.register_factor(avg_volume_factor, resolution=self.resolution)
        print(f"✅ 注册因子: SMA(14), RSI(14), AvgVolume(20)")

        # 4. 初始化策略引擎
        print("\n4️⃣ 初始化策略引擎...")
        # 使用双向交易+平仓的RSI策略（模拟盘专用）
        rsi_with_close_strategy = create_strategy('rsi_with_close', name='rsi_live')
        strategy_engine.register_strategy(rsi_with_close_strategy)
        print("✅ 注册RSI双向交易策略（模拟盘专用，支持做空+强制平仓）")

        # 5. 初始化投资组合管理器
        print("\n5️⃣ 初始化投资组合管理器...")
        # 根据市场类型设置最小订单要求
        if self.market_type == 'future':
            min_order_quantity = 0.01  # 期货最小0.01张
            min_order_value = 0.0       # 不限制订单价值
        else:
            min_order_quantity = 0.0001  # 现货最小0.0001 BTC
            min_order_value = 0.0       # 不限制订单价值

        self.portfolio_manager = LivePortfolioManager(
            broker=self.broker,
            initial_cash=self.initial_capital,
            max_position_count=5,
            min_order_value=min_order_value,
            min_order_quantity=min_order_quantity,
            sizing_method=SizingMethod.AMOUNT  # 指定仓位计算方法
        )

        # 立即同步余额到LivePortfolioManager的缓存
        await self.portfolio_manager._sync_balance_from_exchange()

        # 配置固定金额仓位 - 基于实际可用资金动态调整
        if self.market_type == 'future':
            # 期货：使用可用资金的90%
            trade_amount = self.initial_capital * 0.9
        else:
            # 现货：使用可用资金的90%
            trade_amount = self.initial_capital * 0.9

        # 确保最小交易金额
        trade_amount = max(trade_amount, 100.0)

        self.portfolio_manager.position_sizer.sizer = AmountSizer(
            amount_per_trade=trade_amount
        )
        print(f"✅ 初始资金: ${self.initial_capital:,.2f} (来自API)")
        print(f"   仓位算法: 固定金额 ${trade_amount:,.2f}/笔 (基于可用资金动态调整)")

        # 6. 初始化风控管理器
        print("\n6️⃣ 初始化风控系统...")
        self.risk_manager = RiskManager(trading_hours=self.trading_hours)  # 传入交易时间配置
        if self.trading_hours:
            print(f"✅ 风控系统就绪（交易时间限制: {self.trading_hours}）")
        else:
            print("✅ 风控系统就绪（24/7交易）")

        # 7. 初始化执行引擎
        print("\n7️⃣ 初始化执行引擎...")
        # 使用正确的ExecutionEngine架构
        from trading.execution.execution_engine import LiveExecutionEngine
        self.execution_handler = CCXTHandler(broker=self.broker)
        self.execution_engine = LiveExecutionEngine(handler=self.execution_handler)
        print("✅ 执行引擎就绪（已自动订阅OrderApprovedEvent）")

        # 8. 初始化绩效分析器
        print("\n8️⃣ 初始化绩效分析器...")
        self.performance_analyzer = PerformanceAnalyzer(
            initial_capital=self.initial_capital
        )
        print("✅ 绩效分析器就绪")

        print("\n" + "=" * 60)
        print("🎯 实盘交易系统初始化完成！\n")

    async def start_kline_streams(self):
        """启动K线数据流（使用Provider）"""
        print("\n📡 启动市场数据流...")

        # 先同步当前持仓
        if hasattr(self.portfolio_manager, 'sync_positions'):
            print("🔄 同步当前持仓...")
            await self.portfolio_manager.sync_positions()

        # 为每个交易对订阅K线
        for symbol in self.symbols:
            # 定义K线回调函数
            async def on_kline(kline_data):
                """处理K线数据"""
                # 注释掉K线打印，减少输出
                # from datetime import datetime
                # dt = datetime.fromtimestamp(kline_data['timestamp'] / 1000)
                # time_str = dt.strftime('%Y-%m-%d %H:%M:%S')
                # print(f"📊 K线 [{time_str}] {kline_data['symbol']} - "
                #       f"O:{kline_data['open']:.2f} H:{kline_data['high']:.2f} "
                #       f"L:{kline_data['low']:.2f} C:{kline_data['close']:.2f} "
                #       f"V:{kline_data['volume']:.4f}")

                # 转换为KlineEvent
                kline_event = KlineEvent(
                    symbol=kline_data['symbol'],
                    exchange='okx',
                    market='spot',
                    open=kline_data['open'],
                    high=kline_data['high'],
                    low=kline_data['low'],
                    close=kline_data['close'],
                    volume=kline_data['volume'],
                    resolution=self.resolution,
                    timestamp=kline_data['timestamp']
                )
                # 发布K线事件
                await event_bus.publish(kline_event)
                self.stats['kline_count'] += 1

            # 订阅K线
            if self.data_provider:
                await self.data_provider.subscribe_kline(symbol, self.resolution, on_kline)
                print(f"  ✅ {symbol} {self.resolution} K线订阅成功")

        self.is_running = True

    async def setup_event_handlers(self):
        """设置事件处理器"""

        class KlineHandler:
            def __init__(self, test_instance):
                self.test = test_instance

            def can_handle(self, event):
                return isinstance(event, KlineEvent)

            async def handle(self, event):
                if isinstance(event, KlineEvent):
                    self.test.kline_count += 1

                    # 显示K线
                    if self.test.kline_count % 5 == 1:  # 每5个K线显示一次
                        print(f"📊 K线 #{self.test.kline_count}: "
                              f"O:{event.open:.1f} H:{event.high:.1f} "
                              f"L:{event.low:.1f} C:{event.close:.1f} "
                              f"V:{event.volume}")

                    # 策略处理K线
                    await self.test.strategy.on_kline(event)

        class OrderHandler:
            def __init__(self, test_instance):
                self.test = test_instance

            def can_handle(self, event):
                return isinstance(event, (OrderEvent, FillEvent))

            async def handle(self, event):
                if isinstance(event, OrderEvent):
                    self.test.orders_executed.append(event)
                    print(f"📤 订单生成: {event.symbol} {event.side} {event.quantity}")

                    # 执行订单
                    order_record = type('OrderRecord', (), {
                        'order_id': f"test_{int(time.time()*1000)}",
                        'symbol': event.symbol,
                        'side': event.side,
                        'quantity': event.quantity
                    })()

                    fill_event = await self.test.execution_handler.execute_order_internal(
                        event, order_record
                    )

                    if fill_event:
                        await event_bus.publish(fill_event)

                elif isinstance(event, FillEvent):
                    self.test.fills_received.append(event)
                    print(f"💰 成交: {event.symbol} {event.side} {event.quantity} @ ${event.fill_price:,.2f}")

        # 订阅事件
        kline_handler = KlineHandler(self)
        order_handler = OrderHandler(self)

        event_bus.subscribe(KlineEvent, kline_handler)
        event_bus.subscribe(OrderEvent, order_handler)
        event_bus.subscribe(FillEvent, order_handler)

    async def start_kline_stream(self, symbol: str, timeframe: str = '1m'):
        """启动K线WebSocket流"""
        print(f"🔄 启动 {symbol} {timeframe} K线流...")

        self.is_watching_kline = True
        self.kline_task = asyncio.create_task(
            self._watch_kline_loop(symbol, timeframe)
        )

        print(f"✅ K线流已启动")

    async def _watch_kline_loop(self, symbol: str, timeframe: str):
        """K线监听循环"""
        try:
            # 检查是否支持1秒K线
            if hasattr(self.broker.exchange, 'watchOHLCV'):
                print(f"📡 开始监听 {symbol} {timeframe} K线...")

                while self.is_watching_kline:
                    try:
                        # 监听K线
                        ohlcv = await self.broker.exchange.watchOHLCV(symbol, timeframe)

                        # 获取最新K线
                        if ohlcv and len(ohlcv) > 0:
                            latest = ohlcv[-1]
                            # [timestamp, open, high, low, close, volume]

                            kline_event = KlineEvent(
                                symbol=symbol,
                                exchange='okx',
                                market='spot',
                                open=latest[1],
                                high=latest[2],
                                low=latest[3],
                                close=latest[4],
                                volume=latest[5],
                                resolution=timeframe,
                                timestamp=int(latest[0])
                            )

                            await event_bus.publish(kline_event)

                    except Exception as e:
                        if 'not support' in str(e).lower() or 'invalid' in str(e).lower():
                            print(f"❌ {symbol} 不支持 {timeframe} K线")
                            break
                        else:
                            print(f"❌ K线监听错误: {e}")
                            await asyncio.sleep(1)
            else:
                print(f"❌ 交易所不支持watchOHLCV")

        except Exception as e:
            print(f"❌ K线流异常: {e}")
        finally:
            self.is_watching_kline = False


    async def stop(self):
        """停止交易系统"""
        print("\n🚫 停止交易系统...")
        self.is_running = False

        # 兼容旧代码
        if hasattr(self, 'is_watching_kline'):
            self.is_watching_kline = False

        # 取消K线订阅
        if hasattr(self, 'data_provider') and self.data_provider:
            for symbol in self.symbols:
                await self.data_provider.unsubscribe_kline(symbol, self.resolution)
                print(f"  🔇 {symbol} K线订阅已取消")

        # 发送系统停止事件
        await event_bus.publish(SystemStopEvent())

        # 关闭连接
        if hasattr(self, 'data_provider') and self.data_provider:
            self.data_provider.disconnect()
        if hasattr(self, 'broker') and self.broker:
            await self.broker.disconnect()
        if hasattr(self, 'session') and self.session:
            await self.session.close()

        print("✅ 系统已安全停止")

    async def stop_kline_stream(self):
        """停止K线流（兼容旧代码）"""
        await self.stop()

    async def run_test(self):
        """运行完整测试"""
        print("🚀 开始实时K线驱动交易测试")
        print("=" * 60)

        try:
            # 1. 初始化系统
            await self.setup_system()

            # 2. 启动K线流
            await self.start_kline_stream('BTC/USDT', '1m')  # 使用1分钟K线

            # 3. 运行一段时间
            print("\n📊 监控K线并等待交易信号...")
            print("-" * 40)

            # 等待K线和交易
            start_time = time.time()
            while time.time() - start_time < 30:  # 最多运行30秒
                await asyncio.sleep(1)

                # 检查是否有足够的信号
                if len(self.orders_executed) >= 2:
                    print("\n✅ 已生成足够的交易信号")
                    break

            # 4. 停止K线流
            await self.stop_kline_stream()

            # 5. 显示结果
            await self.show_results()

        except Exception as e:
            print(f"❌ 测试异常: {e}")
            import traceback
            traceback.print_exc()

        finally:
            await self.cleanup()

    async def show_results(self):
        """显示测试结果"""
        print("\n" + "=" * 40)
        print("📋 测试结果总结")
        print("=" * 40)

        print(f"\n📊 K线统计:")
        print(f"   接收K线数: {self.kline_count}")

        print(f"\n📤 订单统计:")
        print(f"   生成订单: {len(self.orders_executed)}")
        for i, order in enumerate(self.orders_executed, 1):
            print(f"   {i}. {order.symbol} {order.side} {order.quantity}")

        print(f"\n💰 成交统计:")
        print(f"   成交数量: {len(self.fills_received)}")
        for i, fill in enumerate(self.fills_received, 1):
            print(f"   {i}. {fill.symbol} {fill.side} {fill.quantity} @ ${fill.fill_price:,.2f}")

        # 显示账户状态
        try:
            balance = await self.broker.get_account_balance()
            if balance:
                usdt = balance.get('free', {}).get('USDT', 0)
                btc = balance.get('free', {}).get('BTC', 0)
                print(f"\n💼 账户余额:")
                print(f"   USDT: ${usdt:,.2f}")
                print(f"   BTC: {btc:.6f}")
        except:
            pass

    async def cleanup(self):
        """清理资源"""
        print("\n🧹 清理系统资源...")

        # 停止K线流
        await self.stop_kline_stream()

        # 断开连接
        if self.broker:
            await self.broker.disconnect()

        # 关闭session
        if self.session:
            await self.session.close()

        print("✅ 清理完成")


async def main(trading_hours=None, market_type='spot', symbols=None, leverage=1):
    """
    主函数

    Args:
        trading_hours: 交易时间限制配置
        market_type: 市场类型 'spot' 或 'future'
        symbols: 交易品种列表
        leverage: 杠杆倍数
    """
    system = LiveTradingSystem(
        trading_hours=trading_hours,
        market_type=market_type,
        symbols=symbols,
        leverage=leverage
    )

    # 运行系统
    try:
        await system.setup_system()
        await system.start_kline_streams()

        print("\n🏃 系统运行中（无时间限制）...")
        print("📋 按 Ctrl+C 停止")
        print("-" * 60)

        # 无限运行，直到用户中断
        while True:
            await asyncio.sleep(1)

    except KeyboardInterrupt:
        print("\n\n⛔ 用户中断，正在安全停止...")
    except Exception as e:
        print(f"\n❌ 错误: {e}")
        import traceback
        traceback.print_exc()
    finally:
        # 确保资源被正确释放
        try:
            await system.stop()
            print("✅ 系统已安全停止")
        except Exception as e:
            print(f"⚠️ 清理时出错: {e}")


if __name__ == "__main__":
    import sys
    import argparse

    # 创建参数解析器
    parser = argparse.ArgumentParser(description='OKX实盘交易系统')
    parser.add_argument('--market', type=str, default='future',
                        choices=['spot', 'future'],
                        help='市场类型: spot(现货) 或 future(期货)')
    parser.add_argument('--symbol', type=str, default=None,
                        help='交易品种，如 BTC/USDT 或 BTC/USDT:USDT')
    parser.add_argument('--leverage', type=int, default=1,
                        help='杠杆倍数 (1-125，仅期货有效)')
    parser.add_argument('--time', type=str, default='24/7',
                        help='交易时间: 24/7, stock, 或自定义如9:30-16:00')

    args = parser.parse_args()

    # 处理交易时间
    trading_hours = None
    if args.time != '24/7' and args.time != 'disabled':
        if args.time == 'stock':
            # 股票市场时间（9:30-11:30, 13:00-15:00）
            trading_hours = [
                {'start': 9.5 * 60, 'end': 11.5 * 60},  # 上午
                {'start': 13 * 60, 'end': 15 * 60}      # 下午
            ]
        else:
            # 尝试解析自定义时间
            try:
                # 格式: "9:30-16:00"
                parts = args.time.split('-')
                start = parts[0].split(':')
                end = parts[1].split(':')
                trading_hours = {
                    'start': int(start[0]) * 60 + int(start[1]),
                    'end': int(end[0]) * 60 + int(end[1])
                }
            except:
                print(f"⚠️ 无法解析交易时间: {args.time}，使用24/7模式")

    # 处理交易品种
    if args.symbol:
        symbols = [args.symbol]
    else:
        # 默认品种
        symbols = ['BTC/USDT:USDT'] if args.market == 'future' else ['BTC/USDT']

    print("=" * 60)
    print("🎯 实盘交易系统 - OKX WebSocket")
    print("📋 配置信息:")
    print(f"   市场类型: {args.market}")
    print(f"   交易品种: {symbols}")
    if args.market == 'future':
        print(f"   杠杆倍数: {args.leverage}x")
    print(f"   交易时间: {args.time}")
    print("-" * 60)
    print("📋 交易流程:")
    print("   1. WebSocket K线实时推送")
    print("   2. 因子引擎计算 (SMA/RSI/Volume)")
    print("   3. 策略引擎生成信号")
    print("   4. 风控系统审核")
    print("   5. 订单执行和成交反馈")
    print("=" * 60)
    print()

    asyncio.run(main(
        trading_hours=trading_hours,
        market_type=args.market,
        symbols=symbols,
        leverage=args.leverage
    ))