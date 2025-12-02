#!/usr/bin/env python3
"""
检查刷新频率和后台更新器状态
"""

import requests
import time
from datetime import datetime

print("=" * 70)
print("🔍 刷新频率诊断工具")
print("=" * 70)
print()

print("📊 监控API请求频率（观察10次请求）...")
print("-" * 70)

timestamps = []
prev_data = None

for i in range(10):
    try:
        start_time = time.time()
        response = requests.get('http://localhost:5000/api/status', timeout=3)
        elapsed = (time.time() - start_time) * 1000  # 转换为毫秒

        if response.status_code == 200:
            data = response.json()
            current_time = datetime.now()
            timestamps.append(current_time)

            last_update = data.get('last_update', '')
            account = data.get('account', {})
            balance = account.get('balance', 0)

            # 检查数据是否有变化
            changed = "📝 数据已更新" if prev_data != data else "⏸️ 数据未变"
            prev_data = data

            print(f"{i+1}. [{current_time.strftime('%H:%M:%S')}] "
                  f"响应时间: {elapsed:.0f}ms | "
                  f"余额: ${balance:,.2f} | "
                  f"后台更新: {last_update} | "
                  f"{changed}")

            # 计算间隔
            if len(timestamps) >= 2:
                interval = (timestamps[-1] - timestamps[-2]).total_seconds()
                print(f"   ⏱️ 距离上次请求: {interval:.1f}秒")
        else:
            print(f"{i+1}. ❌ 请求失败: {response.status_code}")

    except Exception as e:
        print(f"{i+1}. ❌ 错误: {e}")

    # 等待5秒
    if i < 9:
        time.sleep(5)

print()
print("-" * 70)
print("📈 统计分析")
print("-" * 70)

if len(timestamps) >= 2:
    intervals = []
    for i in range(1, len(timestamps)):
        interval = (timestamps[i] - timestamps[i-1]).total_seconds()
        intervals.append(interval)

    avg_interval = sum(intervals) / len(intervals)
    min_interval = min(intervals)
    max_interval = max(intervals)

    print(f"平均请求间隔: {avg_interval:.2f}秒")
    print(f"最小间隔: {min_interval:.2f}秒")
    print(f"最大间隔: {max_interval:.2f}秒")
    print()

    if abs(avg_interval - 5.0) < 0.5:
        print("✅ 刷新频率正常（约5秒）")
    else:
        print(f"⚠️ 刷新频率异常（期望5秒，实际{avg_interval:.2f}秒）")

print()
print("=" * 70)
print("💡 说明")
print("=" * 70)
print("1. Notebook中的自动刷新是客户端控制的")
print("2. 每次运行自动刷新单元格都会创建新的循环")
print("3. 如果同时运行多个自动刷新单元格，会有多个并发请求")
print("4. Flask后台更新器每5秒更新一次数据（独立运行）")
print()
print("🔧 建议:")
print("   - 只运行一个自动刷新单元格")
print("   - 如果要停止，点击Notebook的停止按钮")
print("   - 重新运行前先停止之前的刷新循环")
print()
