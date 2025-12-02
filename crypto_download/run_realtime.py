"""
启动实时采集器
"""
import sys
import subprocess
from pathlib import Path

def main():
    """启动实时采集器"""
    print("=" * 60)
    print("Binance K线实时采集器")
    print("=" * 60)
    print()

    # 检查realtime_collector.py是否存在
    collector_file = Path(__file__).parent / "realtime_collector.py"
    if not collector_file.exists():
        print("错误: 找不到 realtime_collector.py")
        input("\n按回车键退出...")
        sys.exit(1)

    print("正在启动实时采集器...")
    print("按 Ctrl+C 可以停止程序")
    print("-" * 60)
    print()

    try:
        # 运行realtime_collector.py
        subprocess.run([sys.executable, str(collector_file)], check=True)
    except KeyboardInterrupt:
        print("\n\n用户中断，程序退出")
    except subprocess.CalledProcessError as e:
        print(f"\n程序异常退出: {e}")
        input("\n按回车键退出...")
        sys.exit(1)
    except Exception as e:
        print(f"\n启动失败: {e}")
        input("\n按回车键退出...")
        sys.exit(1)

if __name__ == "__main__":
    main()
