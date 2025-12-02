#!/usr/bin/env python3
"""
详细API测试（禁用SSL验证）
"""

import asyncio
import ccxt.async_support as ccxt
import aiohttp


async def test_api():
    """测试API配置"""

    config = {
        'apiKey': 'cbfc2800-ca16-4e3a-9b97-f2f83cff7fee',
        'secret': '3FCF3A4DC0DC17793C10EF9CB328BEEA',
        'password': 'Lxk398972.',
        'enableRateLimit': True,
        'timeout': 30000,
    }

    print("=" * 60)
    print("🔧 测试API配置（禁用SSL验证）")
    print("=" * 60)

    # 创建禁用SSL的session
    connector = aiohttp.TCPConnector(ssl=False)
    session = aiohttp.ClientSession(connector=connector)

    try:
        exchange = ccxt.okx(config)
        exchange.session = session
        exchange.set_sandbox_mode(True)

        print(f"\n📍 沙盒模式: ✅")
        print(f"📍 API URL: {exchange.urls.get('api', {})}")

        print("\n🔄 测试1: 获取服务器时间（公开接口）")
        try:
            server_time = await exchange.fetch_time()
            from datetime import datetime
            dt = datetime.fromtimestamp(server_time / 1000)
            print(f"   ✅ 成功: {dt.strftime('%Y-%m-%d %H:%M:%S')}")
        except Exception as e:
            print(f"   ❌ 失败: {e}")

        print("\n🔄 测试2: 获取BTC价格（公开接口）")
        try:
            ticker = await exchange.fetch_ticker('BTC/USDT')
            print(f"   ✅ 成功: ${ticker['last']:,.2f}")
        except Exception as e:
            print(f"   ❌ 失败: {e}")

        print("\n🔄 测试3: 获取账户余额（需要认证）")
        try:
            balance = await exchange.fetch_balance()
            print(f"   ✅ 认证成功！")

            print("\n" + "=" * 60)
            print("💰 账户余额")
            print("=" * 60)

            has_balance = False
            for currency, amount in sorted(balance['free'].items()):
                if amount > 0:
                    has_balance = True
                    total = balance.get('total', {}).get(currency, amount)
                    print(f"   {currency:8s}: 可用 {amount:>15,.4f}  |  总计 {total:>15,.4f}")

            if not has_balance:
                print("   ⚠️ 账户余额为空")
                print("   💡 请登录OKX模拟盘后台，在'资产'页面充值测试资金")

            # USDT汇总
            usdt_free = balance.get('free', {}).get('USDT', 0)
            usdt_total = balance.get('total', {}).get('USDT', 0)

            print("\n" + "=" * 60)
            print(f"📊 可交易资金（USDT）")
            print("=" * 60)
            print(f"   可用: ${usdt_free:,.2f} USDT")
            print(f"   总计: ${usdt_total:,.2f} USDT")

            if usdt_free > 0:
                print(f"\n   策略将使用: ${usdt_free * 0.9:,.2f} USDT (90%)")

            await exchange.close()
            await session.close()
            return True

        except ccxt.AuthenticationError as e:
            print(f"   ❌ 认证失败: {e}")
            await exchange.close()
            await session.close()
            return False

        except Exception as e:
            print(f"   ❌ 错误: {e}")
            await exchange.close()
            await session.close()
            return False

    except Exception as e:
        print(f"\n❌ 初始化失败: {e}")
        import traceback
        traceback.print_exc()
        try:
            await session.close()
        except:
            pass
        return False


if __name__ == "__main__":
    result = asyncio.run(test_api())

    print("\n" + "=" * 60)
    if result:
        print("✅ API配置正确，可以运行策略")
    else:
        print("❌ API配置失败，请检查密钥")
    print("=" * 60)
