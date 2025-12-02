#!/usr/bin/env python3
"""
生成静态HTML监控报告
无需服务器，直接在浏览器中查看
"""

import ccxt
from datetime import datetime


def generate_html_report():
    """生成HTML报告"""

    print("🔄 正在获取交易数据...")

    try:
        # 直接使用CCXT连接OKX
        exchange = ccxt.okx({
            'apiKey': 'cbfc2800-ca16-4e3a-9b97-f2f83cff7fee',
            'secret': '3FCF3A4DC0DC17793C10EF9CB328BEEA',
            'password': 'Lxk398972.',
            'enableRateLimit': True,
            'options': {
                'defaultType': 'swap',  # 使用永续合约
                'sandboxMode': True,    # 沙盒模式
            }
        })

        # 设置沙盒URLs
        exchange.set_sandbox_mode(True)

        print("✅ 已连接到OKX模拟盘")

        # 获取数据
        balance = exchange.fetch_balance()
        positions = exchange.fetch_positions()
        ticker_btc = exchange.fetch_ticker('BTC/USDT:USDT')
        ticker_eth = exchange.fetch_ticker('ETH/USDT:USDT')

        # 获取订单历史
        try:
            orders = exchange.fetch_closed_orders('BTC/USDT:USDT', limit=10)
        except:
            orders = []

        usdt_free = balance.get('free', {}).get('USDT', 0)
        usdt_total = balance.get('total', {}).get('USDT', 0)

        # 过滤有效持仓
        active_positions = [p for p in positions if p.get('contracts', 0) > 0 or p.get('contractSize', 0) > 0]

        # 生成HTML
        html = f'''<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>实盘交易监控报告</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Arial, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            padding: 20px;
            min-height: 100vh;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            border-radius: 20px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            overflow: hidden;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            padding: 30px;
            color: white;
            text-align: center;
        }}
        .header h1 {{ font-size: 32px; margin-bottom: 10px; }}
        .header .time {{ font-size: 14px; opacity: 0.9; }}
        .content {{ padding: 30px; }}

        .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 20px; margin-bottom: 30px; }}
        .card {{
            background: #f8f9fa;
            padding: 25px;
            border-radius: 15px;
            border-left: 5px solid #667eea;
        }}
        .card-title {{
            font-size: 14px;
            color: #666;
            text-transform: uppercase;
            letter-spacing: 1px;
            margin-bottom: 15px;
            font-weight: 600;
        }}
        .card-value {{
            font-size: 28px;
            font-weight: 700;
            color: #2d3748;
        }}
        .card-subtitle {{
            font-size: 14px;
            color: #666;
            margin-top: 5px;
        }}

        .section {{
            margin-bottom: 30px;
        }}
        .section-title {{
            font-size: 20px;
            font-weight: 700;
            margin-bottom: 15px;
            color: #2d3748;
            border-bottom: 2px solid #667eea;
            padding-bottom: 10px;
        }}

        table {{
            width: 100%;
            border-collapse: collapse;
            background: white;
            border-radius: 10px;
            overflow: hidden;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }}
        th {{
            background: #667eea;
            color: white;
            padding: 15px;
            text-align: left;
            font-weight: 600;
        }}
        td {{
            padding: 15px;
            border-bottom: 1px solid #e2e8f0;
        }}
        tr:last-child td {{ border-bottom: none; }}
        tr:hover {{ background: #f8f9fa; }}

        .positive {{ color: #10b981; font-weight: 600; }}
        .negative {{ color: #ef4444; font-weight: 600; }}
        .badge {{
            display: inline-block;
            padding: 5px 12px;
            border-radius: 20px;
            font-size: 12px;
            font-weight: 600;
        }}
        .badge-long {{ background: #d1fae5; color: #065f46; }}
        .badge-short {{ background: #fee2e2; color: #991b1b; }}

        .price-box {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 20px;
            border-radius: 15px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 15px;
        }}
        .price-symbol {{ font-size: 18px; font-weight: 600; }}
        .price-value {{ font-size: 32px; font-weight: 700; }}
        .price-change {{ font-size: 16px; margin-top: 5px; }}

        .footer {{
            text-align: center;
            padding: 20px;
            background: #f8f9fa;
            color: #666;
            font-size: 13px;
        }}

        .refresh-btn {{
            position: fixed;
            bottom: 30px;
            right: 30px;
            padding: 15px 30px;
            background: #667eea;
            color: white;
            border: none;
            border-radius: 50px;
            font-size: 16px;
            font-weight: 600;
            cursor: pointer;
            box-shadow: 0 10px 30px rgba(102, 126, 234, 0.4);
            transition: all 0.3s;
        }}
        .refresh-btn:hover {{
            transform: translateY(-3px);
            box-shadow: 0 15px 40px rgba(102, 126, 234, 0.6);
        }}

        @media print {{
            .refresh-btn {{ display: none; }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🎯 实盘交易监控报告</h1>
            <div class="time">生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</div>
        </div>

        <div class="content">
            <!-- 账户概览 -->
            <div class="grid">
                <div class="card">
                    <div class="card-title">💰 可用资金</div>
                    <div class="card-value">${usdt_free:,.2f}</div>
                    <div class="card-subtitle">USDT</div>
                </div>
                <div class="card">
                    <div class="card-title">📊 总权益</div>
                    <div class="card-value">${usdt_total:,.2f}</div>
                    <div class="card-subtitle">USDT</div>
                </div>
                <div class="card">
                    <div class="card-title">📦 持仓数量</div>
                    <div class="card-value">{len(active_positions)}</div>
                    <div class="card-subtitle">个持仓</div>
                </div>
            </div>

            <!-- 实时价格 -->
            <div class="section">
                <div class="section-title">📈 实时价格</div>
                <div class="price-box">
                    <div>
                        <div class="price-symbol">BTC/USDT</div>
                        <div class="price-change">{ticker_btc.get('percentage', 0):+.2f}% (24h)</div>
                    </div>
                    <div class="price-value">${ticker_btc['last']:,.2f}</div>
                </div>
                <div class="price-box" style="background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);">
                    <div>
                        <div class="price-symbol">ETH/USDT</div>
                        <div class="price-change">{ticker_eth.get('percentage', 0):+.2f}% (24h)</div>
                    </div>
                    <div class="price-value">${ticker_eth['last']:,.2f}</div>
                </div>
            </div>

            <!-- 当前持仓 -->
            <div class="section">
                <div class="section-title">📦 当前持仓</div>
'''

        if active_positions:
            html += '''<table>
                    <thead>
                        <tr>
                            <th>交易对</th>
                            <th>方向</th>
                            <th>数量</th>
                            <th>开仓价</th>
                            <th>盈亏</th>
                        </tr>
                    </thead>
                    <tbody>'''

            for pos in active_positions:
                symbol = pos.get('symbol', '')
                side = pos.get('side', '')
                size = pos.get('contracts', 0) or pos.get('contractSize', 0)
                entry_price = pos.get('entryPrice', 0) or pos.get('averagePrice', 0)
                pnl = pos.get('unrealizedPnl', 0)
                pnl_percent = pos.get('percentage', 0)

                badge_class = 'badge-long' if side == 'long' else 'badge-short'
                pnl_class = 'positive' if pnl >= 0 else 'negative'

                html += f'''<tr>
                            <td><strong>{symbol}</strong></td>
                            <td><span class="badge {badge_class}">{side.upper()}</span></td>
                            <td>{size}</td>
                            <td>${entry_price:,.2f}</td>
                            <td class="{pnl_class}">${pnl:.2f} ({pnl_percent:+.2f}%)</td>
                        </tr>'''

            html += '</tbody></table>'
        else:
            html += '<p style="text-align:center; color:#666; padding:40px;">暂无持仓</p>'

        html += '</div>'

        # 最近订单
        html += '''
            <div class="section">
                <div class="section-title">📋 最近订单</div>
'''

        if orders:
            html += '''<table>
                    <thead>
                        <tr>
                            <th>时间</th>
                            <th>交易对</th>
                            <th>方向</th>
                            <th>数量</th>
                            <th>价格</th>
                            <th>状态</th>
                        </tr>
                    </thead>
                    <tbody>'''

            for order in orders[:10]:
                order_time = datetime.fromtimestamp(order['timestamp'] / 1000).strftime('%H:%M:%S')
                symbol = order['symbol']
                side = order['side']
                amount = order['amount']
                price = order.get('average', 0) or order.get('price', 0)
                status = order['status']

                side_emoji = '🟢' if side == 'buy' else '🔴'

                html += f'''<tr>
                            <td>{order_time}</td>
                            <td>{symbol}</td>
                            <td>{side_emoji} {side.upper()}</td>
                            <td>{amount}</td>
                            <td>${price:,.2f}</td>
                            <td>{status}</td>
                        </tr>'''

            html += '</tbody></table>'
        else:
            html += '<p style="text-align:center; color:#666; padding:40px;">暂无订单</p>'

        html += '''
            </div>

            <!-- 策略信息 -->
            <div class="section">
                <div class="section-title">⚙️ 策略配置</div>
                <div style="background:#f8f9fa; padding:20px; border-radius:10px;">
                    <p><strong>策略名称:</strong> RSI双向交易策略</p>
                    <p><strong>市场类型:</strong> 期货（永续合约）</p>
                    <p><strong>杠杆倍数:</strong> 5x</p>
                    <p><strong>交易时间:</strong> 24/7</p>
                    <p><strong>RSI周期:</strong> 14</p>
                    <p><strong>超买阈值:</strong> ≥ 70</p>
                    <p><strong>超卖阈值:</strong> ≤ 30</p>
                    <p><strong>K线周期:</strong> 1分钟</p>
                </div>
            </div>
        </div>

        <div class="footer">
            OKX模拟盘 | 报告自动生成 | 点击右下角按钮刷新数据
        </div>
    </div>

    <button class="refresh-btn" onclick="location.reload()">🔄 刷新数据</button>

    <script>
        // 自动刷新（可选）
        // setInterval(() => location.reload(), 60000); // 每分钟刷新
    </script>
</body>
</html>
'''

        # 保存文件
        output_file = '/home/jovyan/work/lxk/quant/trading_report.html'
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(html)

        print(f"✅ 报告已生成: {output_file}")
        print(f"📊 持仓数量: {len(active_positions)}")
        print(f"📋 订单数量: {len(orders)}")
        print(f"💰 账户余额: ${usdt_free:,.2f} USDT")
        print()
        print("📖 使用方法:")
        print("   1. 在JupyterHub文件浏览器中找到 'trading_report.html'")
        print("   2. 右键点击文件 → Open")
        print("   3. 或者直接双击打开")
        print()
        print("🔄 更新报告:")
        print("   再次运行本脚本即可生成最新数据")

    except Exception as e:
        print(f"❌ 生成失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    generate_html_report()
