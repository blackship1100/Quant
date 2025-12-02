#!/usr/bin/env python3
"""
OKX API 诊断脚本
详细检查API配置问题
"""

import asyncio
import ccxt.async_support as ccxt
import hashlib
import hmac
import base64
import time


def check_api_format():
    """检查API格式"""
    print("=" * 60)
    print("🔍 API格式检查")
    print("=" * 60)

    api_key = 'cbfc2800-ca16-4e3a-9b97-f2f83cff7fee'
    secret_key = '36XXGxiYDigrQgg5xz4n45bcBW7qeYyW35'
    passphrase = 'Lxk398972.'

    print(f"\n1. API Key:")
    print(f"   值: {api_key}")
    print(f"   长度: {len(api_key)} 字符")
    print(f"   格式: {'✅ UUID格式' if '-' in api_key else '⚠️ 非标准格式'}")

    print(f"\n2. Secret Key:")
    print(f"   值: {secret_key[:10]}...{secret_key[-10:]}")
    print(f"   长度: {len(secret_key)} 字符")
    print(f"   格式: {'✅ 包含数字和字母' if secret_key.isalnum() else '⚠️ 包含特殊字符'}")

    print(f"\n3. Passphrase:")
    print(f"   值: {passphrase}")
    print(f"   长度: {len(passphrase)} 字符")

    # 检查是否有隐藏字符
    print(f"\n4. 隐藏字符检查:")
    for name, value in [('API Key', api_key), ('Secret', secret_key), ('Passphrase', passphrase)]:
        has_space = ' ' in value
        has_newline = '\n' in value or '\r' in value
        if has_space or has_newline:
            print(f"   ⚠️ {name} 包含空格或换行符")
        else:
            print(f"   ✅ {name} 无隐藏字符")


async def test_different_configs():
    """测试不同的配置方式"""
    print("\n" + "=" * 60)
    print("🧪 测试不同配置方式")
    print("=" * 60)

    configs = [
        {
            'name': '配置1: 使用 secret',
            'config': {
                'apiKey': 'cbfc2800-ca16-4e3a-9b97-f2f83cff7fee',
                'secret': '36XXGxiYDigrQgg5xz4n45bcBW7qeYyW35',
                'password': 'Lxk398972.',
            }
        },
        {
            'name': '配置2: 使用 secretKey',
            'config': {
                'apiKey': 'cbfc2800-ca16-4e3a-9b97-f2f83cff7fee',
                'secretKey': '36XXGxiYDigrQgg5xz4n45bcBW7qeYyW35',
                'password': 'Lxk398972.',
            }
        },
        {
            'name': '配置3: 使用 passphrase',
            'config': {
                'apiKey': 'cbfc2800-ca16-4e3a-9b97-f2f83cff7fee',
                'secret': '36XXGxiYDigrQgg5xz4n45bcBW7qeYyW35',
                'passphrase': 'Lxk398972.',
            }
        },
    ]

    for test in configs:
        print(f"\n{'='*60}")
        print(f"测试: {test['name']}")
        print('-' * 60)

        try:
            exchange = ccxt.okx(test['config'])
            exchange.set_sandbox_mode(True)

            print("🔄 尝试连接...")
            balance = await exchange.fetch_balance()

            print("✅ 连接成功！")
            print(f"账户余额: {balance.get('free', {}).get('USDT', 0)} USDT")

            await exchange.close()
            return test['name']  # 成功就返回

        except ccxt.AuthenticationError as e:
            print(f"❌ 认证失败: {str(e)[:80]}")
            try:
                await exchange.close()
            except:
                pass

        except Exception as e:
            print(f"❌ 错误: {str(e)[:80]}")
            try:
                await exchange.close()
            except:
                pass

    return None


async def test_api_permissions():
    """测试API权限"""
    print("\n" + "=" * 60)
    print("🔐 API权限测试")
    print("=" * 60)

    config = {
        'apiKey': 'cbfc2800-ca16-4e3a-9b97-f2f83cff7fee',
        'secret': '36XXGxiYDigrQgg5xz4n45bcBW7qeYyW35',
        'password': 'Lxk398972.',
    }

    try:
        exchange = ccxt.okx(config)
        exchange.set_sandbox_mode(True)

        # 测试不同的API端点
        tests = [
            ('获取时间', lambda: exchange.fetch_time()),
            ('获取余额', lambda: exchange.fetch_balance()),
            ('获取订单', lambda: exchange.fetch_orders('BTC/USDT', limit=1)),
        ]

        for name, func in tests:
            try:
                print(f"\n🔄 测试: {name}")
                result = await func()
                print(f"   ✅ 成功")
            except ccxt.AuthenticationError as e:
                print(f"   ❌ 认证失败: {str(e)[:60]}")
            except Exception as e:
                print(f"   ⚠️ 其他错误: {str(e)[:60]}")

        await exchange.close()

    except Exception as e:
        print(f"❌ 初始化失败: {e}")


def print_help():
    """打印帮助信息"""
    print("\n" + "=" * 60)
    print("💡 故障排查建议")
    print("=" * 60)
    print("""
1. 检查OKX后台API配置:
   - 登录 OKX 模拟盘后台
   - 进入 API 管理页面
   - 确认API密钥状态为"已启用"

2. 验证API权限:
   - 需要勾选 "读取" 和 "交易" 权限
   - 模拟盘API与正式API是分开的

3. IP白名单:
   - 确认是否设置了IP白名单
   - 如果设置了，需要添加当前服务器IP

4. API密钥正确性:
   - API Key: 通常是UUID格式
   - Secret Key: 通常是32位字符串
   - Passphrase: 创建API时设置的密码

5. 重新生成API:
   - 如果以上都正确，尝试删除旧API
   - 重新生成新的API密钥
   - 确保勾选"模拟盘"选项

6. Secret Key格式:
   - OKX的Secret可能需要Base64编码
   - 确认复制时没有多余的空格

建议操作:
→ 登录 OKX 模拟盘后台重新生成API密钥
→ 确保复制完整的密钥（包括开头和结尾）
→ 检查是否有IP白名单限制
""")


async def main():
    """主函数"""
    check_api_format()
    await test_different_configs()
    await test_api_permissions()
    print_help()


if __name__ == "__main__":
    asyncio.run(main())
