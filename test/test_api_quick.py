#!/usr/bin/env python3
"""
快速API测试
"""

import asyncio
import ccxt.async_support as ccxt


async def test_api():
    """测试新的API配置"""

    config = {
        'apiKey': 'cbfc2800-ca16-4e3a-9b97-f2f83cff7fee',
        'secret': '3FCF3A4DC0DC17793C10EF9CB328BEEA',
        'password': 'Lxk398972.',
        'enableRateLimit': True,
    }

    print("=" * 60)
    print("🔧 测试新的API配置")
    print("=" * 60)
    print(f"\nAPI Key: {config['apiKey'][:20]}...")
    print(f"Secret: {config['secret'][:10]}...{config['secret'][-10:]}")
    print(f"Password: {config['password']}")

    try:
        exchange = ccxt.okx(config)
        exchange.set_sandbox_mode(True)

        print("\n🔄 连接OKX模拟盘...")
        balance = await exchange.fetch_balance()

        print("✅ API连接成功！\n")
        print("=" * 60)
        print("💰 账户余额信息")
        print("=" * 60)

        # 显示所有币种余额
        if 'free' in balance:
            has_balance = False
            for currency, amount in sorted(balance['free'].items()):
                if amount > 0:
                    has_balance = True
                    total = balance.get('total', {}).get(currency, amount)
                    print(f"   {currency:8s}: 可用 {amount:>15,.4f}  |  总计 {total:>15,.4f}")

            if not has_balance:
                print("   ⚠️ 账户余额为空，需要在OKX模拟盘后台充值")

        # 显示USDT总资产
        usdt_total = balance.get('total', {}).get('USDT', 0)
        usdt_free = balance.get('free', {}).get('USDT', 0)

        if usdt_free > 0 or usdt_total > 0:
            print("\n" + "=" * 60)
            print(f"📊 USDT资产汇总")
            print("=" * 60)
            print(f"   可用余额: ${usdt_free:,.2f} USDT")
            print(f"   总资产:   ${usdt_total:,.2f} USDT")

        await exchange.close()
        return True

    except ccxt.AuthenticationError as e:
        print(f"\n❌ 认证失败: {e}")
        print("\n💡 请检查:")
        print("   1. API Key 是否正确")
        print("   2. Secret Key 是否完整")
        print("   3. Passphrase 是否匹配")
        print("   4. API是否启用了'读取'和'交易'权限")
        print("   5. 是否有IP白名单限制")
        return False

    except Exception as e:
        print(f"\n❌ 连接失败: {e}")
        return False


if __name__ == "__main__":
    result = asyncio.run(test_api())

    if result:
        print("\n" + "=" * 60)
        print("✅ API配置正确，可以开始交易")
        print("=" * 60)
    else:
        print("\n" + "=" * 60)
        print("❌ API配置有问题，需要修正")
        print("=" * 60)
