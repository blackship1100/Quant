#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
缘分因子库快速开始示例

展示如何使用legacy_adapter快速集成340个技术指标因子
"""

import sys
import os

# 添加项目路径
sys.path.insert(0, '/home/jovyan/work/lxk/quant')

from legacy_adapter import create_legacy_factor
from events import KlineEvent
from datetime import datetime


def demo_single_factor():
    """示例1: 使用单个因子"""
    print("=" * 80)
    print("示例1: 使用单个RSI因子")
    print("=" * 80)

    # 创建RSI因子
    rsi_factor = create_legacy_factor(
        'Rsi',
        period=14,           # RSI周期
        window_size=200,     # 保留200根K线
        update_interval=1    # 每个事件都计算
    )

    # 模拟K线数据
    symbol = 'BTCUSDT'
    prices = [100, 102, 101, 105, 108, 107, 110, 112, 111, 115,
              118, 116, 120, 122, 121, 125, 128, 127, 130, 132]

    print(f"\n处理 {len(prices)} 根K线...")
    print(f"{'序号':<6} {'价格':<10} {'RSI值':<15} {'状态'}")
    print("-" * 50)

    for i, price in enumerate(prices, 1):
        # 创建K线事件
        kline = KlineEvent(
            symbol=symbol,
            timestamp=datetime.now().timestamp(),
            open=price - 0.5,
            high=price + 0.5,
            low=price - 1.0,
            close=price,
            volume=1000
        )

        # 计算RSI
        rsi_value = rsi_factor.calculate(symbol, kline)

        # 显示结果
        if rsi_value is None:
            status = "数据预热中"
            rsi_str = "None"
        else:
            if rsi_value > 70:
                status = "超买 ⚠️"
            elif rsi_value < 30:
                status = "超卖 ⚠️"
            else:
                status = "正常"
            rsi_str = f"{rsi_value:.2f}"

        print(f"{i:<6} {price:<10.2f} {rsi_str:<15} {status}")

    print("\n✅ 单因子计算完成\n")


def demo_multiple_factors():
    """示例2: 使用多个因子"""
    print("=" * 80)
    print("示例2: 同时使用多个因子")
    print("=" * 80)

    # 创建多个因子
    factors = {
        'RSI': create_legacy_factor('Rsi', period=14),
        'MACD': create_legacy_factor('Macd', period=12),
        'CCI': create_legacy_factor('Cci', period=20),
        'Bias': create_legacy_factor('Bias', period=20),
    }

    print(f"\n加载了 {len(factors)} 个因子: {', '.join(factors.keys())}")

    # 模拟K线数据
    symbol = 'ETHUSDT'
    prices = [2000 + i * 10 + (i % 3) * 5 for i in range(30)]

    print(f"\n处理最后10根K线的因子值:")
    print(f"{'序号':<6} {'价格':<10} {'RSI':<10} {'MACD':<10} {'CCI':<10} {'Bias':<10}")
    print("-" * 70)

    for i, price in enumerate(prices, 1):
        kline = KlineEvent(
            symbol=symbol,
            timestamp=datetime.now().timestamp(),
            open=price - 2,
            high=price + 3,
            low=price - 5,
            close=price,
            volume=5000
        )

        # 计算所有因子
        factor_values = {}
        for name, factor in factors.items():
            factor_values[name] = factor.calculate(symbol, kline)

        # 只显示最后10根
        if i > len(prices) - 10:
            rsi_str = f"{factor_values['RSI']:.2f}" if factor_values['RSI'] else "None"
            macd_str = f"{factor_values['MACD']:.4f}" if factor_values['MACD'] else "None"
            cci_str = f"{factor_values['CCI']:.2f}" if factor_values['CCI'] else "None"
            bias_str = f"{factor_values['Bias']:.4f}" if factor_values['Bias'] else "None"

            print(f"{i:<6} {price:<10.2f} {rsi_str:<10} {macd_str:<10} {cci_str:<10} {bias_str:<10}")

    print("\n✅ 多因子计算完成\n")


def demo_factor_categories():
    """示例3: 按类别加载因子"""
    print("=" * 80)
    print("示例3: 按类别批量加载因子")
    print("=" * 80)

    # 定义因子类别
    factor_categories = {
        '趋势类': ['Ma', 'Ema', 'Dema', 'Tema', 'Macd'],
        '动量类': ['Rsi', 'Mtm', 'Roc', 'Cmo', 'Tsi'],
        '波动率': ['Atr', 'Bolling', 'Bbw', 'Cci'],
        '成交量': ['Volume', 'Obv', 'Mfi', 'Vwap'],
    }

    print("\n尝试加载各类别因子:")
    print("-" * 70)

    loaded_factors = {}
    failed_factors = []

    for category, factor_names in factor_categories.items():
        print(f"\n{category}:")
        for factor_name in factor_names:
            try:
                factor = create_legacy_factor(factor_name, period=14)
                loaded_factors[factor_name] = factor
                print(f"  ✓ {factor_name}")
            except Exception as e:
                failed_factors.append(factor_name)
                print(f"  ✗ {factor_name}: {str(e)[:50]}")

    print("\n" + "=" * 70)
    print(f"总结:")
    print(f"  成功加载: {len(loaded_factors)} 个")
    print(f"  加载失败: {len(failed_factors)} 个")

    if failed_factors:
        print(f"  失败列表: {', '.join(failed_factors)}")

    print("\n✅ 批量加载完成\n")


def demo_performance_tuning():
    """示例4: 性能调优"""
    print("=" * 80)
    print("示例4: 性能调优 - 调整update_interval")
    print("=" * 80)

    import time

    symbol = 'BTCUSDT'
    num_events = 1000

    # 测试不同的update_interval
    intervals = [1, 5, 10, 50]

    print(f"\n处理 {num_events} 个K线事件，测试不同的更新间隔:")
    print(f"{'更新间隔':<12} {'耗时(秒)':<12} {'性能'}")
    print("-" * 50)

    for interval in intervals:
        rsi_factor = create_legacy_factor(
            'Rsi',
            period=14,
            window_size=200,
            update_interval=interval  # 调整更新间隔
        )

        start_time = time.time()

        for i in range(num_events):
            kline = KlineEvent(
                symbol=symbol,
                timestamp=datetime.now().timestamp(),
                open=100 + i * 0.1,
                high=101 + i * 0.1,
                low=99 + i * 0.1,
                close=100 + i * 0.1,
                volume=1000
            )
            rsi_factor.calculate(symbol, kline)

        elapsed = time.time() - start_time
        events_per_sec = num_events / elapsed

        performance = "⚡ 快" if interval >= 10 else "🐌 慢" if interval == 1 else "🚶 中等"

        print(f"{interval:<12} {elapsed:<12.4f} {performance} ({events_per_sec:.0f} events/s)")

    print("\n💡 建议:")
    print("  - 回测模式: update_interval=1 (精确计算)")
    print("  - 实盘模式: update_interval=10 (平衡性能)")
    print("  - 快速筛选: update_interval=50 (提升速度)")
    print("\n✅ 性能测试完成\n")


def main():
    """主函数"""
    print("\n" + "=" * 80)
    print("缘分因子库 - 快速开始示例".center(80))
    print("=" * 80)

    try:
        # 运行所有示例
        demo_single_factor()
        input("按回车继续下一个示例...")

        demo_multiple_factors()
        input("按回车继续下一个示例...")

        demo_factor_categories()
        input("按回车继续下一个示例...")

        demo_performance_tuning()

        print("\n" + "=" * 80)
        print("所有示例运行完成！".center(80))
        print("=" * 80)
        print("\n📚 更多信息请查看: README.md")
        print("🔧 工具脚本: legacy_adapter.py, 智能转换器.py")
        print("📊 分析报告: ../缘分因子_converted/conversion_report.md\n")

    except KeyboardInterrupt:
        print("\n\n⚠️  用户中断")
    except Exception as e:
        print(f"\n\n❌ 错误: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    main()
