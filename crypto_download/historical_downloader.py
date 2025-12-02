"""
Binance 历史K线下载器
功能：可选择时间范围，批量下载历史K线数据
支持现货和合约市场
"""

import requests
import pandas as pd
from datetime import datetime, timedelta
import time
import os
import logging
import sys
import json
from typing import List, Optional
from dataclasses import dataclass
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

# =====================================================================
# 配置
# =====================================================================
@dataclass
class DownloadConfig:
    """下载配置"""
    # API配置
    base_url: str = "https://fapi.binance.com"  # 默认合约API
    spot_url: str = "https://api.binance.com"
    api_timeout: int = 30
    request_delay: float = 0.05

    # 下载配置
    market_type: str = "futures"  # futures 或 spot
    interval: str = "1m"
    batch_limit: int = 1000  # 每次请求的K线数量
    max_workers: int = 4  # 并发线程数

    # 数据配置
    data_file: str = "historical_klines.csv"
    log_file: str = "historical_downloader.log"

config = DownloadConfig()

# =====================================================================
# 日志配置
# =====================================================================
def setup_logger():
    """配置日志"""
    logger = logging.getLogger("HistoricalDownloader")
    logger.setLevel(logging.INFO)

    file_handler = logging.FileHandler(config.log_file, encoding='utf-8')
    console_handler = logging.StreamHandler(sys.stdout)

    formatter = logging.Formatter(
        '%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger

logger = setup_logger()

# =====================================================================
# CLI交互
# =====================================================================
class CLI:
    """命令行交互界面"""

    @staticmethod
    def print_header():
        """打印标题"""
        print("\n" + "=" * 60)
        print(" " * 15 + "Binance 历史K线下载器")
        print("=" * 60)

    @staticmethod
    def select_market() -> str:
        """选择市场类型"""
        print("\n请选择市场类型:")
        print("1. 现货 (Spot)")
        print("2. 合约 (Futures/Perpetual)")

        while True:
            choice = input("\n请输入选项 (1/2, 默认2): ").strip() or "2"
            if choice == "1":
                return "spot"
            elif choice == "2":
                return "futures"
            else:
                print("无效选项，请重新输入")

    @staticmethod
    def select_interval() -> str:
        """选择K线周期"""
        print("\n请选择K线周期:")
        print("1. 1分钟 (1m)")
        print("2. 5分钟 (5m)")
        print("3. 15分钟 (15m)")
        print("4. 1小时 (1h)")
        print("5. 4小时 (4h)")
        print("6. 1天 (1d)")

        intervals = {
            "1": "1m",
            "2": "5m",
            "3": "15m",
            "4": "1h",
            "5": "4h",
            "6": "1d"
        }

        while True:
            choice = input("\n请输入选项 (1-6, 默认1): ").strip() or "1"
            if choice in intervals:
                return intervals[choice]
            else:
                print("无效选项，请重新输入")

    @staticmethod
    def input_date_range() -> tuple:
        """输入日期范围"""
        print("\n请输入下载的日期范围:")
        print("格式: YYYY-MM-DD")
        print(f"示例: 2024-01-01")

        while True:
            try:
                start_str = input("\n开始日期 (默认30天前): ").strip()
                if not start_str:
                    start_date = datetime.now() - timedelta(days=30)
                else:
                    start_date = datetime.strptime(start_str, "%Y-%m-%d")

                end_str = input("结束日期 (默认今天): ").strip()
                if not end_str:
                    end_date = datetime.now()
                else:
                    end_date = datetime.strptime(end_str, "%Y-%m-%d")

                if start_date >= end_date:
                    print("错误: 开始日期必须早于结束日期")
                    continue

                days = (end_date - start_date).days
                print(f"\n确认下载范围:")
                print(f"  开始: {start_date.strftime('%Y-%m-%d')}")
                print(f"  结束: {end_date.strftime('%Y-%m-%d')}")
                print(f"  天数: {days} 天")

                confirm = input("\n确认? (y/n, 默认y): ").strip().lower() or "y"
                if confirm == "y":
                    return start_date, end_date
                else:
                    print("请重新输入")

            except ValueError as e:
                print(f"日期格式错误: {e}")
                continue

    @staticmethod
    def input_symbols() -> List[str]:
        """输入交易对"""
        print("\n请输入要下载的交易对:")
        print("格式: 用逗号分隔，例如: BTCUSDT,ETHUSDT,BNBUSDT")
        print("或输入 'top50' 自动选择交易量前50")

        while True:
            input_str = input("\n交易对 (默认top50): ").strip() or "top50"

            if input_str.lower() == "top50":
                return ["top50"]

            symbols = [s.strip().upper() for s in input_str.split(',') if s.strip()]
            if symbols:
                print(f"\n确认下载 {len(symbols)} 个交易对: {', '.join(symbols[:5])}" +
                      (f"... 等{len(symbols)}个" if len(symbols) > 5 else ""))
                confirm = input("确认? (y/n, 默认y): ").strip().lower() or "y"
                if confirm == "y":
                    return symbols
            else:
                print("请输入至少一个交易对")

# =====================================================================
# API交互
# =====================================================================
class BinanceHistoricalAPI:
    """Binance历史数据API"""

    def __init__(self, market_type: str):
        self.market_type = market_type
        self.base_url = config.base_url if market_type == "futures" else config.spot_url
        self.session = requests.Session()
        # 添加请求头
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'application/json',
            'Accept-Language': 'en-US,en;q=0.9',
        })

    def get_top_symbols(self, limit: int = 50) -> List[str]:
        """获取交易量最大的N个交易对"""
        try:
            if self.market_type == "futures":
                endpoint = "/fapi/v1/ticker/24hr"
            else:
                endpoint = "/api/v3/ticker/24hr"

            response = self.session.get(
                self.base_url + endpoint,
                timeout=config.api_timeout
            )
            response.raise_for_status()

            tickers = response.json()
            usdt_tickers = [
                t for t in tickers
                if t['symbol'].endswith('USDT') and float(t.get('quoteVolume', 0)) > 0
            ]

            usdt_tickers.sort(key=lambda x: float(x.get('quoteVolume', 0)), reverse=True)
            symbols = [t['symbol'] for t in usdt_tickers[:limit]]

            logger.info(f"获取到前{len(symbols)}个交易对")
            return symbols

        except Exception as e:
            logger.error(f"获取交易对失败: {e}")
            return []

    def download_symbol_klines(self, symbol: str, start_date: datetime, end_date: datetime,
                               interval: str) -> pd.DataFrame:
        """下载单个交易对的历史K线"""
        logger.info(f"开始下载 {symbol} ({start_date.strftime('%Y-%m-%d')} 至 {end_date.strftime('%Y-%m-%d')})")

        if self.market_type == "futures":
            endpoint = "/fapi/v1/klines"
        else:
            endpoint = "/api/v3/klines"

        all_klines = []
        current_start = int(start_date.timestamp() * 1000)
        end_time = int(end_date.timestamp() * 1000)
        batch_count = 0

        while current_start < end_time:
            try:
                params = {
                    'symbol': symbol,
                    'interval': interval,
                    'startTime': current_start,
                    'endTime': end_time,
                    'limit': config.batch_limit
                }

                response = self.session.get(
                    self.base_url + endpoint,
                    params=params,
                    timeout=config.api_timeout
                )
                response.raise_for_status()

                klines = response.json()

                if not klines or len(klines) == 0:
                    break

                all_klines.extend(klines)
                batch_count += 1

                # 更新起始时间
                current_start = klines[-1][0] + 60000  # 加1分钟

                # 每100批次显示进度
                if batch_count % 100 == 0:
                    current_date = datetime.fromtimestamp(klines[-1][0]/1000)
                    logger.info(f"  {symbol} 进度: {len(all_klines)} 条, 当前: {current_date.strftime('%Y-%m-%d')}")

                # 如果返回的数据少于限制，说明到达终点
                if len(klines) < config.batch_limit:
                    break

                time.sleep(config.request_delay)

            except Exception as e:
                logger.error(f"  {symbol} 批次{batch_count}下载失败: {e}")
                break

        if all_klines:
            df = self._klines_to_dataframe(symbol, all_klines)
            logger.info(f"{symbol} 下载完成: {len(df)} 条")
            return df
        else:
            logger.warning(f"{symbol} 未获取到数据")
            return pd.DataFrame()

    def _klines_to_dataframe(self, symbol: str, klines: List) -> pd.DataFrame:
        """将K线数据转换为DataFrame"""
        df = pd.DataFrame(klines, columns=[
            'open_time', 'open', 'high', 'low', 'close', 'volume',
            'close_time', 'quote_volume', 'trades', 'taker_buy_volume',
            'taker_buy_quote_volume', 'ignore'
        ])

        df['open_time'] = pd.to_datetime(df['open_time'], unit='ms')
        df['close_time'] = pd.to_datetime(df['close_time'], unit='ms')

        numeric_cols = ['open', 'high', 'low', 'close', 'volume',
                       'quote_volume', 'taker_buy_volume', 'taker_buy_quote_volume']
        for col in numeric_cols:
            df[col] = pd.to_numeric(df[col], errors='coerce')

        df['trades'] = df['trades'].astype(int)

        df.insert(0, 'symbol', symbol)
        df.insert(1, 'product_type', 'perpetual' if self.market_type == "futures" else 'spot')
        df.insert(2, 'exchange', 'binance')

        df = df.drop('ignore', axis=1)

        return df

# =====================================================================
# 下载管理器
# =====================================================================
class HistoricalDownloader:
    """历史数据下载管理器"""

    def __init__(self, market_type: str, interval: str, start_date: datetime,
                 end_date: datetime, symbols: List[str]):
        self.api = BinanceHistoricalAPI(market_type)
        self.market_type = market_type
        self.interval = interval
        self.start_date = start_date
        self.end_date = end_date
        self.symbols = symbols
        self.csv_lock = threading.Lock()

    def download_all(self):
        """下载所有交易对"""
        logger.info("=" * 60)
        logger.info("开始批量下载")
        logger.info("=" * 60)
        logger.info(f"市场类型: {self.market_type}")
        logger.info(f"K线周期: {self.interval}")
        logger.info(f"时间范围: {self.start_date.strftime('%Y-%m-%d')} 至 {self.end_date.strftime('%Y-%m-%d')}")
        logger.info(f"交易对数: {len(self.symbols)}")
        logger.info("=" * 60)

        # 处理 top50
        if self.symbols == ["top50"]:
            logger.info("正在获取交易量前50的交易对...")
            self.symbols = self.api.get_top_symbols(50)

        if not self.symbols:
            logger.error("没有可下载的交易对")
            return

        # 多线程下载
        success_count = 0
        failed_count = 0
        total_klines = 0

        with ThreadPoolExecutor(max_workers=config.max_workers) as executor:
            future_to_symbol = {
                executor.submit(
                    self.api.download_symbol_klines,
                    symbol, self.start_date, self.end_date, self.interval
                ): symbol
                for symbol in self.symbols
            }

            for future in as_completed(future_to_symbol):
                symbol = future_to_symbol[future]
                try:
                    df = future.result()
                    if df is not None and not df.empty:
                        self._append_to_csv(df)
                        success_count += 1
                        total_klines += len(df)
                    else:
                        failed_count += 1
                except Exception as e:
                    logger.error(f"{symbol} 下载异常: {e}")
                    failed_count += 1

        # 输出统计
        logger.info("=" * 60)
        logger.info("下载完成")
        logger.info("=" * 60)
        logger.info(f"成功: {success_count}, 失败: {failed_count}")
        logger.info(f"总K线数: {total_klines:,}")

        if os.path.exists(config.data_file):
            size = os.path.getsize(config.data_file) / (1024 * 1024)
            logger.info(f"文件大小: {size:.2f} MB")

        logger.info("=" * 60)

    def _append_to_csv(self, df: pd.DataFrame):
        """追加数据到CSV"""
        if df is None or df.empty:
            return

        try:
            with self.csv_lock:
                if os.path.exists(config.data_file):
                    df.to_csv(config.data_file, mode='a', header=False,
                             index=False, encoding='utf-8-sig')
                else:
                    df.to_csv(config.data_file, index=False, encoding='utf-8-sig')
        except Exception as e:
            logger.error(f"保存数据失败: {e}")

# =====================================================================
# 主入口
# =====================================================================
def main():
    """主函数"""
    cli = CLI()
    cli.print_header()

    # 用户交互
    market_type = cli.select_market()
    interval = cli.select_interval()
    start_date, end_date = cli.input_date_range()
    symbols = cli.input_symbols()

    # 更新配置
    config.market_type = market_type
    config.interval = interval
    config.data_file = f"historical_{market_type}_{interval}.csv"
    config.log_file = f"historical_{market_type}.log"

    # 重新设置logger以使用新的日志文件
    global logger
    logger = setup_logger()

    # 开始下载
    print("\n开始下载，请稍候...")
    downloader = HistoricalDownloader(market_type, interval, start_date, end_date, symbols)
    downloader.download_all()

    print(f"\n下载完成！数据已保存至: {config.data_file}")
    print(f"日志文件: {config.log_file}")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n用户中断，退出程序")
        sys.exit(0)
    except Exception as e:
        print(f"\n程序异常: {e}")
        sys.exit(1)
