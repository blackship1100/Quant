#!/usr/bin/env python3
"""
CCXT市场数据提供商 - 支持150+交易所的公开市场数据

注意: 此模块只处理公开市场数据，不涉及交易操作
交易功能请使用 trading.brokers.ccxt 模块
"""

from typing import List, Optional, Dict, Any, Union, Callable
import polars as pl
from datetime import datetime, timezone
import time
import asyncio
from ..base import BaseDataProvider


class CCXTProvider(BaseDataProvider):
    """
    CCXT市场数据提供商

    特点：
    - 支持150+交易所统一接口
    - 实时和历史数据获取
    - 只提供公开市场数据
    - 多币种交易对支持
    """

    def __init__(self,
                 exchange_id: str,
                 rate_limit: bool = True,
                 use_websocket: bool = True,
                 config: Dict[str, Any] = None):
        """
        初始化CCXT数据提供商

        Args:
            exchange_id: 交易所ID，如 'binance', 'okx', 'bybit'
            rate_limit: 是否启用速率限制，默认True
            use_websocket: 是否使用WebSocket获取实时数据
            config: 额外配置（如session等）

        注意: 此类只处理公开市场数据，不需要API密钥
        """
        super().__init__(f"CCXT-{exchange_id}")
        self.exchange_id = exchange_id
        self.rate_limit = rate_limit
        self.use_websocket = use_websocket
        self.config = config or {}
        self.exchange = None
        self._markets = None
        self._kline_callbacks = {}  # 存储K线回调函数
        self._kline_tasks = {}  # 存储K线监听任务

    def _connect(self) -> bool:
        """连接CCXT交易所"""
        try:
            if self.use_websocket:
                import ccxt.pro as ccxtpro
                exchange_module = ccxtpro
                print(f"🔄 使用 CCXT Pro (WebSocket支持)")
            else:
                import ccxt
                exchange_module = ccxt
                print(f"🔄 使用 CCXT (REST API)")

            # 检查交易所是否支持
            if self.exchange_id not in exchange_module.exchanges:
                print(f"❌ 不支持的交易所: {self.exchange_id}")
                print(f"支持的交易所: {exchange_module.exchanges[:10]}...")
                return False

            # 获取交易所类
            exchange_class = getattr(exchange_module, self.exchange_id)

            # 配置参数 - 只使用公开数据，无需API密钥
            exchange_config = {
                'rateLimit': self.rate_limit,
                'enableRateLimit': self.rate_limit,
                'timeout': 30000,  # 30秒超时
            }

            # 传递session（如果有）
            if 'session' in self.config:
                exchange_config['session'] = self.config['session']

            # 创建交易所实例
            self.exchange = exchange_class(exchange_config)

            # 在容器/JupyterLab环境中修复OKX的8443端口问题
            import os
            if self.exchange_id == 'okx' and (os.path.exists('/.dockerenv') or 'JUPYTER' in str(os.environ)):
                if hasattr(self.exchange, 'urls'):
                    # 修改WebSocket URL，不使用8443端口
                    if 'api' in self.exchange.urls and 'ws' in self.exchange.urls['api']:
                        self.exchange.urls['api']['ws'] = 'wss://ws.okx.com/ws/v5'
                    if 'test' in self.exchange.urls and 'ws' in self.exchange.urls['test']:
                        self.exchange.urls['test']['ws'] = 'wss://wspap.okx.com/ws/v5'
                    print(f"🔧 已应用OKX WebSocket补丁（避免8443端口）")

            # 测试连接并加载市场
            if self.use_websocket:
                # WebSocket需要异步加载
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    # 如果已在异步环境中
                    asyncio.create_task(self._async_load_markets())
                else:
                    # 同步环境中运行异步代码
                    loop.run_until_complete(self._async_load_markets())
            else:
                self._markets = self.exchange.load_markets()

            print(f"✅ CCXT数据源连接成功: {self.exchange_id}")
            print(f"📈 支持交易对数量: {len(self._markets) if self._markets else '加载中...'})")
            print(f"ℹ️ 仅提供公开市场数据，无交易功能")

            return True

        except ImportError:
            print("❌ 请安装ccxt库: pip install ccxt")
            return False
        except Exception as e:
            print(f"❌ CCXT连接失败: {e}")
            return False

    async def _async_load_markets(self):
        """异步加载市场信息"""
        try:
            self._markets = await self.exchange.load_markets()
            print(f"✅ 市场信息加载完成: {len(self._markets)} 个交易对")
        except Exception as e:
            print(f"⚠️ 市场信息加载失败（后台）: {e}")
            # 不抛出异常，让其在后台静默失败

    def get_data(self,
                symbols: List[str],
                start_time: Optional[Union[str, datetime, int]] = None,
                end_time: Optional[Union[str, datetime, int]] = None,
                resolution: str = "1m",
                timezone_str: str = 'UTC',
                limit: int = 1000,
                **kwargs) -> pl.DataFrame:
        """
        获取OHLCV市场数据

        Args:
            symbols: 交易对列表，如 ['BTC/USDT', 'ETH/USDT']
            start_time: 开始时间
            end_time: 结束时间
            resolution: K线周期，如 '1m', '5m', '1h', '1d'
            timezone_str: 时区（暂时保留兼容性）
            limit: 返回数据条数限制

        Returns:
            标准格式DataFrame: [symbol, timestamp, open, high, low, close, volume]
        """
        if not self.is_connected():
            if not self.connect():
                raise RuntimeError(f"CCXT {self.exchange_id} 未连接")

        # 转换时间参数
        since = self._convert_to_timestamp(start_time) if start_time else None
        until = self._convert_to_timestamp(end_time) if end_time else None

        # 转换分辨率格式
        timeframe = self._convert_resolution(resolution)

        all_data = []

        for symbol in symbols:
            try:
                # 验证交易对
                if symbol not in self._markets:
                    print(f"⚠️ 交易对不存在: {symbol}")
                    continue

                # 获取OHLCV数据
                ohlcv_data = self._fetch_ohlcv_data(symbol, timeframe, since, until, limit)

                if ohlcv_data:
                    # 转换为标准格式
                    for candle in ohlcv_data:
                        all_data.append({
                            'symbol': symbol,
                            'timestamp': int(candle[0]),  # CCXT返回的是毫秒时间戳
                            'open': float(candle[1]),
                            'high': float(candle[2]),
                            'low': float(candle[3]),
                            'close': float(candle[4]),
                            'volume': float(candle[5]) if candle[5] is not None else 0.0
                        })

                    print(f"📊 获取 {symbol} 数据: {len(ohlcv_data)} 条")

            except Exception as e:
                print(f"❌ 获取 {symbol} 数据失败: {e}")
                continue

        # 创建DataFrame
        if all_data:
            df = pl.DataFrame(all_data)
            # 按symbol和timestamp排序
            df = df.sort(['symbol', 'timestamp'])
            return df
        else:
            # 返回空DataFrame但保持正确的结构
            return pl.DataFrame({
                'symbol': [],
                'timestamp': [],
                'open': [],
                'high': [],
                'low': [],
                'close': [],
                'volume': []
            }, schema={
                'symbol': pl.Utf8,
                'timestamp': pl.Int64,
                'open': pl.Float64,
                'high': pl.Float64,
                'low': pl.Float64,
                'close': pl.Float64,
                'volume': pl.Float64
            })

    def get_symbols(self) -> List[str]:
        """获取所有可用的交易对"""
        if not self.is_connected():
            if not self.connect():
                return []

        if self._markets:
            return list(self._markets.keys())
        return []

    def get_popular_symbols(self, base_currency: str = 'USDT', limit: int = 20) -> List[str]:
        """获取热门交易对"""
        symbols = self.get_symbols()
        # 筛选指定基础货币的交易对
        filtered = [s for s in symbols if s.endswith(f'/{base_currency}')]
        return filtered[:limit]

    def get_ticker(self, symbol: str) -> Optional[Dict]:
        """获取实时行情"""
        if not self.is_connected():
            return None

        try:
            ticker = self.exchange.fetch_ticker(symbol)
            return {
                'symbol': symbol,
                'last': ticker.get('last'),
                'bid': ticker.get('bid'),
                'ask': ticker.get('ask'),
                'volume': ticker.get('baseVolume'),
                'timestamp': ticker.get('timestamp')
            }
        except Exception as e:
            print(f"❌ 获取 {symbol} 行情失败: {e}")
            return None

    def validate_symbols(self, symbols: List[str]) -> Dict[str, bool]:
        """验证交易对是否存在"""
        if not self.is_connected():
            return {symbol: False for symbol in symbols}

        return {symbol: symbol in self._markets for symbol in symbols}

    def get_exchange_info(self) -> Dict[str, Any]:
        """获取交易所信息"""
        if not self.is_connected():
            return {}

        try:
            return {
                'id': self.exchange.id,
                'name': self.exchange.name,
                'countries': getattr(self.exchange, 'countries', []),
                'rateLimit': self.exchange.rateLimit,
                'has': self.exchange.has,
                'markets_count': len(self._markets) if self._markets else 0
            }
        except Exception as e:
            print(f"❌ 获取交易所信息失败: {e}")
            return {}

    def _convert_to_timestamp(self, dt_input: Union[str, datetime, int]) -> int:
        """转换时间为毫秒时间戳"""
        if isinstance(dt_input, int):
            return dt_input
        elif isinstance(dt_input, str):
            dt = datetime.fromisoformat(dt_input.replace('Z', '+00:00'))
        else:
            dt = dt_input

        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)

        return int(dt.timestamp() * 1000)

    def _convert_resolution(self, resolution: str) -> str:
        """转换分辨率格式为CCXT支持的格式"""
        # 映射常见的分辨率格式
        resolution_map = {
            '1min': '1m',
            '5min': '5m',
            '15min': '15m',
            '1h': '1h',
            '4h': '4h',
            '1d': '1d',
            '1w': '1w'
        }

        return resolution_map.get(resolution, resolution)

    def _fetch_ohlcv_data(self, symbol: str, timeframe: str,
                         since: Optional[int], until: Optional[int],
                         limit: int) -> List:
        """获取OHLCV数据"""
        try:
            # 检查交易所是否支持该时间周期
            if timeframe not in self.exchange.timeframes:
                available = list(self.exchange.timeframes.keys())
                print(f"⚠️ 不支持的时间周期 {timeframe}，可用: {available}")
                # 尝试使用最相近的时间周期
                timeframe = '1m' if '1m' in available else available[0]
                print(f"📊 使用替代时间周期: {timeframe}")

            # 获取数据
            params = {}
            if until:
                params['until'] = until

            ohlcv = self.exchange.fetch_ohlcv(
                symbol=symbol,
                timeframe=timeframe,
                since=since,
                limit=limit,
                params=params
            )

            return ohlcv

        except Exception as e:
            print(f"❌ 获取 {symbol} OHLCV数据失败: {e}")
            return []

    async def subscribe_kline(self, symbol: str, timeframe: str, callback: Callable) -> None:
        """
        订阅K线数据（WebSocket）

        Args:
            symbol: 交易对，如 'BTC/USDT'
            timeframe: K线周期，如 '1m', '5m', '1h'
            callback: 回调函数，接收K线数据
        """
        if not self.use_websocket:
            print(f"⚠️ WebSocket未启用，无法订阅K线")
            return

        key = f"{symbol}_{timeframe}"
        self._kline_callbacks[key] = callback

        # 创建监听任务
        if key not in self._kline_tasks:
            task = asyncio.create_task(self._watch_kline(symbol, timeframe))
            self._kline_tasks[key] = task
            print(f"📡 已订阅 {symbol} {timeframe} K线")

    async def _watch_kline(self, symbol: str, timeframe: str):
        """监听K线数据"""
        key = f"{symbol}_{timeframe}"

        while key in self._kline_callbacks:
            try:
                # 使用watchOHLCV获取K线
                ohlcv = await self.exchange.watchOHLCV(symbol, timeframe)

                if ohlcv and len(ohlcv) > 0:
                    # 转换为标准格式
                    latest = ohlcv[-1]
                    kline_data = {
                        'symbol': symbol,
                        'timestamp': latest[0],
                        'open': latest[1],
                        'high': latest[2],
                        'low': latest[3],
                        'close': latest[4],
                        'volume': latest[5]
                    }

                    # 调用回调函数
                    callback = self._kline_callbacks.get(key)
                    if callback:
                        await callback(kline_data) if asyncio.iscoroutinefunction(callback) else callback(kline_data)

            except Exception as e:
                print(f"❌ K线监听错误 {symbol} {timeframe}: {e}")
                await asyncio.sleep(1)

    async def unsubscribe_kline(self, symbol: str, timeframe: str):
        """取消订阅K线"""
        key = f"{symbol}_{timeframe}"

        # 移除回调
        if key in self._kline_callbacks:
            del self._kline_callbacks[key]

        # 取消任务
        if key in self._kline_tasks:
            self._kline_tasks[key].cancel()
            del self._kline_tasks[key]
            print(f"📴 已取消订阅 {symbol} {timeframe} K线")

    def disconnect(self) -> None:
        """断开连接"""
        # 取消所有K线订阅
        for task in self._kline_tasks.values():
            task.cancel()
        self._kline_tasks.clear()
        self._kline_callbacks.clear()

        if self.exchange:
            if self.use_websocket and hasattr(self.exchange, 'close'):
                # WebSocket需要异步关闭
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    asyncio.create_task(self.exchange.close())
                else:
                    loop.run_until_complete(self.exchange.close())

            self.exchange = None
            self._markets = None
        super().disconnect()