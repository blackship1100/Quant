#!/usr/bin/env python3
"""
OKX API 配置测试脚本
测试模拟盘API是否配置正确
"""

import asyncio
import ccxt.async_support as ccxt


async def test_okx_api():
    """测试OKX API连接"""

    # API配置（从模拟盘.py中复制）
    config = {
        'apiKey': 'cbfc2800-ca16-4e3a-9b97-f2f83cff7fee',
        'secret': '36XXGxiYDigrQgg5xz4n45bcBW7qeYyW35',
        'password': 'Lxk398972.',
        'enableRateLimit': True,
    }

    print("=" * 60)
    print("🔧 OKX API 配置测试")
    print("=" * 60)

    # 测试1: 沙盒模式（模拟盘）
    print("\n📍 测试1: 沙盒模式（模拟盘）")
    print("-" * 60)

    try:
        exchange_sandbox = ccxt.okx(config)
        exchange_sandbox.set_sandbox_mode(True)

        print(f"API Key: {config['apiKey'][:20]}...")
        print(f"沙盒模式: ✅ 已启用")
        print(f"API URL: {exchange_sandbox.urls.get('api', {}).get('rest', 'N/A')}")

        # 测试获取余额
        print("\n🔄 正在获取账户余额...")
        balance = await exchange_sandbox.fetch_balance()

        print("✅ API连接成功！")
        print("\n💰 账户余额:")

        # 显示所有非零余额
        has_balance = False
        for currency, amount in balance['free'].items():
            if amount > 0:
                has_balance = True
                print(f"   {currency}: {amount:,.4f}")

        if not has_balance:
            print("   ⚠️ 账户余额为空")

        # 显示总资产价值
        if 'total' in balance:
            total_usdt = balance['total'].get('USDT', 0)
            if total_usdt > 0:
                print(f"\n📊 总资产 (USDT): ${total_usdt:,.2f}")

        await exchange_sandbox.close()

    except ccxt.AuthenticationError as e:
        print(f"❌ 认证失败: {e}")
        print("\n可能的原因:")
        print("   1. API Key 或 Secret 或 Passphrase 错误")
        print("   2. API权限不足（需要交易权限）")
        print("   3. IP白名单限制")
        print("   4. API未启用模拟盘功能")
        return False

    except Exception as e:
        print(f"❌ 连接失败: {e}")
        return False

    # 测试2: 正式环境（验证API是否是沙盒专用）
    print("\n" + "=" * 60)
    print("📍 测试2: 正式环境（验证API类型）")
    print("-" * 60)

    try:
        exchange_live = ccxt.okx(config)
        exchange_live.set_sandbox_mode(False)

        print("🔄 正在尝试连接正式环境...")
        balance = await exchange_live.fetch_balance()

        print("⚠️ 警告: 该API可以访问正式环境！")
        print("   请确认是否希望使用真实资金交易")

        await exchange_live.close()

    except ccxt.AuthenticationError as e:
        print("✅ 该API仅限模拟盘使用（推荐）")
        print(f"   正式环境认证失败: {str(e)[:50]}...")

    except Exception as e:
        print(f"ℹ️ 正式环境测试: {str(e)[:50]}...")

    print("\n" + "=" * 60)
    print("✅ API测试完成")
    print("=" * 60)

    return True


async def test_market_data():
    """测试市场数据（不需要API认证）"""
    print("\n" + "=" * 60)
    print("📍 测试3: 公开市场数据")
    print("-" * 60)

    try:
        exchange = ccxt.okx({'enableRateLimit': True})
        exchange.set_sandbox_mode(True)

        print("🔄 正在获取 BTC/USDT 最新价格...")
        ticker = await exchange.fetch_ticker('BTC/USDT')

        print(f"✅ 数据获取成功")
        print(f"   交易对: {ticker['symbol']}")
        print(f"   最新价: ${ticker['last']:,.2f}")
        print(f"   24h涨跌: {ticker['percentage']:.2f}%")
        print(f"   24h成交量: {ticker['quoteVolume']:,.0f} USDT")

        await exchange.close()

    except Exception as e:
        print(f"❌ 市场数据获取失败: {e}")


if __name__ == "__main__":
    asyncio.run(test_okx_api())
    asyncio.run(test_market_data())
