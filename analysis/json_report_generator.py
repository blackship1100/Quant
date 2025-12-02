#!/usr/bin/env python3
"""
纯JSON报告生成器 - 只生成数据，不包含HTML
"""

import json
import math
from typing import Dict, Any
from datetime import datetime
import os


def generate_json_report(data: Dict[str, Any], output_path: str) -> None:
    """
    生成纯JSON报告数据
    """
    
    # 处理NaN值
    def handle_nan(obj):
        if isinstance(obj, float) and math.isnan(obj):
            return None
        return obj
    
    # 确保输出目录存在
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    # 添加报告元信息
    report_data = {
        "report_info": {
            "generated_at": datetime.now().isoformat(),
            "mode": "backtest",
            "version": "3.0",
            "type": "json_only"
        },
        **data
    }
    
    # 写入JSON文件
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(report_data, f, ensure_ascii=False, indent=2, default=handle_nan)
    
    print(f"✅ JSON报告已生成: {output_path}")


if __name__ == "__main__":
    # 测试用例
    test_data = {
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
                "max_drawdown": -0.05,
                "total_return": 0.002
            }
        },
        "factors": {
            "sma": {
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
                    "symbol": "TEST",
                    "price": 100.0,
                    "quantity": 100,
                    "commission": 5.0
                }
            ],
            "sell_points": [
                {
                    "timestamp": 1722304980000,
                    "symbol": "TEST", 
                    "price": 102.0,
                    "quantity": 100,
                    "commission": 5.0
                }
            ]
        }
    }
    
    generate_json_report(test_data, "test_json_report.json")