#!/usr/bin/env python3
"""
实盘交易实时监控面板
使用Web界面显示策略运行状态、持仓、订单等
"""

import asyncio
import json
from datetime import datetime
from flask import Flask, render_template, jsonify
from flask_socketio import SocketIO
import threading
import aiohttp
from trading.brokers.ccxt import CCXTBroker

app = Flask(__name__)
app.config['SECRET_KEY'] = 'trading_dashboard_secret'
socketio = SocketIO(app, cors_allowed_origins="*")

# 全局状态
dashboard_state = {
    'status': 'initializing',
    'account': {
        'balance': 0,
        'equity': 0,
        'margin_used': 0,
        'margin_available': 0
    },
    'positions': [],
    'orders': [],
    'signals': [],
    'performance': {
        'total_trades': 0,
        'win_rate': 0,
        'pnl': 0,
        'pnl_percent': 0
    },
    'last_update': None,
    'current_price': {},
    'rsi_value': {}
}


class DashboardUpdater:
    """后台更新器"""

    def __init__(self):
        self.broker = None
        self.running = False
        self.config = {
            'apiKey': 'cbfc2800-ca16-4e3a-9b97-f2f83cff7fee',
            'secretKey': '3FCF3A4DC0DC17793C10EF9CB328BEEA',
            'passphrase': 'Lxk398972.'
        }

    async def start(self):
        """启动更新器"""
        print("🚀 启动Dashboard更新器...")

        # 创建session
        connector = aiohttp.TCPConnector(ssl=False)
        session = aiohttp.ClientSession(connector=connector)
        self.config['session'] = session

        # 初始化broker
        self.broker = CCXTBroker('okx', self.config, sandbox=True, use_websocket=True)

        if not await self.broker.connect():
            print("❌ Broker连接失败")
            return

        print("✅ Broker连接成功")
        self.running = True

        # 开始更新循环
        await self.update_loop()

    async def update_loop(self):
        """更新循环"""
        while self.running:
            try:
                # 更新账户信息
                await self.update_account()

                # 更新持仓
                await self.update_positions()

                # 更新价格
                await self.update_prices()

                # 更新时间
                dashboard_state['last_update'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                dashboard_state['status'] = 'running'

                # 推送更新到前端
                socketio.emit('dashboard_update', dashboard_state)

                # 等待5秒
                await asyncio.sleep(5)

            except Exception as e:
                print(f"❌ 更新异常: {e}")
                await asyncio.sleep(10)

    async def update_account(self):
        """更新账户信息"""
        try:
            balance = await self.broker.get_account_balance()
            if balance:
                usdt_free = balance.get('free', {}).get('USDT', 0)
                usdt_total = balance.get('total', {}).get('USDT', 0)

                dashboard_state['account']['balance'] = float(usdt_free)
                dashboard_state['account']['equity'] = float(usdt_total)
        except Exception as e:
            print(f"⚠️ 获取账户信息失败: {e}")

    async def update_positions(self):
        """更新持仓"""
        try:
            positions = await self.broker.get_positions()
            if positions:
                formatted_positions = []
                for pos in positions:
                    formatted_positions.append({
                        'symbol': pos.get('symbol', ''),
                        'side': pos.get('side', ''),
                        'size': float(pos.get('contracts', 0) or pos.get('size', 0)),
                        'entry_price': float(pos.get('entryPrice', 0) or pos.get('averagePrice', 0)),
                        'current_price': float(pos.get('markPrice', 0) or 0),
                        'pnl': float(pos.get('unrealizedPnl', 0)),
                        'pnl_percent': float(pos.get('percentage', 0))
                    })
                dashboard_state['positions'] = formatted_positions
        except Exception as e:
            print(f"⚠️ 获取持仓失败: {e}")

    async def update_prices(self):
        """更新价格"""
        try:
            symbols = ['BTC/USDT:USDT', 'ETH/USDT:USDT']
            for symbol in symbols:
                try:
                    ticker = await self.broker.get_ticker(symbol)
                    if ticker:
                        dashboard_state['current_price'][symbol] = {
                            'price': float(ticker.get('last', 0)),
                            'change': float(ticker.get('percentage', 0))
                        }
                except:
                    pass
        except Exception as e:
            print(f"⚠️ 获取价格失败: {e}")

    async def stop(self):
        """停止更新器"""
        self.running = False
        if self.broker:
            await self.broker.disconnect()


# HTML模板
HTML_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>实盘交易监控</title>
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <script src="https://cdn.socket.io/4.5.4/socket.io.min.js"></script>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: 'Segoe UI', Arial, sans-serif;
            background: #0a0e27;
            color: #e0e0e0;
            padding: 20px;
        }
        .container { max-width: 1400px; margin: 0 auto; }
        .header {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            padding: 20px 30px;
            border-radius: 15px;
            margin-bottom: 20px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        .header h1 { font-size: 28px; font-weight: 600; }
        .status {
            display: inline-block;
            padding: 8px 15px;
            border-radius: 20px;
            font-size: 14px;
            font-weight: 600;
        }
        .status.running { background: #10b981; color: white; }
        .status.stopped { background: #ef4444; color: white; }

        .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 20px; margin-bottom: 20px; }
        .card {
            background: #1a1f3a;
            padding: 25px;
            border-radius: 15px;
            border: 1px solid #2a2f4a;
        }
        .card-title {
            font-size: 16px;
            font-weight: 600;
            color: #a0a0a0;
            margin-bottom: 15px;
            text-transform: uppercase;
            letter-spacing: 1px;
        }
        .metric {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 12px;
        }
        .metric-label { color: #a0a0a0; font-size: 14px; }
        .metric-value {
            font-size: 20px;
            font-weight: 600;
        }
        .metric-value.positive { color: #10b981; }
        .metric-value.negative { color: #ef4444; }

        .positions-table, .orders-table {
            width: 100%;
            border-collapse: collapse;
            margin-top: 10px;
        }
        .positions-table th, .orders-table th {
            text-align: left;
            padding: 12px;
            background: #0a0e27;
            color: #a0a0a0;
            font-size: 13px;
            font-weight: 600;
        }
        .positions-table td, .orders-table td {
            padding: 12px;
            border-top: 1px solid #2a2f4a;
            font-size: 14px;
        }
        .side-long { color: #10b981; font-weight: 600; }
        .side-short { color: #ef4444; font-weight: 600; }

        .price-card {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 15px;
            background: #0a0e27;
            border-radius: 10px;
            margin-bottom: 10px;
        }
        .price-symbol { font-size: 16px; font-weight: 600; }
        .price-value { font-size: 20px; font-weight: 600; }
        .price-change { font-size: 14px; margin-top: 5px; }

        .empty-state {
            text-align: center;
            padding: 40px;
            color: #666;
            font-size: 14px;
        }

        .footer {
            text-align: center;
            margin-top: 30px;
            color: #666;
            font-size: 13px;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🎯 实盘交易监控面板</h1>
            <div>
                <span class="status running" id="status">运行中</span>
                <span style="margin-left: 15px; font-size: 14px;" id="lastUpdate">--</span>
            </div>
        </div>

        <div class="grid">
            <div class="card">
                <div class="card-title">💰 账户余额</div>
                <div class="metric">
                    <span class="metric-label">可用资金</span>
                    <span class="metric-value" id="balance">$0.00</span>
                </div>
                <div class="metric">
                    <span class="metric-label">总权益</span>
                    <span class="metric-value" id="equity">$0.00</span>
                </div>
            </div>

            <div class="card">
                <div class="card-title">📊 交易统计</div>
                <div class="metric">
                    <span class="metric-label">总交易次数</span>
                    <span class="metric-value" id="totalTrades">0</span>
                </div>
                <div class="metric">
                    <span class="metric-label">胜率</span>
                    <span class="metric-value" id="winRate">0%</span>
                </div>
            </div>

            <div class="card">
                <div class="card-title">💹 盈亏统计</div>
                <div class="metric">
                    <span class="metric-label">总盈亏</span>
                    <span class="metric-value" id="pnl">$0.00</span>
                </div>
                <div class="metric">
                    <span class="metric-label">盈亏率</span>
                    <span class="metric-value" id="pnlPercent">0%</span>
                </div>
            </div>
        </div>

        <div class="grid">
            <div class="card">
                <div class="card-title">📈 实时价格</div>
                <div id="prices"></div>
            </div>
        </div>

        <div class="card">
            <div class="card-title">📦 当前持仓</div>
            <div id="positionsContainer"></div>
        </div>

        <div class="card" style="margin-top: 20px;">
            <div class="card-title">📋 最近订单</div>
            <div id="ordersContainer"></div>
        </div>

        <div class="footer">
            OKX模拟盘 | RSI双向交易策略 | 实时更新
        </div>
    </div>

    <script>
        const socket = io();

        socket.on('dashboard_update', function(data) {
            // 更新状态
            document.getElementById('status').textContent = data.status === 'running' ? '运行中' : '已停止';
            document.getElementById('lastUpdate').textContent = data.last_update || '--';

            // 更新账户
            document.getElementById('balance').textContent = '$' + data.account.balance.toFixed(2);
            document.getElementById('equity').textContent = '$' + data.account.equity.toFixed(2);

            // 更新统计
            document.getElementById('totalTrades').textContent = data.performance.total_trades;
            document.getElementById('winRate').textContent = data.performance.win_rate.toFixed(1) + '%';

            // 更新盈亏
            const pnlElem = document.getElementById('pnl');
            const pnl = data.performance.pnl;
            pnlElem.textContent = '$' + pnl.toFixed(2);
            pnlElem.className = 'metric-value ' + (pnl >= 0 ? 'positive' : 'negative');

            const pnlPercentElem = document.getElementById('pnlPercent');
            const pnlPercent = data.performance.pnl_percent;
            pnlPercentElem.textContent = pnlPercent.toFixed(2) + '%';
            pnlPercentElem.className = 'metric-value ' + (pnlPercent >= 0 ? 'positive' : 'negative');

            // 更新价格
            updatePrices(data.current_price);

            // 更新持仓
            updatePositions(data.positions);

            // 更新订单
            updateOrders(data.orders);
        });

        function updatePrices(prices) {
            const container = document.getElementById('prices');
            if (Object.keys(prices).length === 0) {
                container.innerHTML = '<div class="empty-state">暂无价格数据</div>';
                return;
            }

            let html = '';
            for (const [symbol, data] of Object.entries(prices)) {
                const changeClass = data.change >= 0 ? 'positive' : 'negative';
                html += `
                    <div class="price-card">
                        <div>
                            <div class="price-symbol">${symbol.replace(':USDT', '')}</div>
                            <div class="price-change ${changeClass}">${data.change >= 0 ? '+' : ''}${data.change.toFixed(2)}%</div>
                        </div>
                        <div class="price-value">$${data.price.toLocaleString()}</div>
                    </div>
                `;
            }
            container.innerHTML = html;
        }

        function updatePositions(positions) {
            const container = document.getElementById('positionsContainer');
            if (positions.length === 0) {
                container.innerHTML = '<div class="empty-state">暂无持仓</div>';
                return;
            }

            let html = '<table class="positions-table"><thead><tr>';
            html += '<th>交易对</th><th>方向</th><th>数量</th><th>开仓价</th><th>当前价</th><th>盈亏</th>';
            html += '</tr></thead><tbody>';

            positions.forEach(pos => {
                const sideClass = pos.side === 'long' ? 'side-long' : 'side-short';
                const pnlClass = pos.pnl >= 0 ? 'positive' : 'negative';
                html += `<tr>
                    <td>${pos.symbol}</td>
                    <td class="${sideClass}">${pos.side.toUpperCase()}</td>
                    <td>${pos.size}</td>
                    <td>$${pos.entry_price.toFixed(2)}</td>
                    <td>$${pos.current_price > 0 ? pos.current_price.toFixed(2) : '--'}</td>
                    <td class="${pnlClass}">$${pos.pnl.toFixed(2)} (${pos.pnl_percent.toFixed(2)}%)</td>
                </tr>`;
            });

            html += '</tbody></table>';
            container.innerHTML = html;
        }

        function updateOrders(orders) {
            const container = document.getElementById('ordersContainer');
            if (orders.length === 0) {
                container.innerHTML = '<div class="empty-state">暂无订单</div>';
                return;
            }

            let html = '<table class="orders-table"><thead><tr>';
            html += '<th>时间</th><th>交易对</th><th>方向</th><th>数量</th><th>价格</th><th>状态</th>';
            html += '</tr></thead><tbody>';

            orders.slice(0, 10).forEach(order => {
                html += `<tr>
                    <td>${order.time}</td>
                    <td>${order.symbol}</td>
                    <td>${order.side}</td>
                    <td>${order.quantity}</td>
                    <td>$${order.price.toFixed(2)}</td>
                    <td>${order.status}</td>
                </tr>`;
            });

            html += '</tbody></table>';
            container.innerHTML = html;
        }
    </script>
</body>
</html>
'''

@app.route('/')
def index():
    """主页"""
    return HTML_TEMPLATE

@app.route('/dashboard')
def dashboard():
    """监控面板页面"""
    return HTML_TEMPLATE

@app.route('/api/status')
def api_status():
    """API状态"""
    return jsonify(dashboard_state)


def run_updater():
    """在独立线程中运行更新器"""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    updater = DashboardUpdater()
    loop.run_until_complete(updater.start())


if __name__ == '__main__':
    print("=" * 60)
    print("🎯 实盘交易监控面板")
    print("=" * 60)
    print()
    print("📍 访问地址: http://localhost:5000")
    print("📊 自动刷新: 每5秒")
    print()
    print("按 Ctrl+C 停止")
    print("=" * 60)

    # 启动后台更新器
    updater_thread = threading.Thread(target=run_updater, daemon=True)
    updater_thread.start()

    # 启动Web服务器
    socketio.run(app, host='0.0.0.0', port=5000, debug=False, allow_unsafe_werkzeug=True)
