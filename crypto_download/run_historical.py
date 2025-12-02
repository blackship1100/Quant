"""
启动历史下载器
"""
import sys
import subprocess
from pathlib import Path

def main():
    """启动历史下载器"""
    print("=" * 60)
    print("Binance 历史K线下载器")
    print("=" * 60)
    print()

    # 检查historical_downloader.py是否存在
    downloader_file = Path(__file__).parent / "historical_downloader.py"
    if not downloader_file.exists():
        print("错误: 找不到 historical_downloader.py")
        input("\n按回车键退出...")
        sys.exit(1)

    print("正在启动历史下载器...")
    print("-" * 60)
    print()

    try:
        # 运行historical_downloader.py
        subprocess.run([sys.executable, str(downloader_file)], check=True)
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
