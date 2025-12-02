#!/usr/bin/env python3
"""
增强版HTML报告生成器 - 集成演示图表功能
包含时区配置、K线图表、RSI指标、资产收益曲线对比
"""

import json
import math
from typing import Dict, Any
from datetime import datetime
import os


def generate_enhanced_html_report(data: Dict[str, Any], output_path: str) -> None:
    """
    生成增强版HTML报告，包含演示图表的所有功能
    """


    # 处理NaN值
    def handle_nan(obj):
        if isinstance(obj, float) and math.isnan(obj):
            return None
        return obj

    # 确保输出目录存在
    output_dir = os.path.dirname(output_path)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    # 增强版HTML模板
    html_template = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>📊 量化交易报告</title>

    <!-- LightweightCharts库 -->
    <script src="https://unpkg.com/lightweight-charts@4.1.3/dist/lightweight-charts.standalone.production.js"
            onerror="loadBackupChart()"
            onload="chartLibLoaded = true"></script>

    <script>
        var chartLibLoaded = false;

        function loadBackupChart() {{
            console.log('⚠️ 主CDN失败，尝试备用CDN...');
            var script = document.createElement('script');
            script.src = 'https://cdn.jsdelivr.net/npm/lightweight-charts@4.1.3/dist/lightweight-charts.standalone.production.js';
            script.onerror = function() {{
                console.error('❌ 所有CDN都失败，图表库无法加载');
                document.body.innerHTML = '<div style="padding:50px;text-align:center;color:red;"><h2>❌ 图表库加载失败</h2><p>请检查网络连接或稍后重试</p></div>';
            }};
            script.onload = function() {{
                chartLibLoaded = true;
                console.log('✅ 备用CDN加载成功');
            }};
            document.head.appendChild(script);
        }}
    </script>

    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            margin: 0;
            padding: 20px;
            background-color: #f5f5f5;
        }}

        .header {{
            text-align: center;
            margin-bottom: 30px;
        }}

        .header h1 {{
            color: #333;
            margin-bottom: 10px;
        }}

        .timezone-selector {{
            display: flex;
            justify-content: center;
            gap: 10px;
            margin-bottom: 20px;
            flex-wrap: wrap;
        }}

        .timezone-option {{
            padding: 8px 16px;
            border: 1px solid #ddd;
            border-radius: 6px;
            background: white;
            cursor: pointer;
            transition: all 0.3s ease;
            font-size: 14px;
        }}

        .timezone-option:hover {{
            background: #f0f0f0;
        }}

        .timezone-option.active {{
            background: #3498db;
            color: white;
            border-color: #3498db;
        }}

        .chart-section {{
            background: white;
            border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
            margin-bottom: 30px;
            overflow: hidden;
        }}

        .chart-title {{
            padding: 20px;
            border-bottom: 1px solid #eee;
            font-size: 18px;
            font-weight: 600;
            color: #333;
        }}

        .chart-container {{
            position: relative;
            padding: 0;
            min-height: 400px;
        }}

        .rsi-container {{
            position: relative;
            padding: 0;
            min-height: 200px;
            border-top: 1px solid #eee;
        }}

        .chart-tooltip {{
            position: absolute;
            background: rgba(0, 0, 0, 0.8);
            color: white;
            padding: 8px 12px;
            border-radius: 4px;
            font-size: 12px;
            pointer-events: none;
            z-index: 1000;
        }}

        .controls {{
            padding: 20px;
            border-bottom: 1px solid #eee;
            display: flex;
            gap: 15px;
            align-items: center;
            flex-wrap: wrap;
        }}

        .control-group {{
            display: flex;
            align-items: center;
            gap: 8px;
        }}

        .control-group label {{
            font-weight: 500;
            color: #555;
        }}

        .control-group select, .control-group input {{
            padding: 6px 10px;
            border: 1px solid #ddd;
            border-radius: 4px;
            font-size: 14px;
        }}

        .error {{
            padding: 20px;
            text-align: center;
            color: #e74c3c;
            font-size: 16px;
        }}

        .legend {{
            padding: 20px;
            border-bottom: 1px solid #eee;
            display: flex;
            gap: 20px;
            flex-wrap: wrap;
        }}

        .legend-item {{
            display: flex;
            align-items: center;
            gap: 8px;
            font-size: 14px;
        }}

        .legend-color {{
            width: 16px;
            height: 16px;
            border-radius: 2px;
        }}

        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 15px;
            margin: 20px;
        }}

        .stat-item {{
            background: #f8f9fa;
            padding: 15px;
            border-radius: 8px;
            text-align: center;
            border: 1px solid #dee2e6;
        }}

        .stat-value {{
            font-size: 1.5em;
            font-weight: bold;
            margin-bottom: 5px;
        }}

        .stat-label {{
            color: #666;
            font-size: 12px;
        }}

        .positive {{ color: #27ae60; }}
        .negative {{ color: #e74c3c; }}
        .neutral {{ color: #3498db; }}

        .trades-table {{
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
            background: white;
            border-radius: 8px;
            overflow: hidden;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }}

        .trades-table th,
        .trades-table td {{
            padding: 12px 15px;
            text-align: left;
            border-bottom: 1px solid #eee;
        }}

        .trades-table th {{
            background: #f8f9fa;
            font-weight: 600;
            color: #2c3e50;
        }}

        .trades-table tbody tr:hover {{
            background: #f8f9fa;
        }}

        .buy-row {{
            border-left: 3px solid #27ae60;
        }}

        .sell-row {{
            border-left: 3px solid #e74c3c;
        }}

        .amount-positive {{
            color: #27ae60;
            font-weight: 600;
        }}

        .amount-negative {{
            color: #e74c3c;
            font-weight: 600;
        }}

        @media (max-width: 768px) {{
            body {{
                padding: 10px;
            }}

            .controls {{
                flex-direction: column;
                align-items: flex-start;
            }}

            .timezone-selector {{
                gap: 5px;
            }}

            .timezone-option {{
                padding: 6px 12px;
                font-size: 12px;
            }}
        }}
    </style>
</head>
<body>
    <div class="header">
        <h1>📊 量化交易图表演示</h1>
        <p>K线图表 + 买入信号 + RSI指标 + 时区配置</p>
    </div>

    <!-- 时区选择器 -->
    <div class="timezone-selector">
        <div class="timezone-option active" data-timezone="Asia/Shanghai">🇨🇳 上海时间</div>
        <div class="timezone-option" data-timezone="America/New_York">🇺🇸 纽约时间</div>
        <div class="timezone-option" data-timezone="Europe/London">🇬🇧 伦敦时间</div>
        <div class="timezone-option" data-timezone="Asia/Tokyo">🇯🇵 东京时间</div>
        <div class="timezone-option" data-timezone="UTC">🌍 UTC时间</div>
    </div>

    <!-- 组合权益曲线 - 第一张图表 -->
    <div class="chart-section">
        <div class="chart-title">📈 组合权益曲线</div>
        <div id="equity-chart" class="chart-container"></div>
        <div id="equity-stats" class="stats-grid"></div>
    </div>

    <!-- 资产收益曲线 -->
    <div class="chart-section">
        <div class="chart-title">💰 资产收益曲线对比</div>
        <div class="legend">
            <div class="legend-item">
                <div class="legend-color" style="background-color: #3498db;"></div>
                <span>投资组合</span>
            </div>
            <div class="legend-item">
                <div class="legend-color" style="background-color: #e74c3c;"></div>
                <span>基准收益</span>
            </div>
        </div>
        <div id="returns-chart" class="chart-container"></div>
        <div id="returns-stats" class="stats-grid"></div>
    </div>

    <!-- 主K线图表 -->
    <div class="chart-section">
        <div class="chart-title">📈 K线图表与交易信号</div>
        <div class="controls">
            <div class="control-group">
                <label for="symbol-select">标的选择:</label>
                <select id="symbol-select">
                    <!-- 选项将由JavaScript动态生成 -->
                </select>
            </div>
            <div class="control-group">
                <label>
                    <input type="checkbox" id="show-volume" checked> 显示成交量
                </label>
            </div>
            <div class="control-group">
                <label>
                    <input type="checkbox" id="show-trades" checked> 显示交易信号
                </label>
            </div>
        </div>
        <div id="price-chart" class="chart-container"></div>
        <div id="rsi-chart" class="rsi-container"></div>
    </div>


    <!-- 因子分析 -->
    <div id="factor-sections"></div>

    <!-- 交易记录 -->
    <div class="chart-section">
        <div class="chart-title">📋 交易记录</div>
        <div id="trade-summary" class="stats-grid"></div>
        <div id="trade-tables"></div>
    </div>

    <script>
        // 嵌入的报告数据
        const REPORT_DATA = {json.dumps(data, ensure_ascii=False, default=handle_nan, indent=2)};

        // 全局变量
        let currentTimezone = 'Asia/Shanghai';
        let chartInstances = [];
        let currentSymbol = null;  // 将由populateSymbolSelect动态设置

        console.log('📊 报告数据已加载:', REPORT_DATA);

        // 时区转换函数
        function convertTimestamp(timestamp, fromTz, toTz) {{
            const timezoneOffsets = {{
                'UTC': 0,
                'Asia/Shanghai': 8,
                'America/New_York': -5,
                'Europe/London': 0,
                'Asia/Tokyo': 9
            }};
            const fromOffset = timezoneOffsets[fromTz] || 0;
            const toOffset = timezoneOffsets[toTz] || 0;
            return timestamp + (toOffset - fromOffset) * 3600;
        }}

        // 从真实数据源构建完整的数据集
        function buildRealDataSet() {{
            // 优先使用真实的K线数据
            const realKlineData = REPORT_DATA.kline_data;
            if (realKlineData && Object.keys(realKlineData).length > 0) {{
                console.log('📊 使用真实K线数据，股票数量:', Object.keys(realKlineData).length);
                // 转换K线数据格式
                const data = {{}};
                for (const [symbol, klineList] of Object.entries(realKlineData)) {{
                    if (Array.isArray(klineList) && klineList.length > 0) {{
                        // K线数据已经是[{{time, open, high, low, close, volume}}]格式
                        const timestamps = [];
                        const originalTimestamps = []; // 保存原始时间戳用于RSI匹配
                        const open = [];
                        const high = [];
                        const low = [];
                        const close = [];
                        const volumes = [];

                        klineList.forEach(candle => {{
                            // 时间戳转换（K线数据中time已经是秒级时间戳）
                            originalTimestamps.push(candle.time); // 保存原始时间戳
                            timestamps.push(convertTimestamp(candle.time, 'UTC', currentTimezone));
                            open.push(candle.open);
                            high.push(candle.high);
                            low.push(candle.low);
                            close.push(candle.close);
                            volumes.push(candle.volume || 0);
                        }});

                        data[symbol] = {{
                            timestamps,
                            originalTimestamps, // 保存原始时间戳
                            open,
                            high,
                            low,
                            close,
                            volumes,
                            rsi: [] // RSI数据稍后添加
                        }};
                    }}
                }}

                // 添加RSI数据
                const rsiData = REPORT_DATA.factors?.rsi?.aggregated;
                console.log('📈 RSI数据状态:', {{
                    hasRsiData: !!rsiData,
                    hasSymbolData: !!(rsiData && rsiData.by_symbol),
                    symbols: rsiData?.by_symbol ? Object.keys(rsiData.by_symbol) : []
                }});

                if (rsiData) {{
                    if (rsiData.by_symbol) {{
                        // 使用按股票分组的RSI数据
                        for (const [symbol, symbolData] of Object.entries(rsiData.by_symbol)) {{
                            if (data[symbol] && symbolData.timestamps && symbolData.factor_values) {{
                                // 为每个K线时间点找到对应的RSI值
                                const rsiMap = new Map();
                                for (let i = 0; i < symbolData.timestamps.length; i++) {{
                                    rsiMap.set(symbolData.timestamps[i], symbolData.factor_values[i]);
                                }}

                                // 为每个K线时间戳寻找最接近的RSI值
                                const originalKlineTimestamps = data[symbol].originalTimestamps;
                                data[symbol].rsi = [];

                                // 调试：检查时间戳范围
                                const klineMinTs = Math.min(...originalKlineTimestamps);
                                const klineMaxTs = Math.max(...originalKlineTimestamps);
                                const rsiTimestamps = Array.from(rsiMap.keys());
                                const rsiMinTs = rsiTimestamps.length > 0 ? Math.min(...rsiTimestamps) : 0;
                                const rsiMaxTs = rsiTimestamps.length > 0 ? Math.max(...rsiTimestamps) : 0;

                                console.log(`📊 RSI数据匹配 - ${{symbol}}:`, {{
                                    klineCount: originalKlineTimestamps.length,
                                    klineRange: `${{new Date(klineMinTs * 1000).toISOString()}} ~ ${{new Date(klineMaxTs * 1000).toISOString()}}`,
                                    rsiCount: rsiMap.size,
                                    rsiRange: rsiTimestamps.length > 0 ?
                                        `${{new Date(rsiMinTs * 1000).toISOString()}} ~ ${{new Date(rsiMaxTs * 1000).toISOString()}}` : 'empty',
                                    timeDiff: rsiTimestamps.length > 0 ? `K线起始-RSI起始: ${{klineMinTs - rsiMinTs}}秒` : 'N/A',
                                    overlap: rsiTimestamps.length > 0 ?
                                        `重叠范围: ${{Math.max(klineMinTs, rsiMinTs)}} ~ ${{Math.min(klineMaxTs, rsiMaxTs)}}` : 'N/A'
                                }});

                                // 统计匹配情况
                                let exactMatches = 0;
                                let noDataCount = 0;

                                for (let i = 0; i < originalKlineTimestamps.length; i++) {{
                                    const originalKlineTs = originalKlineTimestamps[i];

                                    // 只使用精确匹配的RSI值
                                    let rsiValue = rsiMap.get(originalKlineTs);

                                    if (rsiValue !== undefined) {{
                                        exactMatches++;
                                    }} else {{
                                        // 没有精确匹配的数据，使用null表示无数据
                                        rsiValue = null;
                                        noDataCount++;
                                    }}

                                    data[symbol].rsi.push(rsiValue);
                                }}

                                console.log(`✅ RSI匹配完成 - ${{symbol}}:`, {{
                                    total: originalKlineTimestamps.length,
                                    exactMatches,
                                    noDataCount,
                                    matchRate: `${{(exactMatches / originalKlineTimestamps.length * 100).toFixed(1)}}%`
                                }});

                                // 调试：检查数据的时间间隔
                                if (data[symbol].timestamps.length > 1) {{
                                    const interval = data[symbol].timestamps[1] - data[symbol].timestamps[0];
                                    console.log(`⏰ ${{symbol}} K线时间间隔: ${{interval}}秒 (${{interval/60}}分钟)`);
                                }}
                            }}
                        }}
                    }} else if (rsiData.timestamps && rsiData.factor_values) {{
                        // 降级：使用聚合的RSI数据（所有股票共享）
                        const rsiMap = new Map();
                        for (let i = 0; i < rsiData.timestamps.length; i++) {{
                            rsiMap.set(rsiData.timestamps[i], rsiData.factor_values[i]);
                        }}

                        // 为所有股票应用相同的RSI数据
                        for (const symbol in data) {{
                            data[symbol].rsi = data[symbol].timestamps.map(klineTs => {{
                                const rsiValue = rsiMap.get(klineTs);
                                if (rsiValue !== undefined) {{
                                    return rsiValue;
                                }}

                                // 如果没有精确匹配，找最接近的
                                let closestTs = null;
                                let minDiff = Infinity;
                                for (const [ts, ] of rsiMap) {{
                                    const diff = Math.abs(ts - klineTs);
                                    if (diff < minDiff) {{
                                        minDiff = diff;
                                        closestTs = ts;
                                    }}
                                }}

                                return closestTs ? rsiMap.get(closestTs) : 50;
                            }});
                        }}
                    }}
                }} else {{
                    // 如果没有RSI数据，使用默认值
                    for (const symbol in data) {{
                        data[symbol].rsi = new Array(data[symbol].timestamps.length).fill(50);
                    }}
                }}

                return data;
            }}

            // 降级到使用权益曲线数据模拟K线
            console.warn('⚠️ 没有真实K线数据，使用模拟数据');
            const equityData = REPORT_DATA.performance?.equity_curve;
            if (!equityData || !equityData.timestamps || !equityData.values) {{
                console.warn('⚠️ 没有权益曲线数据，无法构建K线图');
                return null;
            }}

            // 获取真实的RSI数据
            const rsiData = REPORT_DATA.factors?.rsi?.aggregated;
            const smaData = REPORT_DATA.factors?.sma?.aggregated;

            // 使用权益曲线的时间戳作为主时间轴
            const timestamps = equityData.timestamps.map(ts => convertTimestamp(ts, 'UTC', currentTimezone));
            const portfolioValues = equityData.values;

            // 创建RSI值映射 - 支持按股票分组的数据
            const rsiMaps = {{}}; // 按股票分组的RSI映射
            if (rsiData && rsiData.by_symbol) {{
                // 使用按股票分组的RSI数据
                for (const [symbol, symbolData] of Object.entries(rsiData.by_symbol)) {{
                    rsiMaps[symbol] = new Map();
                    if (symbolData.timestamps && symbolData.factor_values) {{
                        for (let i = 0; i < symbolData.timestamps.length; i++) {{
                            rsiMaps[symbol].set(symbolData.timestamps[i], symbolData.factor_values[i]);
                        }}
                    }}
                }}
            }} else if (rsiData && rsiData.timestamps && rsiData.factor_values) {{
                // 降级：如果没有按股票分组的数据，使用聚合数据给所有股票
                const globalRsiMap = new Map();
                for (let i = 0; i < rsiData.timestamps.length; i++) {{
                    globalRsiMap.set(rsiData.timestamps[i], rsiData.factor_values[i]);
                }}
                // 为每个股票创建相同的映射
                const symbols = ['00001.HK', '00002.HK', '00003.HK'];
                symbols.forEach(symbol => {{
                    rsiMaps[symbol] = globalRsiMap;
                }});
            }}

            // 创建SMA值映射
            const smaMap = new Map();
            if (smaData && smaData.timestamps && smaData.factor_values) {{
                for (let i = 0; i < smaData.timestamps.length; i++) {{
                    smaMap.set(smaData.timestamps[i], smaData.factor_values[i]);
                }}
            }}

            // 为每个股票构建数据（基于权益曲线变化模拟价格走势）
            const symbols = ['00001.HK', '00002.HK', '00003.HK'];
            const data = {{}};

            symbols.forEach((symbol, symbolIndex) => {{
                const symbolTimestamps = [];
                const open = [];
                const high = [];
                const low = [];
                const close = [];
                const volumes = [];
                const rsi = [];

                // 基础价格
                const basePrice = 40 + symbolIndex * 10;
                let currentPrice = basePrice;

                for (let i = 0; i < timestamps.length; i++) {{
                    const originalTs = equityData.timestamps[i]; // 原始时间戳用于查找因子值

                    // 基于权益曲线变化计算价格变化
                    let priceChange = 0;
                    if (i > 0) {{
                        const portfolioChange = (portfolioValues[i] - portfolioValues[i-1]) / portfolioValues[i-1];
                        priceChange = portfolioChange * (0.5 + symbolIndex * 0.3); // 不同股票不同相关性
                    }}

                    const openPrice = currentPrice;
                    const closePrice = Math.max(0.1, openPrice * (1 + priceChange));
                    const highPrice = Math.max(openPrice, closePrice) * (1 + Math.random() * 0.02);
                    const lowPrice = Math.min(openPrice, closePrice) * (1 - Math.random() * 0.02);
                    const volume = Math.floor(Math.random() * 50000 + 10000);

                    // 获取真实的RSI值 - 使用该股票的专属RSI数据
                    let rsiValue = 50; // 默认值
                    const symbolRsiMap = rsiMaps[symbol];
                    if (symbolRsiMap && symbolRsiMap.size > 0) {{
                        const closestRsiTs = findClosestTimestamp(originalTs, Array.from(symbolRsiMap.keys()));
                        if (closestRsiTs !== null) {{
                            rsiValue = symbolRsiMap.get(closestRsiTs) || 50;

                        }}
                    }}

                    symbolTimestamps.push(timestamps[i]);
                    open.push(openPrice);
                    high.push(highPrice);
                    low.push(Math.max(0.1, lowPrice));
                    close.push(closePrice);
                    volumes.push(volume);
                    rsi.push(Math.max(0, Math.min(100, rsiValue)));

                    currentPrice = closePrice;
                }}

                data[symbol] = {{
                    timestamps: symbolTimestamps,
                    open,
                    high,
                    low,
                    close,
                    volumes,
                    rsi
                }};
            }});

            return data;
        }}

        // 查找最接近的时间戳
        function findClosestTimestamp(target, timestamps) {{
            if (!timestamps.length) return null;

            let closest = timestamps[0];
            let minDiff = Math.abs(target - closest);

            for (let ts of timestamps) {{
                const diff = Math.abs(target - ts);
                if (diff < minDiff) {{
                    minDiff = diff;
                    closest = ts;
                }}
            }}

            return closest;
        }}

        // 获取真实交易数据
        function getRealTradeData() {{
            const buySignals = REPORT_DATA.trades?.buy_points || [];
            const sellSignals = REPORT_DATA.trades?.sell_points || [];
            const klineData = buildRealDataSet();

            return {{ buySignals, sellSignals, klineData }};
        }}

        // 创建收益率图表
        function createReturnsChart() {{
            const container = document.getElementById('returns-chart');
            if (!container) return;

            container.innerHTML = '';

            const chart = LightweightCharts.createChart(container, {{
                width: container.offsetWidth,
                height: 400,
                layout: {{
                    background: {{ type: 'solid', color: 'white' }},
                    textColor: 'black',
                }},
                grid: {{
                    vertLines: {{ color: '#f0f0f0' }},
                    horzLines: {{ color: '#f0f0f0' }},
                }},
                timeScale: {{
                    borderColor: '#cccccc',
                    timeVisible: true,
                    secondsVisible: false,
                    tickMarkFormatter: (time, tickMarkType, locale) => {{
                        const date = new Date(time * 1000);
                        const hours = String(date.getHours()).padStart(2, '0');
                        const minutes = String(date.getMinutes()).padStart(2, '0');
                        const month = String(date.getMonth() + 1).padStart(2, '0');
                        const day = String(date.getDate()).padStart(2, '0');

                        // TickMarkType: 0=Year, 1=Month, 2=DayOfMonth, 3=Hour, 4=Minute
                        switch(tickMarkType) {{
                            case 0: // Year - 显示月-日
                                return `${{month}}/${{day}}`;
                            case 1: // Month - 显示月-日
                                return `${{month}}/${{day}}`;
                            case 2: // Day - 显示时:分
                                return `${{hours}}:${{minutes}}`;
                            default: // Hour/Minute - 显示时:分
                                return `${{hours}}:${{minutes}}`;
                        }}
                    }}
                }},
                rightPriceScale: {{
                    borderColor: '#cccccc',
                }},
                crosshair: {{
                    mode: 0,
                    vertLine: {{
                        width: 1,
                        color: '#758696',
                        style: 1,
                    }},
                    horzLine: {{
                        width: 1,
                        color: '#758696',
                        style: 1,
                    }},
                }},
            }});

            // 如果有实际数据，使用实际数据
            const returnsData = REPORT_DATA.performance?.strategy_returns;
            if (returnsData?.timestamps && returnsData?.cumulative_returns) {{
                const strategyData = [];
                for (let i = 0; i < returnsData.timestamps.length; i++) {{
                    if (returnsData.cumulative_returns[i] != null) {{
                        let timestamp = returnsData.timestamps[i];
                        let time = timestamp > 1e10 ? Math.floor(timestamp / 1000) : Math.floor(timestamp);
                        time = convertTimestamp(time, 'UTC', currentTimezone);

                        if (time > 1577836800 && time < 1893456000) {{
                            strategyData.push({{
                                time: time,
                                value: returnsData.cumulative_returns[i] * 100
                            }});
                        }}
                    }}
                }}

                const strategySeries = chart.addLineSeries({{
                    color: '#3498db',
                    lineWidth: 2,
                    priceFormat: {{
                        type: 'custom',
                        formatter: (price) => price.toFixed(2) + '%',
                    }},
                }});
                strategySeries.setData(strategyData);

                // 添加基准收益率
                const benchmarks = REPORT_DATA.benchmarks;
                if (benchmarks?.portfolio_benchmark) {{
                    const benchmark = benchmarks.portfolio_benchmark;
                    const benchmarkData = [];

                    for (let i = 0; i < benchmark.timestamps.length; i++) {{
                        if (benchmark.cumulative_returns[i] != null) {{
                            let timestamp = benchmark.timestamps[i];
                            let time = timestamp > 1e10 ? Math.floor(timestamp / 1000) : Math.floor(timestamp);
                            time = convertTimestamp(time, 'UTC', currentTimezone);

                            if (time > 1577836800 && time < 1893456000) {{
                                benchmarkData.push({{
                                    time: time,
                                    value: benchmark.cumulative_returns[i] * 100
                                }});
                            }}
                        }}
                    }}

                    if (benchmarkData.length > 0) {{
                        const benchmarkSeries = chart.addLineSeries({{
                            color: '#e74c3c',
                            lineWidth: 2,
                            priceFormat: {{
                                type: 'custom',
                                formatter: (price) => price.toFixed(2) + '%',
                            }},
                        }});
                        benchmarkSeries.setData(benchmarkData);
                    }}
                }}
            }} else {{
                // 使用K线数据
                const klineData = generateKlineData();
                const symbols = Object.keys(klineData);

                // 投资组合收益曲线（模拟）
                if (symbols.length > 0) {{
                    const portfolioData = klineData[symbols[0]].timestamps.map((timestamp, i) => {{
                        const portfolioReturn = (Math.random() * 0.3 - 0.1) * (1 + i * 0.0002);
                        return {{
                            time: timestamp,
                            value: portfolioReturn * 100
                        }};
                    }});

                    const portfolioSeries = chart.addLineSeries({{
                        color: '#3498db',
                        lineWidth: 2,
                        priceFormat: {{
                            type: 'custom',
                            formatter: (price) => price.toFixed(2) + '%',
                        }},
                    }});
                    portfolioSeries.setData(portfolioData);

                    // 基准收益率（模拟）
                    const benchmarkData = klineData[symbols[0]].timestamps.map((timestamp, i) => {{
                        const benchmarkReturn = (Math.random() * 0.2 - 0.05) * (1 + i * 0.0001);
                        return {{
                            time: timestamp,
                            value: benchmarkReturn * 100
                        }};
                    }});

                    const benchmarkSeries = chart.addLineSeries({{
                        color: '#e74c3c',
                        lineWidth: 2,
                        priceFormat: {{
                            type: 'custom',
                            formatter: (price) => price.toFixed(2) + '%',
                        }},
                    }});
                    benchmarkSeries.setData(benchmarkData);
                }}
            }}

            chart.timeScale().fitContent();
            chartInstances.push(chart);

            // 为收益曲线添加简单的鼠标悬停提示
            const returnsTooltip = document.createElement('div');
            returnsTooltip.className = 'chart-tooltip';
            returnsTooltip.style.display = 'none';
            returnsTooltip.style.position = 'absolute';
            returnsTooltip.style.zIndex = '1000';
            returnsTooltip.style.background = 'rgba(0, 0, 0, 0.8)';
            returnsTooltip.style.color = 'white';
            returnsTooltip.style.padding = '8px 12px';
            returnsTooltip.style.borderRadius = '4px';
            returnsTooltip.style.fontSize = '12px';
            returnsTooltip.style.pointerEvents = 'none';
            container.appendChild(returnsTooltip);

            // 简化的鼠标悬停事件处理
            chart.subscribeCrosshairMove(param => {{
                if (param.point === undefined || !param.time || param.point.x < 0 || param.point.y < 0) {{
                    returnsTooltip.style.display = 'none';
                }} else {{
                    // 格式化时间
                    const date = new Date(param.time * 1000);
                    const year = date.getFullYear();
                    const month = String(date.getMonth() + 1).padStart(2, '0');
                    const day = String(date.getDate()).padStart(2, '0');
                    const hours = String(date.getHours()).padStart(2, '0');
                    const minutes = String(date.getMinutes()).padStart(2, '0');

                    returnsTooltip.innerHTML = `
                        <div><strong>收益率对比</strong></div>
                        <div>时间: ${{year}}-${{month}}-${{day}} ${{hours}}:${{minutes}}</div>
                    `;

                    returnsTooltip.style.left = (param.point.x + 15) + 'px';
                    returnsTooltip.style.top = (param.point.y - 10) + 'px';
                    returnsTooltip.style.display = 'block';
                }}
            }});
        }}

        // 创建K线图表
        function createPriceChart() {{
            const container = document.getElementById('price-chart');
            const rsiContainer = document.getElementById('rsi-chart');
            const showVolume = document.getElementById('show-volume')?.checked ?? true;
            const showTrades = document.getElementById('show-trades')?.checked ?? true;

            if (!container || !rsiContainer) return;

            container.innerHTML = '';
            rsiContainer.innerHTML = '';

            // 获取真实交易数据
            const {{ klineData, buySignals, sellSignals }} = getRealTradeData();
            const stockData = klineData[currentSymbol];

            if (!stockData || !stockData.timestamps.length) {{
                container.innerHTML = '<div class="error">⚠️ 没有可用的K线数据</div>';
                return;
            }}

            // 创建主K线图表
            const chart = LightweightCharts.createChart(container, {{
                width: container.offsetWidth,
                height: showVolume ? 400 : 350,
                layout: {{
                    background: {{ type: 'solid', color: 'white' }},
                    textColor: 'black',
                }},
                grid: {{
                    vertLines: {{ color: '#f0f0f0' }},
                    horzLines: {{ color: '#f0f0f0' }},
                }},
                timeScale: {{
                    borderColor: '#cccccc',
                    timeVisible: true,
                    secondsVisible: false,
                    tickMarkFormatter: (time, tickMarkType, locale) => {{
                        const date = new Date(time * 1000);
                        const hours = String(date.getHours()).padStart(2, '0');
                        const minutes = String(date.getMinutes()).padStart(2, '0');
                        const month = String(date.getMonth() + 1).padStart(2, '0');
                        const day = String(date.getDate()).padStart(2, '0');

                        // TickMarkType: 0=Year, 1=Month, 2=DayOfMonth, 3=Hour, 4=Minute
                        switch(tickMarkType) {{
                            case 0: // Year - 显示月-日
                                return `${{month}}/${{day}}`;
                            case 1: // Month - 显示月-日
                                return `${{month}}/${{day}}`;
                            case 2: // Day - 显示时:分
                                return `${{hours}}:${{minutes}}`;
                            default: // Hour/Minute - 显示时:分
                                return `${{hours}}:${{minutes}}`;
                        }}
                    }}
                }},
                rightPriceScale: {{
                    borderColor: '#cccccc',
                    scaleMargins: showVolume ? {{
                        top: 0.1,
                        bottom: 0.4,
                    }} : {{
                        top: 0.1,
                        bottom: 0.1,
                    }},
                }},
                crosshair: {{
                    mode: 0,
                    vertLine: {{
                        width: 1,
                        color: '#758696',
                        style: 1,
                    }},
                    horzLine: {{
                        width: 1,
                        color: '#758696',
                        style: 1,
                    }},
                }},
            }});

            // 准备K线数据
            const candleData = [];
            for (let i = 0; i < stockData.timestamps.length; i++) {{
                candleData.push({{
                    time: stockData.timestamps[i],
                    open: stockData.open[i],
                    high: stockData.high[i],
                    low: stockData.low[i],
                    close: stockData.close[i]
                }});
            }}

            // 创建K线系列
            const candlestickSeries = chart.addCandlestickSeries({{
                upColor: '#26a69a',
                downColor: '#ef5350',
                borderVisible: false,
                wickUpColor: '#26a69a',
                wickDownColor: '#ef5350',
                priceFormat: {{
                    type: 'price',
                    precision: 2,
                    minMove: 0.01,
                }},
            }});

            candlestickSeries.setData(candleData);

            // 添加成交量
            if (showVolume && stockData.volumes) {{
                const volumeData = stockData.timestamps.map((timestamp, i) => ({{
                    time: timestamp,
                    value: stockData.volumes[i],
                    color: stockData.close[i] >= (i > 0 ? stockData.close[i-1] : stockData.close[i])
                        ? '#26a69a' : '#ef5350'
                }}));

                const volumeSeries = chart.addHistogramSeries({{
                    color: '#26a69a',
                    priceFormat: {{
                        type: 'volume',
                    }},
                    priceScaleId: 'volume',
                }});

                volumeSeries.setData(volumeData);

                chart.priceScale('volume').applyOptions({{
                    scaleMargins: {{
                        top: 0.7,
                        bottom: 0,
                    }},
                }});
            }}

            // 添加交易标记
            if (showTrades) {{
                const markers = [];

                // 买入信号
                buySignals.forEach(trade => {{
                    if (trade.symbol === currentSymbol) {{
                        markers.push({{
                            time: trade.timestamp,
                            position: 'belowBar',
                            color: '#2196F3',
                            shape: 'arrowUp',
                            text: `买入 ${{trade.quantity}} @¥${{trade.price.toFixed(2)}}`
                        }});
                    }}
                }});

                // 卖出信号
                sellSignals.forEach(trade => {{
                    if (trade.symbol === currentSymbol) {{
                        markers.push({{
                            time: trade.timestamp,
                            position: 'aboveBar',
                            color: '#f44336',
                            shape: 'arrowDown',
                            text: `卖出 ${{trade.quantity}} @¥${{trade.price.toFixed(2)}}`
                        }});
                    }}
                }});

                if (markers.length > 0) {{
                    candlestickSeries.setMarkers(markers);
                }}
            }}

            chart.timeScale().fitContent();
            chartInstances.push(chart);

            // 为K线图添加简单的鼠标悬停提示
            const klineTooltip = document.createElement('div');
            klineTooltip.className = 'chart-tooltip';
            klineTooltip.style.display = 'none';
            klineTooltip.style.position = 'absolute';
            klineTooltip.style.zIndex = '1000';
            klineTooltip.style.background = 'rgba(0, 0, 0, 0.8)';
            klineTooltip.style.color = 'white';
            klineTooltip.style.padding = '8px 12px';
            klineTooltip.style.borderRadius = '4px';
            klineTooltip.style.fontSize = '12px';
            klineTooltip.style.pointerEvents = 'none';
            container.appendChild(klineTooltip);

            // 简化的K线图鼠标悬停事件处理
            chart.subscribeCrosshairMove(param => {{
                if (param.point === undefined || !param.time || param.point.x < 0 || param.point.y < 0) {{
                    klineTooltip.style.display = 'none';
                }} else {{
                    // 格式化时间
                    const date = new Date(param.time * 1000);
                    const year = date.getFullYear();
                    const month = String(date.getMonth() + 1).padStart(2, '0');
                    const day = String(date.getDate()).padStart(2, '0');
                    const hours = String(date.getHours()).padStart(2, '0');
                    const minutes = String(date.getMinutes()).padStart(2, '0');

                    klineTooltip.innerHTML = `
                        <div><strong>${{currentSymbol}} K线数据</strong></div>
                        <div>时间: ${{year}}-${{month}}-${{day}} ${{hours}}:${{minutes}}</div>
                    `;

                    klineTooltip.style.left = (param.point.x + 15) + 'px';
                    klineTooltip.style.top = (param.point.y - 10) + 'px';
                    klineTooltip.style.display = 'block';
                }}
            }});

            // 创建RSI图表
            const rsiChart = createRSIChart(rsiContainer, stockData, candleData);

            // 🔄 设置时间轴同步 - K线图和RSI图联动
            if (rsiChart) {{
                // 主图时间轴变化时，同步RSI图
                chart.timeScale().subscribeVisibleTimeRangeChange(() => {{
                    const visibleRange = chart.timeScale().getVisibleRange();
                    if (visibleRange) {{
                        rsiChart.timeScale().setVisibleRange(visibleRange);
                    }}
                }});

                // RSI图时间轴变化时，同步主图
                rsiChart.timeScale().subscribeVisibleTimeRangeChange(() => {{
                    const visibleRange = rsiChart.timeScale().getVisibleRange();
                    if (visibleRange) {{
                        chart.timeScale().setVisibleRange(visibleRange);
                    }}
                }});
            }}

            // 响应式调整
            new ResizeObserver(() => {{
                chart.applyOptions({{ width: container.offsetWidth }});
                if (rsiChart) {{
                    rsiChart.applyOptions({{ width: container.offsetWidth }});
                }}
            }}).observe(container);
        }}

        // 创建RSI指标图表
        function createRSIChart(container, stockData, candleData) {{
            // 添加股票标签到RSI容器
            const stockLabel = document.createElement('div');
            stockLabel.style.position = 'absolute';
            stockLabel.style.top = '10px';
            stockLabel.style.left = '10px';
            stockLabel.style.background = 'rgba(255, 255, 255, 0.9)';
            stockLabel.style.padding = '4px 8px';
            stockLabel.style.borderRadius = '4px';
            stockLabel.style.fontSize = '12px';
            stockLabel.style.fontWeight = 'bold';
            stockLabel.style.color = '#4A90E2';
            stockLabel.style.border = '1px solid #4A90E2';
            stockLabel.style.zIndex = '1000';
            stockLabel.textContent = `RSI - ${{currentSymbol}}`;
            container.style.position = 'relative';
            container.appendChild(stockLabel);
            const rsiChart = LightweightCharts.createChart(container, {{
                width: container.offsetWidth,
                height: 200,
                layout: {{
                    background: {{ type: 'solid', color: 'white' }},
                    textColor: 'black',
                }},
                grid: {{
                    vertLines: {{ color: '#f0f0f0' }},
                    horzLines: {{ color: '#f0f0f0' }},
                }},
                timeScale: {{
                    borderColor: '#cccccc',
                    timeVisible: true,
                    secondsVisible: false,
                    tickMarkFormatter: (time, tickMarkType, locale) => {{
                        const date = new Date(time * 1000);
                        const hours = String(date.getHours()).padStart(2, '0');
                        const minutes = String(date.getMinutes()).padStart(2, '0');
                        const month = String(date.getMonth() + 1).padStart(2, '0');
                        const day = String(date.getDate()).padStart(2, '0');

                        // TickMarkType: 0=Year, 1=Month, 2=DayOfMonth, 3=Hour, 4=Minute
                        switch(tickMarkType) {{
                            case 0: // Year - 显示月-日
                                return `${{month}}/${{day}}`;
                            case 1: // Month - 显示月-日
                                return `${{month}}/${{day}}`;
                            case 2: // Day - 显示时:分
                                return `${{hours}}:${{minutes}}`;
                            default: // Hour/Minute - 显示时:分
                                return `${{hours}}:${{minutes}}`;
                        }}
                    }}
                }},
                rightPriceScale: {{
                    borderColor: '#cccccc',
                    scaleMargins: {{
                        top: 0.1,
                        bottom: 0.1,
                    }},
                    // 🎯 自动调整Y轴范围以突出显示数据差异
                    autoScale: true,
                    // 确保显示完整的RSI范围（0-100）但允许动态缩放
                    mode: LightweightCharts.PriceScaleMode.Normal,
                }},
                crosshair: {{
                    mode: 0,
                    vertLine: {{
                        width: 1,
                        color: '#758696',
                        style: 1,
                    }},
                    horzLine: {{
                        width: 1,
                        color: '#758696',
                        style: 1,
                    }},
                }},
            }});

            // RSI数据
            const rsiData = [];

            // 调试RSI数据
            console.log(`📊 RSI数据检查 - ${{currentSymbol}}:`, {{
                hasRsiArray: !!stockData.rsi,
                rsiLength: stockData.rsi ? stockData.rsi.length : 0,
                timestampLength: stockData.timestamps.length,
                firstRsiValues: stockData.rsi ? stockData.rsi.slice(0, 5) : [],
                // 检查时间间隔
                timeInterval: stockData.timestamps && stockData.timestamps.length > 1 ?
                    `${{stockData.timestamps[1] - stockData.timestamps[0]}}秒` : 'N/A',
                firstTimestamps: stockData.timestamps ?
                    stockData.timestamps.slice(0, 3).map(ts => new Date(ts * 1000).toISOString()) : []
            }});

            if (stockData.rsi && stockData.rsi.length > 0) {{
                let validCount = 0;
                let nullCount = 0;

                stockData.timestamps.forEach((timestamp, i) => {{
                    const rsiValue = stockData.rsi[i];

                    // 只添加有效的RSI数据点
                    if (rsiValue !== null && rsiValue !== undefined) {{
                        rsiData.push({{
                            time: timestamp,
                            value: rsiValue,
                            color: rsiValue > 70 ? '#FF4444' : rsiValue < 30 ? '#00AA00' : '#4A90E2'
                        }});
                        validCount++;
                    }} else {{
                        nullCount++;
                    }}
                }});

                console.log(`✅ RSI数据统计 - ${{currentSymbol}}:`, {{
                    total: stockData.rsi.length,
                    valid: validCount,
                    null: nullCount,
                    coverage: `${{(validCount / stockData.rsi.length * 100).toFixed(1)}}%`
                }});
            }} else {{
                console.warn('⚠️ 没有RSI数据');
            }}

            const rsiSeries = rsiChart.addLineSeries({{
                color: '#4A90E2',
                lineWidth: 2,
                priceFormat: {{
                    type: 'custom',
                    formatter: (price) => price.toFixed(1),
                }},
            }});

            rsiSeries.setData(rsiData);

            // 添加参考线
            const overboughtLine = rsiChart.addLineSeries({{
                color: '#FF4444',
                lineWidth: 1,
                lineStyle: 2,
                lastValueVisible: false,
                priceLineVisible: false,
            }});

            const oversoldLine = rsiChart.addLineSeries({{
                color: '#00AA00',
                lineWidth: 1,
                lineStyle: 2,
                lastValueVisible: false,
                priceLineVisible: false,
            }});

            const middleLine = rsiChart.addLineSeries({{
                color: '#CCCCCC',
                lineWidth: 1,
                lineStyle: 2,
                lastValueVisible: false,
                priceLineVisible: false,
            }});

            // 设置参考线数据
            if (candleData.length > 0) {{
                const firstTime = candleData[0].time;
                const lastTime = candleData[candleData.length - 1].time;

                overboughtLine.setData([
                    {{ time: firstTime, value: 70 }},
                    {{ time: lastTime, value: 70 }}
                ]);

                oversoldLine.setData([
                    {{ time: firstTime, value: 30 }},
                    {{ time: lastTime, value: 30 }}
                ]);

                middleLine.setData([
                    {{ time: firstTime, value: 50 }},
                    {{ time: lastTime, value: 50 }}
                ]);
            }}

            rsiChart.timeScale().fitContent();
            chartInstances.push(rsiChart);

            // 为RSI图添加简单的鼠标悬停提示
            const rsiTooltip = document.createElement('div');
            rsiTooltip.className = 'chart-tooltip';
            rsiTooltip.style.display = 'none';
            rsiTooltip.style.position = 'absolute';
            rsiTooltip.style.zIndex = '1000';
            rsiTooltip.style.background = 'rgba(0, 0, 0, 0.8)';
            rsiTooltip.style.color = 'white';
            rsiTooltip.style.padding = '8px 12px';
            rsiTooltip.style.borderRadius = '4px';
            rsiTooltip.style.fontSize = '12px';
            rsiTooltip.style.pointerEvents = 'none';
            container.appendChild(rsiTooltip);

            // 简化的RSI图鼠标悬停事件处理
            rsiChart.subscribeCrosshairMove(param => {{
                if (param.point === undefined || !param.time || param.point.x < 0 || param.point.y < 0) {{
                    rsiTooltip.style.display = 'none';
                }} else {{
                    // 格式化时间
                    const date = new Date(param.time * 1000);
                    const year = date.getFullYear();
                    const month = String(date.getMonth() + 1).padStart(2, '0');
                    const day = String(date.getDate()).padStart(2, '0');
                    const hours = String(date.getHours()).padStart(2, '0');
                    const minutes = String(date.getMinutes()).padStart(2, '0');

                    rsiTooltip.innerHTML = `
                        <div><strong>RSI 指标</strong></div>
                        <div>时间: ${{year}}-${{month}}-${{day}} ${{hours}}:${{minutes}}</div>
                    `;

                    rsiTooltip.style.left = (param.point.x + 15) + 'px';
                    rsiTooltip.style.top = (param.point.y - 10) + 'px';
                    rsiTooltip.style.display = 'block';
                }}
            }});

            // 返回rsiChart对象以便主函数可以设置同步
            return rsiChart;
        }}

        // 创建权益曲线图
        function createEquityChart() {{
            const equityData = REPORT_DATA.performance?.equity_curve;
            if (!equityData?.timestamps || !equityData?.values) {{
                document.getElementById('equity-chart').innerHTML = '<div class="error">⚠️ 权益数据不可用</div>';
                return;
            }}

            const container = document.getElementById('equity-chart');
            container.innerHTML = '';

            const chart = LightweightCharts.createChart(container, {{
                width: container.offsetWidth,
                height: 400,
                layout: {{
                    background: {{ type: 'solid', color: 'white' }},
                    textColor: 'black',
                }},
                grid: {{
                    vertLines: {{ color: '#f0f0f0' }},
                    horzLines: {{ color: '#f0f0f0' }},
                }},
                timeScale: {{
                    borderColor: '#cccccc',
                    timeVisible: true,
                    secondsVisible: false,
                    tickMarkFormatter: (time, tickMarkType, locale) => {{
                        const date = new Date(time * 1000);
                        const hours = String(date.getHours()).padStart(2, '0');
                        const minutes = String(date.getMinutes()).padStart(2, '0');
                        const month = String(date.getMonth() + 1).padStart(2, '0');
                        const day = String(date.getDate()).padStart(2, '0');

                        // TickMarkType: 0=Year, 1=Month, 2=DayOfMonth, 3=Hour, 4=Minute
                        switch(tickMarkType) {{
                            case 0: // Year - 显示月-日
                                return `${{month}}/${{day}}`;
                            case 1: // Month - 显示月-日
                                return `${{month}}/${{day}}`;
                            case 2: // Day - 显示时:分
                                return `${{hours}}:${{minutes}}`;
                            default: // Hour/Minute - 显示时:分
                                return `${{hours}}:${{minutes}}`;
                        }}
                    }}
                }},
                rightPriceScale: {{
                    borderColor: '#cccccc',
                }},
                crosshair: {{
                    mode: 0,
                    vertLine: {{
                        width: 1,
                        color: '#758696',
                        style: 1,
                    }},
                    horzLine: {{
                        width: 1,
                        color: '#758696',
                        style: 1,
                    }},
                }},
            }});

            // 准备数据，应用时区转换
            const chartData = [];
            for (let i = 0; i < equityData.timestamps.length; i++) {{
                if (equityData.values[i] != null && !isNaN(equityData.values[i])) {{
                    let timestamp = equityData.timestamps[i];
                    let time = timestamp > 1e10 ? Math.floor(timestamp / 1000) : Math.floor(timestamp);
                    time = convertTimestamp(time, 'UTC', currentTimezone);

                    if (time > 1577836800 && time < 1893456000) {{
                        chartData.push({{
                            time: time,
                            value: equityData.values[i]
                        }});
                    }}
                }}
            }}

            if (chartData.length === 0) {{
                container.innerHTML = '<div class="error">⚠️ 没有有效的权益数据</div>';
                return;
            }}

            // 创建面积图
            const areaSeries = chart.addAreaSeries({{
                topColor: 'rgba(52, 152, 219, 0.4)',
                bottomColor: 'rgba(52, 152, 219, 0.1)',
                lineColor: '#3498db',
                lineWidth: 2,
                priceFormat: {{
                    type: 'custom',
                    formatter: (price) => '¥' + price.toLocaleString(),
                }},
            }});

            areaSeries.setData(chartData);
            chart.timeScale().fitContent();
            chartInstances.push(chart);

            // 创建鼠标悬停提示框
            const tooltip = document.createElement('div');
            tooltip.className = 'chart-tooltip';
            tooltip.style.display = 'none';
            tooltip.style.position = 'absolute';
            tooltip.style.zIndex = '1000';
            tooltip.style.background = 'rgba(0, 0, 0, 0.8)';
            tooltip.style.color = 'white';
            tooltip.style.padding = '8px 12px';
            tooltip.style.borderRadius = '4px';
            tooltip.style.fontSize = '12px';
            tooltip.style.pointerEvents = 'none';
            container.appendChild(tooltip);

            // 鼠标悬停事件处理
            chart.subscribeCrosshairMove(param => {{
                if (param.point === undefined || !param.time || param.point.x < 0 || param.point.y < 0) {{
                    tooltip.style.display = 'none';
                }} else {{
                    const price = param.seriesData.get(areaSeries);
                    if (price !== undefined) {{
                        // 格式化时间
                        const date = new Date(param.time * 1000);
                        const year = date.getFullYear();
                        const month = String(date.getMonth() + 1).padStart(2, '0');
                        const day = String(date.getDate()).padStart(2, '0');
                        const hours = String(date.getHours()).padStart(2, '0');
                        const minutes = String(date.getMinutes()).padStart(2, '0');

                        // 设置提示框内容
                        tooltip.innerHTML = `
                            <div><strong>权益曲线</strong></div>
                            <div>时间: ${{year}}-${{month}}-${{day}} ${{hours}}:${{minutes}}</div>
                            <div>净值: ¥${{price.value.toLocaleString('zh-CN', {{minimumFractionDigits: 2, maximumFractionDigits: 2}})}}</div>
                        `;

                        // 计算提示框位置
                        const containerRect = container.getBoundingClientRect();
                        const tooltipWidth = 200;
                        const tooltipHeight = 80;

                        let left = param.point.x + 15;
                        let top = param.point.y - 10;

                        // 防止提示框超出容器右边界
                        if (left + tooltipWidth > containerRect.width) {{
                            left = param.point.x - tooltipWidth - 15;
                        }}

                        // 防止提示框超出容器上边界
                        if (top < 0) {{
                            top = param.point.y + 15;
                        }}

                        // 防止提示框超出容器下边界
                        if (top + tooltipHeight > containerRect.height) {{
                            top = containerRect.height - tooltipHeight - 10;
                        }}

                        tooltip.style.left = left + 'px';
                        tooltip.style.top = top + 'px';
                        tooltip.style.display = 'block';
                    }} else {{
                        tooltip.style.display = 'none';
                    }}
                }}
            }});

            // 计算统计指标
            const values = equityData.values.filter(v => v != null && !isNaN(v));
            const initialValue = values[0];
            const finalValue = values[values.length - 1];
            const totalReturn = ((finalValue - initialValue) / initialValue) * 100;

            // 显示统计信息
            document.getElementById('equity-stats').innerHTML = `
                <div class="stat-item">
                    <div class="stat-value ${{totalReturn >= 0 ? 'positive' : 'negative'}}">${{totalReturn.toFixed(2)}}%</div>
                    <div class="stat-label">总收益率</div>
                </div>
                <div class="stat-item">
                    <div class="stat-value">¥${{initialValue.toLocaleString()}}</div>
                    <div class="stat-label">初始资金</div>
                </div>
                <div class="stat-item">
                    <div class="stat-value">¥${{finalValue.toLocaleString()}}</div>
                    <div class="stat-label">最终资金</div>
                </div>
                <div class="stat-item">
                    <div class="stat-value neutral">${{chartData.length}}</div>
                    <div class="stat-label">数据点数</div>
                </div>
            `;
        }}

        // 创建因子分析图
        function createFactorCharts() {{
            const factors = REPORT_DATA.factors;
            if (!factors || Object.keys(factors).length === 0) {{
                return;
            }}

            const factorContainer = document.getElementById('factor-sections');
            factorContainer.innerHTML = '';

            Object.keys(factors).forEach((factorName, index) => {{
                const factorData = factors[factorName];
                if (!factorData.aggregated?.timestamps || !factorData.aggregated?.ic_values) {{
                    return;
                }}

                // 创建因子图表容器
                const sectionDiv = document.createElement('div');
                sectionDiv.className = 'chart-section';
                sectionDiv.innerHTML = `
                    <div class="chart-title">📊 ${{factorName}} 因子IC分析</div>
                    <div id="factor-${{factorName}}-chart" class="chart-container"></div>
                    <div id="factor-${{factorName}}-stats" class="stats-grid"></div>
                `;
                factorContainer.appendChild(sectionDiv);

                // 创建图表
                setTimeout(() => {{
                    const container = document.getElementById(`factor-${{factorName}}-chart`);
                    container.innerHTML = '';

                    const chart = LightweightCharts.createChart(container, {{
                        width: container.offsetWidth,
                        height: 300,
                        layout: {{
                            background: {{ type: 'solid', color: 'white' }},
                            textColor: 'black',
                        }},
                        grid: {{
                            vertLines: {{ color: '#f0f0f0' }},
                            horzLines: {{ color: '#f0f0f0' }},
                        }},
                        timeScale: {{
                            borderColor: '#cccccc',
                        }},
                        rightPriceScale: {{
                            borderColor: '#cccccc',
                        }},
                    }});

                    // 准备因子IC数据
                    const chartData = [];
                    for (let i = 0; i < factorData.aggregated.timestamps.length; i++) {{
                        const icValue = factorData.aggregated.ic_values[i];
                        if (icValue != null && !isNaN(icValue)) {{
                            let timestamp = factorData.aggregated.timestamps[i];
                            let time = timestamp > 1e10 ? Math.floor(timestamp / 1000) : Math.floor(timestamp);
                            time = convertTimestamp(time, 'UTC', currentTimezone);
                            chartData.push({{
                                time: time,
                                value: icValue
                            }});
                        }}
                    }}

                    if (chartData.length > 0) {{
                        const colors = ['#e74c3c', '#27ae60', '#f39c12', '#9b59b6', '#1abc9c'];
                        const lineSeries = chart.addLineSeries({{
                            color: colors[index % colors.length],
                            lineWidth: 2,
                        }});
                        lineSeries.setData(chartData);
                        chart.timeScale().fitContent();
                        chartInstances.push(chart);
                    }} else {{
                        container.innerHTML = '<div class="error">⚠️ 没有有效的因子数据</div>';
                    }}
                }}, 100 * index);
            }});
        }}

        // 创建交易记录
        function createTradeRecords() {{
            const trades = REPORT_DATA.trades;
            if (!trades) {{
                document.getElementById('trade-summary').innerHTML = '<div class="error">⚠️ 交易数据不可用</div>';
                return;
            }}

            const buyTrades = trades.buy_trades || [];
            const sellTrades = trades.sell_trades || [];

            // 显示交易汇总
            document.getElementById('trade-summary').innerHTML = `
                <div class="stat-item">
                    <div class="stat-value neutral">${{buyTrades.length + sellTrades.length}}</div>
                    <div class="stat-label">总交易次数</div>
                </div>
                <div class="stat-item">
                    <div class="stat-value neutral">${{buyTrades.length}}</div>
                    <div class="stat-label">买入次数</div>
                </div>
                <div class="stat-item">
                    <div class="stat-value neutral">${{sellTrades.length}}</div>
                    <div class="stat-label">卖出次数</div>
                </div>
            `;

            // 生成交易表格
            let tableHtml = '';
            if (buyTrades.length > 0) {{
                tableHtml += `
                    <h3 style="margin: 20px; color: #27ae60;">💸 买入记录</h3>
                    <table class="trades-table">
                        <thead>
                            <tr>
                                <th>时间</th>
                                <th>股票代码</th>
                                <th>价格</th>
                                <th>数量</th>
                                <th>金额</th>
                                <th>手续费</th>
                            </tr>
                        </thead>
                        <tbody>
                `;

                buyTrades.forEach(trade => {{
                    const amount = trade.price * trade.quantity;
                    tableHtml += `
                        <tr class="buy-row">
                            <td>${{new Date(trade.timestamp).toLocaleString()}}</td>
                            <td><strong>${{trade.symbol}}</strong></td>
                            <td>¥${{trade.price.toFixed(2)}}</td>
                            <td>${{trade.quantity.toLocaleString()}}</td>
                            <td class="amount-negative">¥${{amount.toLocaleString()}}</td>
                            <td>¥${{(trade.commission || 0).toFixed(2)}}</td>
                        </tr>
                    `;
                }});

                tableHtml += '</tbody></table>';
            }}

            if (sellTrades.length > 0) {{
                tableHtml += `
                    <h3 style="margin: 20px; color: #e74c3c;">💰 卖出记录</h3>
                    <table class="trades-table">
                        <thead>
                            <tr>
                                <th>时间</th>
                                <th>股票代码</th>
                                <th>价格</th>
                                <th>数量</th>
                                <th>金额</th>
                                <th>手续费</th>
                            </tr>
                        </thead>
                        <tbody>
                `;

                sellTrades.forEach(trade => {{
                    const amount = trade.price * trade.quantity;
                    tableHtml += `
                        <tr class="sell-row">
                            <td>${{new Date(trade.timestamp).toLocaleString()}}</td>
                            <td><strong>${{trade.symbol}}</strong></td>
                            <td>¥${{trade.price.toFixed(2)}}</td>
                            <td>${{trade.quantity.toLocaleString()}}</td>
                            <td class="amount-positive">¥${{amount.toLocaleString()}}</td>
                            <td>¥${{(trade.commission || 0).toFixed(2)}}</td>
                        </tr>
                    `;
                }});

                tableHtml += '</tbody></table>';
            }}

            document.getElementById('trade-tables').innerHTML = tableHtml;
        }}

        // 时区切换
        function switchTimezone(newTimezone) {{
            if (currentTimezone === newTimezone) return;

            console.log(`🌏 切换时区: ${{currentTimezone}} -> ${{newTimezone}}`);

            document.querySelectorAll('.timezone-option').forEach(option => {{
                option.classList.remove('active');
                if (option.dataset.timezone === newTimezone) {{
                    option.classList.add('active');
                }}
            }});

            currentTimezone = newTimezone;
            recreateAllCharts();
        }}

        // 重新创建所有图表
        function recreateAllCharts() {{
            console.log('🔄 重新创建图表...');

            chartInstances.forEach(chart => {{
                if (chart && typeof chart.remove === 'function') {{
                    chart.remove();
                }}
            }});
            chartInstances = [];

            setTimeout(() => {{
                createEquityChart();   // 第一个图表
                createReturnsChart();
                createPriceChart();
                createFactorCharts();
            }}, 100);
        }}

        // 切换标的
        function switchSymbol(newSymbol) {{
            currentSymbol = newSymbol;
            createPriceChart();
        }}

        // 填充symbol下拉菜单
        function populateSymbolSelect() {{
            const stockData = prepareStockData();
            if (!stockData) {{
                console.warn('⚠️ 没有股票数据，无法填充下拉菜单');
                return;
            }}

            const symbolSelect = document.getElementById('symbol-select');
            if (!symbolSelect) {{
                console.warn('⚠️ 找不到symbol-select元素');
                return;
            }}

            // 清空现有选项
            symbolSelect.innerHTML = '';

            // 添加新选项
            const symbols = Object.keys(stockData);
            console.log('📊 填充下拉菜单，股票列表:', symbols);

            symbols.forEach((symbol, index) => {{
                const option = document.createElement('option');
                option.value = symbol;
                option.text = symbol;
                symbolSelect.appendChild(option);

                // 设置第一个为默认选中
                if (index === 0) {{
                    currentSymbol = symbol;
                }}
            }});
        }}

        // 事件绑定
        function bindEvents() {{
            // 时区选择器
            document.querySelectorAll('.timezone-option').forEach(option => {{
                option.addEventListener('click', () => {{
                    switchTimezone(option.dataset.timezone);
                }});
            }});

            // 标的选择器
            const symbolSelect = document.getElementById('symbol-select');
            if (symbolSelect) {{
                symbolSelect.addEventListener('change', (e) => {{
                    switchSymbol(e.target.value);
                }});
            }}

            // 控制选项
            const showVolume = document.getElementById('show-volume');
            const showTrades = document.getElementById('show-trades');
            if (showVolume) {{
                showVolume.addEventListener('change', () => {{
                    createPriceChart();
                }});
            }}
            if (showTrades) {{
                showTrades.addEventListener('change', () => {{
                    createPriceChart();
                }});
            }}

            // 窗口大小变化
            window.addEventListener('resize', () => {{
                setTimeout(recreateAllCharts, 100);
            }});
        }}

        // 等待图表库加载
        function waitForChartLib(callback, attempts = 0) {{
            if (typeof LightweightCharts !== 'undefined') {{
                console.log('✅ LightweightCharts 已加载');
                callback();
            }} else if (attempts < 50) {{
                console.log('⏳ 等待LightweightCharts加载... (', attempts + 1, '/50)');
                setTimeout(() => waitForChartLib(callback, attempts + 1), 100);
            }} else {{
                console.error('❌ LightweightCharts 加载超时');
                document.body.innerHTML = '<div style="padding:50px;text-align:center;color:red;"><h2>❌ 图表库加载超时</h2><p>请刷新页面或检查网络连接</p></div>';
            }}
        }}

        // 初始化
        function initialize() {{
            console.log('🚀 开始初始化...');

            waitForChartLib(() => {{
                try {{
                    populateSymbolSelect();  // 首先填充下拉菜单
                    bindEvents();
                    createEquityChart();    // 第一个图表
                    createReturnsChart();
                    createPriceChart();
                    createFactorCharts();
                    createTradeRecords();
                    console.log('✅ 图表初始化完成');
                }} catch (error) {{
                    console.error('❌ 初始化失败:', error);
                    document.body.innerHTML += `<div class="error">初始化失败: ${{error.message}}</div>`;
                }}
            }});
        }}

        // 页面加载完成后初始化
        if (document.readyState === 'loading') {{
            document.addEventListener('DOMContentLoaded', initialize);
        }} else {{
            initialize();
        }}
    </script>
</body>
</html>'''

    # 写入HTML文件
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html_template)

    print(f"✅ 增强版HTML报告已生成: {output_path}")

