#!/usr/bin/env python3
"""
测试OKX下单功能
"""

import asyncio
import aiohttp
from trading.brokers.ccxt import CCXTBroker


async def test_order():
    """测试下单"""

    config = {
        'apiKey': 'cbfc2800-ca16-4e3a-9b97-f2f83cff7fee',
        'secretKey': '3FCF3A4DC0DC17793C10EF9CB328BEEA',
        'passphrase': 'Lxk398972.',
    }

    # 创建session
    connector = aiohttp.TCPConnector(ssl=False)
    session = aiohttp.ClientSession(connector=connector)
    config['session'] = session

    print("=" * 60)
    print("🧪 测试OKX期货下单")
    print("=" * 60)

    try:
        # 创建broker
        broker = CCXTBroker('okx', config, sandbox=True, use_websocket=True)

        # 连接
        print("\n1️⃣ 连接OKX...")
        if not await broker.connect():
            print("❌ 连接失败")
            return

        print("✅ 连接成功")

        # 获取余额
        print("\n2️⃣ 获取账户余额...")
        balance = await broker.get_account_balance()
        usdt_free = balance.get('free', {}).get('USDT', 0)
        print(f"   可用: ${usdt_free:,.2f} USDT")

        # 获取BTC当前价格
        print("\n3️⃣ 获取BTC价格...")
        ticker = await broker.get_ticker('BTC/USDT:USDT')
        current_price = ticker['last']
        print(f"   当前价格: ${current_price:,.2f}")

        # 测试买入（做多）
        print("\n4️⃣ 测试买入订单（做多）...")
        quantity = 0.01  # 最小单位
        print(f"   数量: {quantity} BTC")
        print(f"   预计金额: ${quantity * current_price:,.2f}")

        # 不指定posSide，让OKX自动判断
        order = await broker.create_order(
            symbol='BTC/USDT:USDT',
            side='buy',
            quantity=quantity,
            order_type='market'
        )

        if order:
            print(f"✅ 订单创建成功: {order.get('id')}")
            print(f"   状态: {order.get('status')}")
            print(f"   成交数量: {order.get('filled', 0)}")
            print(f"   成交金额: ${order.get('cost', 0):,.2f}")

            # 等待一下再测试卖出
            await asyncio.sleep(2)

            # 测试卖出（平仓）
            print("\n5️⃣ 测试卖出订单（平仓）...")
            close_order = await broker.create_order(
                symbol='BTC/USDT:USDT',
                side='sell',
                quantity=quantity,
                order_type='market'
            )

            if close_order:
                print(f"✅ 平仓订单创建成功: {close_order.get('id')}")
                print(f"   状态: {close_order.get('status')}")
            else:
                print("❌ 平仓订单失败")
        else:
            print("❌ 订单创建失败")

        # 断开连接
        await broker.disconnect()
        await session.close()

        print("\n" + "=" * 60)
        print("✅ 测试完成")
        print("=" * 60)

    except Exception as e:
        print(f"\n❌ 测试异常: {e}")
        import traceback
        traceback.print_exc()
        try:
            await session.close()
        except:
            pass


if __name__ == "__main__":
    asyncio.run(test_order())
