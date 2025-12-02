#!/usr/bin/env python3
"""
统一HTML报告生成器 - 使用LightweightCharts
"""

import json
import math
from typing import Dict, Any
from datetime import datetime
import os
from .enhanced_report_generator import generate_enhanced_html_report


def generate_html_report(data: Dict[str, Any], output_path: str) -> None:
    """
    生成HTML报告，使用增强版生成器（包含演示图表功能）
    """

    # 直接调用增强版报告生成器
    generate_enhanced_html_report(data, output_path)
    return
    
    # 确保输出目录存在
    output_dir = os.path.dirname(output_path)
    if output_dir:  # 只有当有目录部分时才创建
        os.makedirs(output_dir, exist_ok=True)
    
    # HTML模板
    html_template = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>量化交易报告</title>
    <script src="https://unpkg.com/lightweight-charts@4.1.3/dist/lightweight-charts.standalone.production.js" 
            onerror="loadBackupChart()" 
            onload="chartLibLoaded = true"></script>
    <script>
        var chartLibLoaded = false;
        var loadingErrors = [];
        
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
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}

        body {{
            font-family: 'Microsoft YaHei', Arial, sans-serif;
            background: #f5f6fa;
            color: #333;
            line-height: 1.6;
        }}

        .container {{
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
        }}

        .header {{
            text-align: center;
            margin-bottom: 30px;
            padding: 30px;
            background: white;
            border-radius: 12px;
            box-shadow: 0 4px 20px rgba(0,0,0,0.1);
        }}

        .header h1 {{
            font-size: 2.5em;
            color: #2c3e50;
            margin-bottom: 10px;
        }}

        .chart-section {{
            background: white;
            margin-bottom: 30px;
            padding: 25px;
            border-radius: 12px;
            box-shadow: 0 4px 20px rgba(0,0,0,0.1);
        }}

        .chart-title {{
            font-size: 1.4em;
            font-weight: bold;
            margin-bottom: 20px;
            color: #2c3e50;
            border-left: 4px solid #3498db;
            padding-left: 15px;
            display: flex;
            align-items: center;
            gap: 10px;
        }}

        .chart-container {{
            height: 400px;
            margin: 20px 0;
            border: 1px solid #eee;
            border-radius: 8px;
            background: #fafafa;
        }}

        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 15px;
            margin-top: 25px;
        }}

        .stat-item {{
            background: linear-gradient(135deg, #f8f9fa, #e9ecef);
            padding: 20px;
            border-radius: 10px;
            text-align: center;
            border: 1px solid #dee2e6;
            transition: transform 0.2s;
        }}

        .stat-item:hover {{
            transform: translateY(-2px);
            box-shadow: 0 4px 15px rgba(0,0,0,0.1);
        }}

        .stat-value {{
            font-size: 1.8em;
            font-weight: bold;
            margin-bottom: 8px;
        }}

        .stat-label {{
            color: #666;
            font-size: 0.9em;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }}

        .positive {{ color: #27ae60; }}
        .negative {{ color: #e74c3c; }}
        .neutral {{ color: #3498db; }}

        .loading {{
            text-align: center;
            padding: 40px;
            color: #666;
        }}

        .error {{
            background: #ffe6e6;
            border: 1px solid #ffcccc;
            padding: 20px;
            border-radius: 8px;
            color: #cc0000;
            margin: 20px 0;
        }}

        .info-panel {{
            background: linear-gradient(135deg, #e3f2fd, #bbdefb);
            padding: 20px;
            border-radius: 10px;
            margin-bottom: 25px;
            border-left: 4px solid #2196f3;
        }}

        .trades-table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 20px;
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
            text-transform: uppercase;
            font-size: 0.85em;
            letter-spacing: 0.5px;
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
            .container {{
                padding: 10px;
            }}
            
            .chart-container {{
                height: 300px;
            }}
            
            .stats-grid {{
                grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
                gap: 10px;
            }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📊 量化交易报告</h1>
            <p>生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
        </div>

        <div class="info-panel">
            <strong>📈 报告概览:</strong> 回测模式 | 
            <strong>📅 数据范围:</strong> 完整历史数据 | 
            <strong>🎯 策略:</strong> 多因子量化策略
        </div>

        <!-- 权益曲线 -->
        <div class="chart-section">
            <div class="chart-title">
                📈 组合权益曲线
            </div>
            <div id="equity-chart" class="chart-container">
                <div class="loading">正在加载权益曲线图表...</div>
            </div>
            <div id="equity-stats" class="stats-grid"></div>
        </div>

        <!-- 收益率分析 -->
        <div class="chart-section">
            <div class="chart-title">
                📊 收益率分析
            </div>
            <div id="returns-chart" class="chart-container">
                <div class="loading">正在加载收益率图表...</div>
            </div>
            <div id="returns-stats" class="stats-grid"></div>
        </div>

        <!-- 因子分析 -->
        <div id="factor-sections"></div>

        <!-- 交易记录 -->
        <div class="chart-section">
            <div class="chart-title">
                📋 交易记录
            </div>
            <div id="trade-summary" class="stats-grid"></div>
            <div id="trade-tables"></div>
        </div>

    </div>

    <script>
        // 嵌入的报告数据
        const REPORT_DATA = {json.dumps(data, ensure_ascii=False, default=handle_nan, indent=2)};

        console.log('📊 报告数据已加载:', REPORT_DATA);
        
        // 检查LightweightCharts可用性
        if (typeof LightweightCharts === 'undefined') {{
            document.body.innerHTML = '<div class="error">❌ LightweightCharts 库未加载，请检查网络连接</div>';
            throw new Error('LightweightCharts not loaded');
        }}

        console.log('✅ LightweightCharts 已加载');

        // 创建权益曲线图
        function createEquityChart() {{
            console.log('📈 创建权益曲线图...');
            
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
                    fixLeftEdge: false,
                    fixRightEdge: false,
                    rightOffset: 12,
                    barSpacing: 6,
                    ticksVisible: true,
                    tickMarkFormatter: (time, tickMarkType, locale) => {{
                        const date = new Date(time * 1000);
                        const year = date.getFullYear();
                        const month = String(date.getMonth() + 1).padStart(2, '0');
                        const day = String(date.getDate()).padStart(2, '0');
                        
                        // TickMarkType: 0=Year, 1=Month, 2=DayOfMonth
                        switch(tickMarkType) {{
                            case 0: // Year - 显示完整年份
                                return String(year);
                            case 1: // Month - 显示年-月
                                return `${{year}}-${{month}}`;
                            case 2: // Day - 显示月-日
                                return `${{month}}/${{day}}`;
                            default:
                                return `${{month}}/${{day}}`;
                        }}
                    }}
                }},
                rightPriceScale: {{
                    borderColor: '#cccccc',
                }},
                crosshair: {{
                    mode: 0, // Normal crosshair
                    vertLine: {{
                        width: 1,
                        color: '#758696',
                        style: 1, // Dashed
                    }},
                    horzLine: {{
                        width: 1,
                        color: '#758696',
                        style: 1, // Dashed
                    }},
                }},
            }});

            // 准备数据
            const chartData = [];
            
            for (let i = 0; i < equityData.timestamps.length; i++) {{
                if (equityData.values[i] != null && !isNaN(equityData.values[i])) {{
                    // 检查时间戳是否已经是秒（10位数）还是毫秒（13位数）
                    const timestamp = equityData.timestamps[i];
                    const time = timestamp > 1e10 ? Math.floor(timestamp / 1000) : Math.floor(timestamp);
                    
                    // 验证时间戳合理性（2020年到2030年之间）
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
            
            // 设置初始视图显示全部数据
            chart.timeScale().fitContent();
            
            // 检查数据范围
            console.log('权益曲线数据点数:', chartData.length);
            if (chartData.length > 0) {{
                console.log('权益曲线时间范围:', {{
                    from: new Date(chartData[0].time * 1000).toISOString(),
                    to: new Date(chartData[chartData.length - 1].time * 1000).toISOString(),
                    fromTimestamp: chartData[0].time,
                    toTimestamp: chartData[chartData.length - 1].time
                }});
            }}
            
            // 强制设置可见范围为全部数据，避免只显示部分
            if (chartData.length > 0) {{
                setTimeout(() => {{
                    const visibleRange = {{
                        from: chartData[0].time,
                        to: chartData[chartData.length - 1].time
                    }};
                    chart.timeScale().setVisibleRange(visibleRange);
                }}, 100);
            }}

            // 计算统计指标
            const values = equityData.values.filter(v => v != null && !isNaN(v));
            const initialValue = values[0];
            const finalValue = values[values.length - 1];
            const totalReturn = ((finalValue - initialValue) / initialValue) * 100;

            // 计算最大回撤
            let peak = values[0];
            let maxDrawdown = 0;
            for (let i = 1; i < values.length; i++) {{
                if (values[i] > peak) {{
                    peak = values[i];
                }}
                const drawdown = ((peak - values[i]) / peak) * 100;
                maxDrawdown = Math.max(maxDrawdown, drawdown);
            }}

            // 计算实际交易天数（timestamps已经是秒）
            const timestamps = equityData.timestamps;
            const tradingDays = Math.ceil((timestamps[timestamps.length-1] - timestamps[0]) / (60 * 60 * 24));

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
                    <div class="stat-value negative">-${{maxDrawdown.toFixed(2)}}%</div>
                    <div class="stat-label">最大回撤</div>
                </div>
                <div class="stat-item">
                    <div class="stat-value neutral">${{tradingDays}}</div>
                    <div class="stat-label">交易天数</div>
                </div>
            `;

            console.log('✅ 权益曲线图创建完成');

            // 响应式调整
            new ResizeObserver(() => {{
                chart.applyOptions({{ width: container.offsetWidth }});
            }}).observe(container);
        }}

        // 创建收益率图
        function createReturnsChart() {{
            console.log('📊 创建收益率图...');
            
            const returnsData = REPORT_DATA.performance?.strategy_returns;
            console.log('收益率数据:', returnsData);
            if (!returnsData?.timestamps || !returnsData?.cumulative_returns) {{
                console.error('收益率数据缺失:', {{
                    hasData: !!returnsData,
                    hasTimestamps: returnsData?.timestamps?.length || 0,
                    hasCumulativeReturns: returnsData?.cumulative_returns?.length || 0
                }});
                document.getElementById('returns-chart').innerHTML = '<div class="error">⚠️ 收益率数据不可用</div>';
                return;
            }}

            const container = document.getElementById('returns-chart');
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
                    fixLeftEdge: false,
                    fixRightEdge: false,
                    rightOffset: 12,
                    barSpacing: 6,
                    ticksVisible: true,
                    tickMarkFormatter: (time, tickMarkType, locale) => {{
                        const date = new Date(time * 1000);
                        const year = date.getFullYear();
                        const month = String(date.getMonth() + 1).padStart(2, '0');
                        const day = String(date.getDate()).padStart(2, '0');
                        
                        // TickMarkType: 0=Year, 1=Month, 2=DayOfMonth
                        switch(tickMarkType) {{
                            case 0: // Year - 显示完整年份
                                return String(year);
                            case 1: // Month - 显示年-月
                                return `${{year}}-${{month}}`;
                            case 2: // Day - 显示月-日
                                return `${{month}}/${{day}}`;
                            default:
                                return `${{month}}/${{day}}`;
                        }}
                    }}
                }},
                rightPriceScale: {{
                    borderColor: '#cccccc',
                }},
                crosshair: {{
                    mode: 0, // Normal crosshair
                    vertLine: {{
                        width: 1,
                        color: '#758696',
                        style: 1, // Dashed
                    }},
                    horzLine: {{
                        width: 1,
                        color: '#758696',
                        style: 1, // Dashed
                    }},
                }},
            }});

            // 策略收益率数据
            const strategyData = [];
            
            for (let i = 0; i < returnsData.timestamps.length; i++) {{
                if (returnsData.cumulative_returns[i] != null) {{
                    // 检查时间戳是否已经是秒（10位数）还是毫秒（13位数）
                    const timestamp = returnsData.timestamps[i];
                    const time = timestamp > 1e10 ? Math.floor(timestamp / 1000) : Math.floor(timestamp);
                    
                    // 验证时间戳合理性（2020年到2030年之间）
                    if (time > 1577836800 && time < 1893456000) {{
                        strategyData.push({{
                            time: time,
                            value: returnsData.cumulative_returns[i] * 100
                        }});
                    }}
                }}
            }}

            if (strategyData.length === 0) {{
                container.innerHTML = '<div class="error">⚠️ 没有有效的收益率数据</div>';
                return;
            }}

            // 创建策略收益率线
            const strategySeries = chart.addLineSeries({{
                color: '#3498db',
                lineWidth: 2,
                title: '策略收益率',
                priceFormat: {{
                    type: 'custom',
                    formatter: (price) => price.toFixed(2) + '%',
                }},
            }});
            strategySeries.setData(strategyData);

            // 添加基准收益率（如果有）
            const benchmarks = REPORT_DATA.benchmarks;
            if (benchmarks?.portfolio_benchmark) {{
                const benchmark = benchmarks.portfolio_benchmark;
                const benchmarkData = [];
                
                
                for (let i = 0; i < benchmark.timestamps.length; i++) {{
                    if (benchmark.cumulative_returns[i] != null) {{
                        // 检查时间戳是否已经是秒（10位数）还是毫秒（13位数）
                        const timestamp = benchmark.timestamps[i];
                        const time = timestamp > 1e10 ? Math.floor(timestamp / 1000) : Math.floor(timestamp);
                        
                        // 验证时间戳合理性（2020年到2030年之间）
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
                        title: '基准收益率',
                        priceFormat: {{
                            type: 'custom',
                            formatter: (price) => price.toFixed(2) + '%',
                        }},
                    }});
                    benchmarkSeries.setData(benchmarkData);
                }}
            }}

            // 设置初始视图显示全部数据
            chart.timeScale().fitContent();
            
            // 检查数据范围
            console.log('策略收益率数据点数:', strategyData.length);
            if (strategyData.length > 0) {{
                console.log('策略收益率时间范围:', {{
                    from: new Date(strategyData[0].time * 1000).toISOString(),
                    to: new Date(strategyData[strategyData.length - 1].time * 1000).toISOString(),
                    fromTimestamp: strategyData[0].time,
                    toTimestamp: strategyData[strategyData.length - 1].time
                }});
            }}
            
            // 强制设置可见范围为全部数据（收益率图）
            if (strategyData.length > 0) {{
                setTimeout(() => {{
                    const visibleRange = {{
                        from: strategyData[0].time,
                        to: strategyData[strategyData.length - 1].time
                    }};
                    chart.timeScale().setVisibleRange(visibleRange);
                }}, 100);
            }}

            // 显示性能指标
            const metrics = REPORT_DATA.performance?.metrics || {{}};
            document.getElementById('returns-stats').innerHTML = `
                <div class="stat-item">
                    <div class="stat-value ${{(metrics.sharpe_ratio || 0) >= 0 ? 'positive' : 'negative'}}">${{(metrics.sharpe_ratio || 0).toFixed(3)}}</div>
                    <div class="stat-label">夏普比率</div>
                </div>
                <div class="stat-item">
                    <div class="stat-value ${{(metrics.calmar_ratio || 0) >= 0 ? 'positive' : 'negative'}}">${{(metrics.calmar_ratio || 0).toFixed(3)}}</div>
                    <div class="stat-label">卡玛比率</div>
                </div>
                <div class="stat-item">
                    <div class="stat-value ${{(metrics.sortino_ratio || 0) >= 0 ? 'positive' : 'negative'}}">${{(metrics.sortino_ratio || 0).toFixed(3)}}</div>
                    <div class="stat-label">索提诺比率</div>
                </div>
                <div class="stat-item">
                    <div class="stat-value neutral">${{((metrics.volatility || 0) * 100).toFixed(2)}}%</div>
                    <div class="stat-label">波动率</div>
                </div>
                <div class="stat-item">
                    <div class="stat-value ${{(metrics.win_rate || 0) >= 50 ? 'positive' : 'negative'}}">${{(metrics.win_rate || 0).toFixed(1)}}%</div>
                    <div class="stat-label">胜率（净）</div>
                </div>
                <div class="stat-item">
                    <div class="stat-value ${{(metrics.profit_factor || 0) >= 1 ? 'positive' : 'negative'}}">${{(metrics.profit_factor || 0).toFixed(2)}}</div>
                    <div class="stat-label">盈亏比（净）</div>
                </div>
                <div class="stat-item">
                    <div class="stat-value ${{(metrics.gross_win_rate || 0) >= 50 ? 'positive' : 'negative'}}">${{(metrics.gross_win_rate || 0).toFixed(1)}}%</div>
                    <div class="stat-label">胜率（毛）</div>
                </div>
                <div class="stat-item">
                    <div class="stat-value ${{(metrics.gross_profit_factor || 0) >= 1 ? 'positive' : 'negative'}}">${{(metrics.gross_profit_factor || 0).toFixed(2)}}</div>
                    <div class="stat-label">盈亏比（毛）</div>
                </div>
            `;

            console.log('✅ 收益率图创建完成');

            // 响应式调整
            new ResizeObserver(() => {{
                chart.applyOptions({{ width: container.offsetWidth }});
            }}).observe(container);
        }}

        // 创建因子分析图
        function createFactorCharts() {{
            console.log('📊 创建因子分析图...');
            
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
                    <div id="factor-${{factorName}}-chart" class="chart-container">
                        <div class="loading">正在加载因子图表...</div>
                    </div>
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
                            chartData.push({{
                                time: Math.floor(factorData.aggregated.timestamps[i] / 1000),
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
                        // 设置初始视图显示全部数据
            chart.timeScale().fitContent();

                        // 计算统计指标
                        const icValues = factorData.aggregated.ic_values.filter(v => v != null && !isNaN(v));
                        const avgIC = icValues.reduce((a, b) => a + b, 0) / icValues.length;
                        const positiveDays = icValues.filter(v => v > 0).length;
                        const winRate = (positiveDays / icValues.length) * 100;

                        document.getElementById(`factor-${{factorName}}-stats`).innerHTML = `
                            <div class="stat-item">
                                <div class="stat-value ${{avgIC >= 0 ? 'positive' : 'negative'}}">${{avgIC.toFixed(4)}}</div>
                                <div class="stat-label">平均IC</div>
                            </div>
                            <div class="stat-item">
                                <div class="stat-value ${{winRate >= 50 ? 'positive' : 'negative'}}">${{winRate.toFixed(1)}}%</div>
                                <div class="stat-label">IC胜率</div>
                            </div>
                            <div class="stat-item">
                                <div class="stat-value neutral">${{icValues.length}}</div>
                                <div class="stat-label">数据点数</div>
                            </div>
                            <div class="stat-item">
                                <div class="stat-value positive">${{Math.max(...icValues).toFixed(4)}}</div>
                                <div class="stat-label">最大IC</div>
                            </div>
                            <div class="stat-item">
                                <div class="stat-value negative">${{Math.min(...icValues).toFixed(4)}}</div>
                                <div class="stat-label">最小IC</div>
                            </div>
                        `;

                        // 响应式调整
                        new ResizeObserver(() => {{
                            chart.applyOptions({{ width: container.offsetWidth }});
                        }}).observe(container);
                    }} else {{
                        container.innerHTML = '<div class="error">⚠️ 没有有效的因子数据</div>';
                    }}
                }}, 100 * index); // 延迟创建，避免同时创建多个图表
            }});

            console.log('✅ 因子分析图创建完成');
        }}

        // 创建交易记录
        function createTradeRecords() {{
            console.log('📋 创建交易记录...');
            
            const trades = REPORT_DATA.trades;
            if (!trades) {{
                document.getElementById('trade-summary').innerHTML = '<div class="error">⚠️ 交易数据不可用</div>';
                return;
            }}

            const buyTrades = trades.buy_trades || [];
            const sellTrades = trades.sell_trades || [];

            // 计算交易统计
            const totalTrades = buyTrades.length + sellTrades.length;
            const buyAmount = buyTrades.reduce((sum, trade) => sum + (trade.price * trade.quantity), 0);
            const sellAmount = sellTrades.reduce((sum, trade) => sum + (trade.price * trade.quantity), 0);
            const totalCommission = [...buyTrades, ...sellTrades].reduce((sum, trade) => sum + (trade.commission || 0), 0);
            

            // 显示交易汇总
            document.getElementById('trade-summary').innerHTML = `
                <div class="stat-item">
                    <div class="stat-value neutral">${{totalTrades}}</div>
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
                <div class="stat-item">
                    <div class="stat-value negative">¥${{(buyAmount/10000).toFixed(1)}}万</div>
                    <div class="stat-label">买入总额</div>
                </div>
                <div class="stat-item">
                    <div class="stat-value positive">¥${{(sellAmount/10000).toFixed(1)}}万</div>
                    <div class="stat-label">卖出总额</div>
                </div>
                <div class="stat-item">
                    <div class="stat-value negative">¥${{(totalCommission/1000).toFixed(1)}}K</div>
                    <div class="stat-label">手续费</div>
                </div>
            `;

            // 生成交易表格
            let tableHtml = '';

            // 买入记录
            if (buyTrades.length > 0) {{
                tableHtml += `
                    <h3 style="margin-top: 30px; color: #27ae60;">💸 买入记录</h3>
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

            // 卖出记录
            if (sellTrades.length > 0) {{
                tableHtml += `
                    <h3 style="margin-top: 30px; color: #e74c3c;">💰 卖出记录</h3>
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
            console.log('✅ 交易记录创建完成');
        }}


        // 等待图表库加载
        function waitForChartLib(callback, attempts = 0) {{
            if (typeof LightweightCharts !== 'undefined') {{
                console.log('✅ LightweightCharts 已加载');
                callback();
            }} else if (attempts < 50) {{ // 最多等待5秒
                console.log('⏳ 等待LightweightCharts加载... (', attempts + 1, '/50)');
                setTimeout(() => waitForChartLib(callback, attempts + 1), 100);
            }} else {{
                console.error('❌ LightweightCharts 加载超时');
                document.body.innerHTML = '<div style="padding:50px;text-align:center;color:red;"><h2>❌ 图表库加载超时</h2><p>请刷新页面或检查网络连接</p></div>';
            }}
        }}

        // 初始化所有图表
        function initializeReport() {{
            console.log('🚀 开始初始化报告...');
            
            waitForChartLib(() => {{
                try {{
                    createEquityChart();
                    createReturnsChart();
                    createFactorCharts();
                    createTradeRecords();
                    console.log('✅ 报告初始化完成');
                }} catch (error) {{
                    console.error('❌ 报告初始化失败:', error);
                    document.body.innerHTML += `<div class="error">报告生成失败: ${{error.message}}</div>`;
                }}
            }});
        }}

        // 页面加载完成后初始化
        if (document.readyState === 'loading') {{
            document.addEventListener('DOMContentLoaded', initializeReport);
        }} else {{
            // 稍微延迟确保所有资源都加载完成
            setTimeout(initializeReport, 100);
        }}

        // 全局错误处理
        window.addEventListener('error', function(e) {{
            console.error('页面错误:', e.error);
        }});
    </script>
</body>
</html>'''
    
    # 写入HTML文件
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html_template)
    
    print(f"✅ 统一HTML报告已生成: {output_path}")


if __name__ == "__main__":
    # 测试用例
    test_data = {
        "report_info": {
            "generated_at": datetime.now().isoformat(),
            "mode": "backtest",
            "version": "3.0"
        },
        "performance": {
            "equity_curve": {
                "timestamps": [1722304440000, 1722304980000, 1722306060000],
                "values": [1000000, 1001000, 1002000]
            },
            "strategy_returns": {
                "timestamps": [1722304440000, 1722304980000, 1722306060000],
                "cumulative_returns": [0.0, 0.001, 0.002]
            },
            "metrics": {
                "sharpe_ratio": 1.5,
                "calmar_ratio": 0.8,
                "sortino_ratio": 1.2,
                "win_rate": 0.65,
                "volatility": 0.15,
                "max_drawdown": -0.05
            }
        },
        "factors": {
            "rsi": {
                "aggregated": {
                    "timestamps": [1722304440000, 1722304980000, 1722306060000],
                    "ic_values": [0.1, 0.2, -0.1]
                }
            }
        },
        "trades": {
            "buy_points": [
                {
                    "timestamp": 1722304440000,
                    "symbol": "00001.HK",
                    "price": 100.0,
                    "quantity": 100,
                    "commission": 5.0
                }
            ],
            "sell_points": [
                {
                    "timestamp": 1722304980000,
                    "symbol": "00001.HK",
                    "price": 102.0,
                    "quantity": 100,
                    "commission": 5.0
                }
            ]
        }
    }
    
    generate_unified_html_report(test_data, "test_unified_report.html")