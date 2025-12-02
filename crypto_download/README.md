# Binance K线下载器

## 快速开始

1. 安装依赖：
   ```
   pip install -r requirements.txt
   ```

2. 运行程序：

   **实时采集器（持续运行）：**
   ```
   python run_realtime.py
   ```

   **历史下载器（交互式）：**
   ```
   python run_historical.py
   ```

## 文件说明

- `realtime_collector.py` - 实时采集器主程序
- `historical_downloader.py` - 历史下载器主程序
- `run_realtime.py` - 实时采集启动脚本
- `run_historical.py` - 历史下载启动脚本
- `config_realtime.json` - 实时采集配置文件
- `requirements.txt` - Python依赖

## 主要功能

- 支持现货和合约市场
- 多种K线周期（1m/5m/15m/1h/4h/1d）
- 自动获取热门交易对
- 多线程并发下载
- CSV格式存储

## 配置说明

编辑 `config_realtime.json`：
```json
{
  "market_type": "futures",      // 市场类型: futures 或 spot
  "collection_interval": 300,    // 采集间隔(秒)
  "interval": "1m",              // K线周期
  "max_symbols": 50              // 交易对数量
}
```

## 注意事项

1. 某些地区可能需要VPN访问币安API
2. 遇到451错误属于正常网络限制
3. 建议优先使用现货API（限制较少）
4. 数据保存为CSV格式，易于导入数据库

---
参考 flash-collector 架构设计
