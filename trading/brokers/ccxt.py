#!/usr/bin/env python3
"""
CCXT 券商实现 (CCXT Broker Implementation)

基于 CCXT 库的数字货币交易所接口实现
支持 150+ 数字货币交易所
支持 WebSocket 实时流数据 (ccxtpro功能已免费合并)
"""

import ccxt
import ccxt.pro as ccxtpro
import asyncio
from typing import Dict, List, Optional, Any
from decimal import Decimal
from .base import BaseBroker


class CCXTBroker(BaseBroker):
    """CCXT 券商实现"""

    def __init__(self, exchange_id: str, config: Dict[str, Any], sandbox: bool = True, use_websocket: bool = True):
        """
        初始化 CCXT 券商

        Args:
            exchange_id: 交易所ID (e.g., 'okx', 'binance')
            config: 配置信息 (包含 apiKey, secret, password等)
            sandbox: 是否使用沙盒模式
            use_websocket: 是否使用WebSocket实时数据 (推荐)
        """
        super().__init__(config)

        self.exchange_id = exchange_id
        self.sandbox = sandbox
        self.use_websocket = use_websocket
        self.exchange: Optional[ccxt.Exchange] = None

        # WebSocket流管理
        self._websocket_tasks: Dict[str, asyncio.Task] = {}
        self._is_watching: Dict[str, bool] = {}

        # 实时数据缓存 (WebSocket推送更新)
        self._cached_balance: Optional[Dict] = None
        self._cached_positions: Optional[List[Dict]] = None
        self._cached_tickers: Dict[str, Dict] = {}

        # 回调函数
        self._balance_callbacks: List = []
        self._position_callbacks: List = []
        self._ticker_callbacks: List = []

        # REST API 兼容性 (当use_websocket=False时使用)
        self._last_balance_update: int = 0
        self._last_positions_update: int = 0
        self._cache_ttl: int = 5000  # 5秒缓存

    async def connect(self) -> bool:
        """连接到交易所"""
        try:
            # 创建交易所实例 - 根据是否启用WebSocket选择不同的库
            if self.use_websocket:
                exchange_class = getattr(ccxtpro, self.exchange_id)
                print(f"🔄 [CCXTBroker] 使用 CCXT Pro (WebSocket支持)")
            else:
                exchange_class = getattr(ccxt, self.exchange_id)
                print(f"🔄 [CCXTBroker] 使用 CCXT (REST API)")

            # 配置参数
            ccxt_config = {
                'apiKey': self.config.get('apiKey', ''),
                'secret': self.config.get('secretKey', ''),
                'sandbox': self.sandbox,
                'enableRateLimit': True,
                'timeout': 60000,  # 60秒超时
                'rateLimit': 1000,  # 限制请求频率
            }

            # 处理特殊字段 (如OKX的password)
            if 'passphrase' in self.config:
                ccxt_config['password'] = self.config['passphrase']

            # 传递aiohttp session (用于跳过SSL验证等)
            if 'session' in self.config:
                ccxt_config['session'] = self.config['session']

            # 基本选项配置
            ccxt_config['options'] = {
                'defaultType': 'spot',  # 默认现货交易
                'adjustForTimeDifference': True,  # 自动调整时间差
            }

            self.exchange = exchange_class(ccxt_config)

            # 设置沙盒模式 (必须在其他调用之前)
            if self.sandbox:
                if hasattr(self.exchange, 'set_sandbox_mode'):
                    self.exchange.set_sandbox_mode(True)
                    print(f"✅ [CCXTBroker] 沙盒模式已启用")

            # 在容器/JupyterLab环境中修复OKX的8443端口问题
            import os
            if self.exchange_id == 'okx' and (os.path.exists('/.dockerenv') or 'JUPYTER' in str(os.environ)):
                if hasattr(self.exchange, 'urls'):
                    # 修改WebSocket URL，不使用8443端口
                    if 'api' in self.exchange.urls and 'ws' in self.exchange.urls['api']:
                        self.exchange.urls['api']['ws'] = 'wss://ws.okx.com/ws/v5'
                    if 'test' in self.exchange.urls and 'ws' in self.exchange.urls['test']:
                        self.exchange.urls['test']['ws'] = 'wss://wspap.okx.com/ws/v5'
                    print(f"🔧 [CCXTBroker] 已应用OKX WebSocket补丁（避免8443端口）")

            # WebSocket需要预加载市场
            if self.use_websocket:
                print("🔄 [CCXTBroker] 加载市场信息...")
                await self.exchange.load_markets()
                print(f"✅ [CCXTBroker] 已加载 {len(self.exchange.markets)} 个市场")

            # 测试连接
            await self._test_connection()

            self.connected = True
            print(f"✅ [CCXTBroker] 已连接到 {self.exchange_id.upper()}")
            return True

        except Exception as e:
            print(f"❌ [CCXTBroker] 连接失败: {e}")
            import traceback
            traceback.print_exc()
            self.connected = False
            return False

    async def disconnect(self) -> None:
        """断开连接"""
        # 停止所有WebSocket监听
        await self._stop_all_watching()

        # 关闭交易所连接
        if self.exchange and hasattr(self.exchange, 'close'):
            await self.exchange.close()
            print(f"✅ [CCXTBroker] 已断开 {self.exchange_id.upper()} 连接")

    async def _test_connection(self) -> None:
        """测试连接是否成功"""
        max_retries = 3
        for attempt in range(1, max_retries + 1):
            try:
                print(f"🔄 [CCXTBroker] 连接尝试 {attempt}/{max_retries}")

                # 尝试获取账户余额来验证连接
                balance = await self.exchange.fetch_balance()

                print(f"✅ [CCXTBroker] 连接测试成功")
                return

            except Exception as e:
                print(f"⚠️ [CCXTBroker] 连接尝试 {attempt} 失败: {e}")
                if attempt < max_retries:
                    await asyncio.sleep(2)  # 等待2秒后重试
                else:
                    raise e

    # ==================== 市场数据 ====================

    async def get_ticker(self, symbol: str) -> Optional[Dict]:
        """获取最新价格"""
        try:
            ticker = await self.exchange.fetch_ticker(symbol)
            return ticker
        except Exception as e:
            print(f"❌ [CCXTBroker] 获取 {symbol} 价格失败: {e}")
            return None

    async def get_orderbook(self, symbol: str, limit: int = 10) -> Optional[Dict]:
        """获取订单薄"""
        try:
            orderbook = await self.exchange.fetch_order_book(symbol, limit)
            return orderbook
        except Exception as e:
            print(f"❌ [CCXTBroker] 获取 {symbol} 订单薄失败: {e}")
            return None

    async def get_klines(self, symbol: str, timeframe: str = '1m',
                        limit: int = 100) -> Optional[List]:
        """获取K线数据"""
        try:
            klines = await self.exchange.fetch_ohlcv(symbol, timeframe, limit=limit)
            return klines
        except Exception as e:
            print(f"❌ [CCXTBroker] 获取 {symbol} K线失败: {e}")
            return None

    # ==================== 账户信息 ====================

    async def get_balances(self) -> Optional[Dict]:
        """
        获取所有币种余额（简化版）
        返回格式: {'BTC': 1.0, 'ETH': 2.5, 'USDT': 1000.0}
        """
        try:
            balance = await self.get_account_balance()
            if balance and 'free' in balance:
                # 只返回有余额的币种
                return {ccy: amount for ccy, amount in balance['free'].items() if amount > 0}
            return {}
        except Exception as e:
            print(f"❌ [CCXTBroker] 获取余额失败: {e}")
            return {}

    async def get_account_balance(self) -> Optional[Dict]:
        """获取账户余额"""
        try:
            # 优先使用缓存的WebSocket数据
            if self.use_websocket and self._cached_balance:
                return self._cached_balance

            # 回退到REST API
            balance = await self.exchange.fetch_balance()
            self._cached_balance = balance
            return balance

        except Exception as e:
            print(f"❌ [CCXTBroker] 获取余额失败: {e}")

            # 如果REST也失败，尝试使用缓存
            if self._cached_balance:
                print(f"⚠️ [CCXTBroker] 使用缓存余额")
                return self._cached_balance

            return None

    async def get_positions(self) -> Optional[List[Dict]]:
        """
        获取当前持仓
        - 对于合约/杠杆: 返回真实持仓
        - 对于现货: 返回余额转换的持仓格式
        """
        try:
            positions = []

            # 先尝试获取真实持仓（合约/杠杆）
            try:
                if hasattr(self.exchange, 'fetch_positions'):
                    real_positions = await self.exchange.fetch_positions()
                    if real_positions and len(real_positions) > 0:
                        # 只保留有实际持仓的记录（过滤空持仓）
                        active_positions = [
                            pos for pos in real_positions
                            if pos.get('contracts', 0) != 0 or pos.get('size', 0) != 0
                        ]
                        positions.extend(active_positions)
            except Exception as e:
                # 现货交易没有持仓，这是正常的
                pass

            # 对于OKX，同时获取现货余额作为"持仓"
            if self.exchange_id == 'okx':
                spot_positions = await self.get_spot_positions()
                if spot_positions:
                    positions.extend(spot_positions)

            return positions

        except Exception as e:
            print(f"❌ [CCXTBroker] 获取持仓失败: {e}")
            return []

    async def get_spot_positions(self) -> List[Dict]:
        """获取现货持仓（从余额转换）"""
        try:
            # 获取完整账户信息
            balance = await self.get_account_balance()
            if not balance:
                return []

            positions = []

            # 从info.details中提取详细信息（包含开仓成本等）
            if 'info' in balance and 'data' in balance['info']:
                for account in balance['info']['data']:
                    if 'details' in account:
                        for detail in account['details']:
                            ccy = detail.get('ccy', '')
                            # 跳过稳定币
                            if ccy in ['USDT', 'USDC', 'DAI', 'BUSD']:
                                continue

                            # 获取现货余额
                            # 优先使用spotBal（现货余额），其次是cashBal（币种余额）
                            spot_bal = float(detail.get('spotBal', 0) or 0)
                            if spot_bal <= 0:
                                cash_bal = float(detail.get('cashBal', 0) or 0)
                                if cash_bal > 0:
                                    spot_bal = cash_bal
                                else:
                                    continue

                            symbol = f"{ccy}/USDT"

                            # 获取开仓均价（如果有）
                            avg_price = float(detail.get('accAvgPx', 0) or detail.get('openAvgPx', 0) or 0)

                            # 如果没有均价，获取当前价格
                            if avg_price == 0:
                                try:
                                    ticker = await self.exchange.fetch_ticker(symbol)
                                    avg_price = ticker.get('last', 0)
                                except:
                                    avg_price = 0

                            # 获取未实现盈亏
                            spot_upl = float(detail.get('spotUpl', 0) or 0)
                            spot_upl_ratio = float(detail.get('spotUplRatio', 0) or 0)

                            positions.append({
                                'symbol': symbol,
                                'size': spot_bal,
                                'contracts': spot_bal,
                                'side': 'long',
                                'averagePrice': avg_price,
                                'avg_price': avg_price,
                                'unrealizedPnl': spot_upl,
                                'percentage': spot_upl_ratio,
                                'ccy': ccy,
                                'type': 'spot'  # 标记为现货
                            })

                return positions

            # 回退到简单模式
            if 'free' in balance:
                for currency, amount in balance['free'].items():
                    if currency not in ['USDT', 'USDC', 'DAI', 'BUSD'] and amount > 0:
                        symbol = f"{currency}/USDT"

                        try:
                            ticker = await self.exchange.fetch_ticker(symbol)
                            current_price = ticker.get('last', 0)
                        except:
                            current_price = 0

                        positions.append({
                            'symbol': symbol,
                            'size': amount,
                            'contracts': amount,
                            'side': 'long',
                            'averagePrice': current_price,
                            'avg_price': current_price,
                            'unrealizedPnl': 0,
                            'percentage': 0,
                            'type': 'spot'
                        })

            return positions

        except Exception as e:
            print(f"⚠️ [CCXTBroker] 获取现货持仓失败: {e}")
            return []

    # ==================== 订单管理 ====================

    async def create_order(self, symbol: str, side: str, quantity: float,
                          order_type: str = 'market', price: Optional[float] = None,
                          extra_params: Optional[Dict] = None) -> Optional[Dict]:
        """
        创建订单

        Args:
            symbol: 交易对符号 (如 'BTC/USDT' 或 'BTC/USDT:USDT')
            side: 买卖方向 ('buy' 或 'sell')
            quantity: 数量
            order_type: 订单类型 ('market' 或 'limit')
            price: 限价单价格
            extra_params: 额外参数（用于期货交易等）
                - posSide: 持仓方向 ('long' 或 'short')
                - tdMode: 保证金模式 ('cross' 或 'isolated')
                - reduceOnly: 是否只减仓
        """
        try:
            # 参数验证
            if order_type == 'limit' and price is None:
                raise ValueError("限价单必须提供价格")

            print(f"📤 [CCXTBroker] 创建订单: {symbol} {side} {quantity} ({order_type})")

            # 检查是否为期货订单
            is_futures = ':' in symbol  # 期货符号包含冒号，如 BTC/USDT:USDT

            # 准备订单参数
            params = {}
            if extra_params:
                params.update(extra_params)

            # 对于OKX期货，移除所有可能导致账户模式冲突的参数
            if is_futures and self.exchange_id == 'okx':
                # 移除posSide参数
                if 'posSide' in params:
                    del params['posSide']

                # 移除tdMode参数
                if 'tdMode' in params:
                    del params['tdMode']

                print(f"⚙️ [CCXTBroker] OKX期货订单（自动适配账户模式）")

            # 创建订单
            if order_type == 'market':
                if params:
                    order = await self.exchange.create_order(symbol, 'market', side, quantity, None, params)
                else:
                    order = await self.exchange.create_market_order(symbol, side, quantity)
            else:
                if params:
                    order = await self.exchange.create_order(symbol, 'limit', side, quantity, price, params)
                else:
                    order = await self.exchange.create_limit_order(symbol, side, quantity, price)

            order_id = order.get('id')
            print(f"✅ [CCXTBroker] 订单已创建: {order_id}")

            return order

        except Exception as e:
            print(f"❌ [CCXTBroker] 创建订单失败: {e}")
            return None

    async def cancel_order(self, order_id: str, symbol: str) -> bool:
        """取消订单"""
        try:
            result = await self.exchange.cancel_order(order_id, symbol)
            print(f"✅ [CCXTBroker] 订单已取消: {order_id}")
            return True
        except Exception as e:
            print(f"❌ [CCXTBroker] 取消订单失败: {e}")
            return False

    async def get_order_status(self, order_id: str, symbol: str) -> Optional[Dict]:
        """获取订单状态（带重试机制）"""
        max_retries = 3
        retry_delay = 1.0  # 秒

        for attempt in range(max_retries):
            try:
                order = await self.exchange.fetch_order(order_id, symbol)
                return order
            except Exception as e:
                error_msg = str(e)

                # 如果是"订单不存在"错误，可能是订单还未进入系统
                if "Parameter ordId error" in error_msg or "51000" in error_msg:
                    if attempt < max_retries - 1:
                        # 等待一下再重试
                        import asyncio
                        await asyncio.sleep(retry_delay)
                        continue
                    else:
                        # 最后一次尝试，检查是否已成交
                        try:
                            # 尝试从成交历史中查找
                            closed_orders = await self.exchange.fetch_closed_orders(symbol, limit=10)
                            for order in closed_orders:
                                if order.get('id') == order_id:
                                    print(f"✅ [CCXTBroker] 订单已在历史记录中找到: {order_id}")
                                    return order
                        except:
                            pass

                        print(f"⚠️ [CCXTBroker] 订单状态暂时无法查询: {order_id} (可能已成交或处理中)")
                        return None
                else:
                    # 其他错误，直接返回
                    print(f"❌ [CCXTBroker] 获取订单状态失败: {e}")
                    return None

        return None

    async def get_open_orders(self, symbol: Optional[str] = None) -> List[Dict]:
        """获取活跃订单"""
        try:
            orders = await self.exchange.fetch_open_orders(symbol)
            return orders
        except Exception as e:
            print(f"❌ [CCXTBroker] 获取活跃订单失败: {e}")
            return []

    # ==================== WebSocket 流管理 ====================

    async def start_ticker_stream(self, symbol: str):
        """启动价格流监听"""
        if not self.use_websocket:
            print(f"⚠️  [CCXTBroker] REST模式不支持实时价格流")
            return False

        # 确保市场已加载
        if not self.exchange.markets:
            await self.exchange.load_markets()

        print(f"🔊 [CCXTBroker] 开始监听 {symbol} 价格")
        ticker_key = f"ticker_{symbol}"

        if ticker_key in self._websocket_tasks:
            print(f"⚠️  [CCXTBroker] {symbol} 价格监听已存在")
            return False

        self._is_watching[ticker_key] = True
        self._websocket_tasks[ticker_key] = asyncio.create_task(
            self._watch_ticker_loop(symbol)
        )
        return True

    async def start_balance_stream(self):
        """启动余额监听"""
        if not self.use_websocket:
            print(f"⚠️  [CCXTBroker] REST模式不支持实时余额监听")
            return False

        print(f"🔊 [CCXTBroker] 开始监听余额变化")

        if "balance" in self._websocket_tasks:
            print(f"⚠️  [CCXTBroker] 余额监听已存在")
            return False

        self._is_watching["balance"] = True
        self._websocket_tasks["balance"] = asyncio.create_task(
            self._watch_balance_loop()
        )
        return True

    async def start_positions_stream(self):
        """启动持仓监听"""
        if not self.use_websocket:
            print(f"⚠️  [CCXTBroker] REST模式不支持实时持仓监听")
            return False

        print(f"🔊 [CCXTBroker] 开始监听持仓变化")

        if "positions" in self._websocket_tasks:
            print(f"⚠️  [CCXTBroker] 持仓监听已存在")
            return False

        self._is_watching["positions"] = True
        self._websocket_tasks["positions"] = asyncio.create_task(
            self._watch_positions_loop()
        )
        return True

    async def stop_ticker_stream(self, symbol: str):
        """停止价格流监听"""
        ticker_key = f"ticker_{symbol}"
        self._is_watching[ticker_key] = False

        if ticker_key in self._websocket_tasks:
            task = self._websocket_tasks[ticker_key]
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            del self._websocket_tasks[ticker_key]

        print(f"🔇 [CCXTBroker] 停止监听: {ticker_key}")

    async def _stop_all_watching(self):
        """停止所有WebSocket监听"""
        # 标记所有监听为停止
        for key in self._is_watching:
            self._is_watching[key] = False

        # 取消所有任务
        for key, task in self._websocket_tasks.items():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

        self._websocket_tasks.clear()

    # ==================== WebSocket 内部循环 ====================

    async def _watch_ticker_loop(self, symbol: str):
        """价格监听循环"""
        try:
            while self._is_watching.get(f"ticker_{symbol}", False):
                if hasattr(self.exchange, 'watchTicker'):
                    # 使用CCXT Pro的正确方法名：watchTicker (不是watch_ticker)
                    ticker = await self.exchange.watchTicker(symbol)
                    old_ticker = self._cached_tickers.get(symbol)
                    self._cached_tickers[symbol] = ticker

                    # 调用回调函数
                    for callback in self._ticker_callbacks:
                        try:
                            await callback(symbol, ticker, old_ticker)
                        except Exception as e:
                            print(f"⚠️ [CCXTBroker] 价格回调错误: {e}")

                    print(f"📈 [WebSocket] {symbol} 价格: {ticker.get('last')}")
                else:
                    print(f"⚠️ [CCXTBroker] {self.exchange_id} 不支持 watchTicker")
                    break

        except Exception as e:
            print(f"❌ [CCXTBroker] {symbol} 价格监听异常: {e}")
        finally:
            self._is_watching[f"ticker_{symbol}"] = False

    async def _watch_balance_loop(self):
        """余额监听循环"""
        try:
            while self._is_watching.get("balance", False):
                if hasattr(self.exchange, 'watchBalance'):
                    # 使用CCXT Pro的正确方法名：watchBalance
                    balance = await self.exchange.watchBalance()
                    old_balance = self._cached_balance
                    self._cached_balance = balance

                    # 调用回调函数
                    for callback in self._balance_callbacks:
                        try:
                            await callback(balance, old_balance)
                        except Exception as e:
                            print(f"⚠️ [CCXTBroker] 余额回调错误: {e}")

                    # 提取主要货币余额
                    free_balances = balance.get('free', {})
                    currencies = [k for k, v in free_balances.items() if v > 0]
                    print(f"💰 [WebSocket] 余额更新: {currencies[:3]}")  # 只显示前3个
                else:
                    print(f"⚠️ [CCXTBroker] {self.exchange_id} 不支持 watchBalance")
                    break

        except Exception as e:
            print(f"❌ [CCXTBroker] 余额监听异常: {e}")
        finally:
            self._is_watching["balance"] = False

    async def _watch_positions_loop(self):
        """持仓监听循环"""
        try:
            while self._is_watching.get("positions", False):
                if hasattr(self.exchange, 'watchPositions'):
                    # 使用CCXT Pro的正确方法名：watchPositions
                    positions = await self.exchange.watchPositions()
                    old_positions = self._cached_positions
                    self._cached_positions = positions

                    # 调用回调函数
                    for callback in self._position_callbacks:
                        try:
                            await callback(positions, old_positions)
                        except Exception as e:
                            print(f"⚠️ [CCXTBroker] 持仓回调错误: {e}")

                    print(f"📊 [WebSocket] 持仓更新: {len(positions)} 个")
                else:
                    print(f"⚠️ [CCXTBroker] {self.exchange_id} 不支持 watchPositions")
                    break

        except Exception as e:
            print(f"❌ [CCXTBroker] 持仓监听异常: {e}")
        finally:
            self._is_watching["positions"] = False

    # ==================== 回调函数管理 ====================

    def add_balance_callback(self, callback):
        """添加余额变化回调"""
        self._balance_callbacks.append(callback)

    def add_position_callback(self, callback):
        """添加持仓变化回调"""
        self._position_callbacks.append(callback)

    def add_ticker_callback(self, callback):
        """添加价格变化回调"""
        self._ticker_callbacks.append(callback)

    def remove_balance_callback(self, callback):
        """移除余额变化回调"""
        if callback in self._balance_callbacks:
            self._balance_callbacks.remove(callback)

    def remove_position_callback(self, callback):
        """移除持仓变化回调"""
        if callback in self._position_callbacks:
            self._position_callbacks.remove(callback)

    def remove_ticker_callback(self, callback):
        """移除价格变化回调"""
        if callback in self._ticker_callbacks:
            self._ticker_callbacks.remove(callback)

    # ==================== 基类抽象方法实现 ====================

    def is_connected(self) -> bool:
        """检查是否已连接"""
        return self.connected and self.exchange is not None

    async def get_trading_fees(self, symbol: str) -> Dict:
        """获取交易手续费"""
        try:
            if self.exchange and hasattr(self.exchange, 'fetch_trading_fee'):
                fee = await self.exchange.fetch_trading_fee(symbol)
                return fee
            else:
                # 返回默认费率
                return {
                    'maker': 0.001,  # 0.1%
                    'taker': 0.001,  # 0.1%
                }
        except Exception as e:
            print(f"⚠️ [CCXTBroker] 获取手续费失败，使用默认值: {e}")
            return {'maker': 0.001, 'taker': 0.001}

    async def get_minimum_order_size(self, symbol: str) -> float:
        """获取最小订单数量"""
        try:
            if self.exchange and self.exchange.markets:
                market = self.exchange.markets.get(symbol)
                if market:
                    limits = market.get('limits', {})
                    amount_limits = limits.get('amount', {})
                    min_amount = amount_limits.get('min')
                    if min_amount:
                        return float(min_amount)
            # 默认最小订单
            return 0.001
        except Exception as e:
            print(f"⚠️ [CCXTBroker] 获取最小订单失败，使用默认值: {e}")
            return 0.001