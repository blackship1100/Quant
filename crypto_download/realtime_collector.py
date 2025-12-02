"""
Binance K线实时采集器
参考 flash-collector 架构设计
功能：持续运行，定期采集最新的K线数据
"""

import requests
import pandas as pd
from datetime import datetime, timedelta, timezone
import time
import os
import logging
import signal
import sys
import json
from typing import Dict, List, Optional
from dataclasses import dataclass, field
import threading
import atexit

# =====================================================================
# 配置管理
# =====================================================================
@dataclass
class Config:
    """集中配置管理"""
    # API配置
    base_url: str = "https://fapi.binance.com"  # 合约API
    spot_url: str = "https://api.binance.com"    # 现货API
    api_timeout: int = 10
    request_delay: float = 0.1  # 请求间隔(秒)

    # 采集配置
    collection_interval: int = 60  # 采集间隔(秒)
    interval: str = "1m"  # K线周期
    market_type: str = "futures"  # futures 或 spot

    # 数据配置
    data_file: str = "realtime_klines.csv"
    log_file: str = "realtime_collector.log"
    max_symbols: int = 50  # 采集前N个交易对

    # 监控配置
    stats_interval: int = 300  # 统计输出间隔(秒)

config = Config()

# =====================================================================
# 日志配置
# =====================================================================
def setup_logger():
    """配置日志"""
    logger = logging.getLogger("RealtimeCollector")
    logger.setLevel(logging.INFO)

    # 文件处理器
    file_handler = logging.FileHandler(config.log_file, encoding='utf-8')
    file_handler.setLevel(logging.INFO)

    # 控制台处理器
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)

    # 格式化
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger

logger = setup_logger()

# =====================================================================
# 监控统计
# =====================================================================
class CollectorMonitor:
    """采集监控"""

    def __init__(self):
        self.lock = threading.Lock()
        self.total_requests = 0
        self.success_requests = 0
        self.failed_requests = 0
        self.total_klines = 0
        self.start_time = datetime.now()

    def record_success(self, klines_count: int):
        """记录成功"""
        with self.lock:
            self.success_requests += 1
            self.total_requests += 1
            self.total_klines += klines_count

    def record_failure(self):
        """记录失败"""
        with self.lock:
            self.failed_requests += 1
            self.total_requests += 1

    def get_stats(self) -> Dict:
        """获取统计信息"""
        with self.lock:
            runtime = (datetime.now() - self.start_time).total_seconds()
            success_rate = (self.success_requests / self.total_requests * 100) if self.total_requests > 0 else 0

            return {
                "runtime": f"{runtime/3600:.2f}h",
                "total_requests": self.total_requests,
                "success_rate": f"{success_rate:.1f}%",
                "total_klines": self.total_klines,
                "avg_klines_per_request": f"{self.total_klines/self.success_requests:.1f}" if self.success_requests > 0 else "0"
            }

    def log_stats(self):
        """输出统计"""
        stats = self.get_stats()
        logger.info("=" * 60)
        logger.info("采集统计")
        logger.info("=" * 60)
        logger.info(f"运行时间: {stats['runtime']}")
        logger.info(f"总请求: {stats['total_requests']}, 成功率: {stats['success_rate']}")
        logger.info(f"采集K线数: {stats['total_klines']}, 平均每次: {stats['avg_klines_per_request']}")
        logger.info("=" * 60)

# =====================================================================
# Binance API 交互
# =====================================================================
class BinanceAPI:
    """Binance API封装"""

    def __init__(self, market_type: str = "futures"):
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

            # 筛选USDT交易对并按交易量排序
            usdt_tickers = [
                t for t in tickers
                if t['symbol'].endswith('USDT') and float(t.get('quoteVolume', 0)) > 0
            ]

            # 按24h交易量排序
            usdt_tickers.sort(key=lambda x: float(x.get('quoteVolume', 0)), reverse=True)

            symbols = [t['symbol'] for t in usdt_tickers[:limit]]
            logger.info(f"获取到 {len(symbols)} 个交易对")

            return symbols

        except Exception as e:
            logger.error(f"获取交易对失败: {e}")
            return []

    def get_latest_klines(self, symbol: str, interval: str = "1m", limit: int = 100) -> Optional[pd.DataFrame]:
        """获取最新K线数据"""
        try:
            if self.market_type == "futures":
                endpoint = "/fapi/v1/klines"
            else:
                endpoint = "/api/v3/klines"

            params = {
                'symbol': symbol,
                'interval': interval,
                'limit': limit
            }

            response = self.session.get(
                self.base_url + endpoint,
                params=params,
                timeout=config.api_timeout
            )
            response.raise_for_status()

            klines = response.json()

            if not klines:
                return None

            # 转换为DataFrame
            df = pd.DataFrame(klines, columns=[
                'open_time', 'open', 'high', 'low', 'close', 'volume',
                'close_time', 'quote_volume', 'trades', 'taker_buy_volume',
                'taker_buy_quote_volume', 'ignore'
            ])

            # 数据清洗
            df['open_time'] = pd.to_datetime(df['open_time'], unit='ms')
            df['close_time'] = pd.to_datetime(df['close_time'], unit='ms')

            numeric_cols = ['open', 'high', 'low', 'close', 'volume',
                           'quote_volume', 'taker_buy_volume', 'taker_buy_quote_volume']
            for col in numeric_cols:
                df[col] = pd.to_numeric(df[col], errors='coerce')

            df['trades'] = df['trades'].astype(int)

            # 添加元数据
            df.insert(0, 'symbol', symbol)
            df.insert(1, 'product_type', 'perpetual' if self.market_type == "futures" else 'spot')
            df.insert(2, 'exchange', 'binance')

            df = df.drop('ignore', axis=1)

            return df

        except Exception as e:
            logger.error(f"获取 {symbol} K线失败: {e}")
            return None

# =====================================================================
# 数据管理
# =====================================================================
class DataManager:
    """数据存储管理"""

    def __init__(self, data_file: str):
        self.data_file = data_file
        self.lock = threading.Lock()

    def append_klines(self, df: pd.DataFrame):
        """追加K线数据"""
        if df is None or df.empty:
            return

        try:
            with self.lock:
                if os.path.exists(self.data_file):
                    # 读取现有数据，去重后追加
                    existing_df = pd.read_csv(self.data_file, encoding='utf-8-sig')
                    combined_df = pd.concat([existing_df, df], ignore_index=True)

                    # 去重：基于 symbol 和 open_time
                    combined_df = combined_df.drop_duplicates(
                        subset=['symbol', 'open_time'],
                        keep='last'
                    )

                    # 按时间排序
                    combined_df['open_time'] = pd.to_datetime(combined_df['open_time'])
                    combined_df = combined_df.sort_values(['symbol', 'open_time'])

                    combined_df.to_csv(self.data_file, index=False, encoding='utf-8-sig')
                else:
                    df.to_csv(self.data_file, index=False, encoding='utf-8-sig')

                logger.debug(f"保存 {len(df)} 条K线数据")

        except Exception as e:
            logger.error(f"保存数据失败: {e}")

    def get_file_size(self) -> str:
        """获取文件大小"""
        if os.path.exists(self.data_file):
            size_bytes = os.path.getsize(self.data_file)
            if size_bytes < 1024:
                return f"{size_bytes} B"
            elif size_bytes < 1024 * 1024:
                return f"{size_bytes/1024:.2f} KB"
            elif size_bytes < 1024 * 1024 * 1024:
                return f"{size_bytes/(1024*1024):.2f} MB"
            else:
                return f"{size_bytes/(1024*1024*1024):.2f} GB"
        return "0 B"

# =====================================================================
# 主采集器
# =====================================================================
class RealtimeCollector:
    """实时K线采集器"""

    def __init__(self):
        self.api = BinanceAPI(market_type=config.market_type)
        self.data_manager = DataManager(config.data_file)
        self.monitor = CollectorMonitor()
        self.running = True
        self.symbols = []

        # 注册退出处理
        self._register_exit_handlers()

    def _register_exit_handlers(self):
        """注册优雅退出"""
        def signal_handler(signum, frame):
            logger.info("收到退出信号，正在停止...")
            self.shutdown()

        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        atexit.register(self.shutdown)

    def collect_once(self):
        """执行一次采集"""
        # 更新交易对列表（每次采集都更新，获取最新热门币种）
        self.symbols = self.api.get_top_symbols(limit=config.max_symbols)

        if not self.symbols:
            logger.warning("未获取到交易对")
            return

        logger.info(f"开始采集 {len(self.symbols)} 个交易对的K线数据...")

        success_count = 0
        failed_count = 0
        total_klines = 0

        for i, symbol in enumerate(self.symbols, 1):
            try:
                df = self.api.get_latest_klines(symbol, interval=config.interval, limit=100)

                if df is not None and not df.empty:
                    self.data_manager.append_klines(df)
                    self.monitor.record_success(len(df))
                    success_count += 1
                    total_klines += len(df)
                    logger.info(f"[{i}/{len(self.symbols)}] {symbol}: {len(df)} 条")
                else:
                    self.monitor.record_failure()
                    failed_count += 1
                    logger.warning(f"[{i}/{len(self.symbols)}] {symbol}: 失败")

                # 请求延迟
                time.sleep(config.request_delay)

            except Exception as e:
                self.monitor.record_failure()
                failed_count += 1
                logger.error(f"[{i}/{len(self.symbols)}] {symbol} 异常: {e}")

        logger.info(f"采集完成: 成功 {success_count}, 失败 {failed_count}, 共 {total_klines} 条K线")
        logger.info(f"数据文件大小: {self.data_manager.get_file_size()}")

    def run(self):
        """主运行循环"""
        logger.info("=" * 60)
        logger.info("Binance K线实时采集器启动")
        logger.info("=" * 60)
        logger.info(f"市场类型: {config.market_type}")
        logger.info(f"采集周期: {config.interval}")
        logger.info(f"采集间隔: {config.collection_interval} 秒")
        logger.info(f"交易对数: {config.max_symbols}")
        logger.info(f"数据文件: {config.data_file}")
        logger.info("=" * 60)

        last_stats_time = time.time()

        while self.running:
            start_time = time.time()

            try:
                self.collect_once()
            except Exception as e:
                logger.error(f"采集异常: {e}")

            # 定期输出统计
            if time.time() - last_stats_time >= config.stats_interval:
                self.monitor.log_stats()
                last_stats_time = time.time()

            # 等待下次采集
            elapsed = time.time() - start_time
            sleep_time = max(0, config.collection_interval - elapsed)

            if sleep_time > 0 and self.running:
                logger.info(f"等待 {sleep_time:.0f} 秒后进行下次采集...")
                time.sleep(sleep_time)

    def shutdown(self):
        """停止采集器"""
        if not self.running:
            return

        self.running = False
        logger.info("正在停止采集器...")

        # 输出最终统计
        self.monitor.log_stats()

        logger.info("采集器已停止")

# =====================================================================
# 主入口
# =====================================================================
def main():
    """主函数"""
    # 加载自定义配置
    config_file = "config_realtime.json"
    if os.path.exists(config_file):
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                custom_config = json.load(f)

                # 更新配置
                if 'market_type' in custom_config:
                    config.market_type = custom_config['market_type']
                if 'collection_interval' in custom_config:
                    config.collection_interval = custom_config['collection_interval']
                if 'interval' in custom_config:
                    config.interval = custom_config['interval']
                if 'max_symbols' in custom_config:
                    config.max_symbols = custom_config['max_symbols']
                if 'data_file' in custom_config:
                    config.data_file = custom_config['data_file']

                logger.info(f"已加载自定义配置: {config_file}")
        except Exception as e:
            logger.warning(f"加载配置文件失败: {e}，使用默认配置")

    # 启动采集器
    collector = RealtimeCollector()
    collector.run()

if __name__ == "__main__":
    main()
