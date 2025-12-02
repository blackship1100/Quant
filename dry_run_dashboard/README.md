# 📊 模拟盘可视化监控面板

本文件夹包含所有用于监控OKX模拟盘交易的可视化工具。

---

## 📁 文件说明

### 1. `实时监控面板.ipynb` ⭐ **推荐使用**
**Jupyter Notebook实时监控面板**

**功能：**
- ✅ 在Notebook中直接嵌入监控面板
- ✅ 实时显示账户余额、持仓、价格
- ✅ 每5秒自动刷新数据
- ✅ 适合在JupyterHub中使用
- ✅ 无需担心IP限制问题

**使用方法：**
1. 在JupyterHub中双击打开 `实时监控面板.ipynb`
2. 确保 `live_dashboard.py` 正在后台运行
3. 从第一个单元格开始运行（按 `Shift+Enter`）
4. 查看嵌入式监控面板或选择自动刷新模式

**适用场景：**
- 在JupyterHub环境中实时监控
- 需要在Notebook中查看数据
- 服务器有IP限制无法直接访问localhost:5000

---

### 2. `live_dashboard.py`
**Flask后端服务**

**功能：**
- 提供REST API接口 (`/api/status`)
- 连接OKX API获取实时数据
- 每5秒更新一次数据
- 支持WebSocket推送（可选）

**使用方法：**
```bash
# 启动监控服务（后台运行）
nohup python3 live_dashboard.py > /tmp/dashboard.log 2>&1 &

# 查看日志
tail -f /tmp/dashboard.log

# 停止服务
ps aux | grep live_dashboard
kill <PID>
```

**API端点：**
- `GET http://localhost:5000/` - 网页版监控面板
- `GET http://localhost:5000/api/status` - JSON格式数据

**返回数据格式：**
```json
{
  "balance": {
    "usdt_free": 4987.90,
    "usdt_total": 5000.00
  },
  "positions": [
    {
      "symbol": "BTC/USDT:USDT",
      "side": "long",
      "contracts": 0.001,
      "entryPrice": 63000,
      "unrealizedPnl": -12.10
    }
  ],
  "prices": {
    "BTC/USDT:USDT": {"last": 62000, "percentage": -1.5},
    "ETH/USDT:USDT": {"last": 2400, "percentage": 0.8}
  }
}
```

---

### 3. `generate_report_simple.py`
**静态HTML报告生成器**

**功能：**
- 生成完全静态的HTML报告
- 无需运行服务器
- 包含完整的交易数据快照
- 精美的可视化界面

**使用方法：**
```bash
# 生成报告
python3 generate_report_simple.py

# 输出文件：trading_report.html
```

**输出报告：**
- 文件名：`trading_report.html`
- 位置：当前目录
- 打开方式：在JupyterHub中右键 → Open，或直接双击

**适用场景：**
- 生成快照报告
- 无法运行Flask服务
- 需要离线查看数据
- IP限制严格的环境

---

## 🚀 快速开始

### 方案一：Notebook实时监控（推荐）

1. **启动后端服务：**
```bash
cd /home/jovyan/work/lxk/quant
nohup python3 live_dashboard.py > /tmp/dashboard.log 2>&1 &
```

2. **打开Notebook：**
   - 在JupyterHub中打开 `dry_run_dashboard/实时监控面板.ipynb`
   - 运行所有单元格
   - 查看实时数据

3. **停止服务（可选）：**
```bash
ps aux | grep live_dashboard | grep -v grep | awk '{print $2}' | xargs kill
```

---

### 方案二：静态报告

1. **生成报告：**
```bash
cd /home/jovyan/work/lxk/quant/dry_run_dashboard
python3 generate_report_simple.py
```

2. **查看报告：**
   - 在JupyterHub中找到 `trading_report.html`
   - 右键 → Open 或双击打开

3. **刷新数据：**
   - 重新运行生成脚本即可

---

## 📊 监控数据说明

### 账户信息
- **可用资金（USDT Free）**: 可用于开仓的USDT余额
- **总权益（USDT Total）**: 账户总资产（可用 + 冻结 + 持仓保证金）
- **持仓数量**: 当前持有的仓位数量

### 实时价格
- **BTC/USDT**: 比特币永续合约价格
- **ETH/USDT**: 以太坊永续合约价格
- **24h涨跌**: 24小时价格变化百分比

### 持仓信息
- **交易对（Symbol）**: 交易的合约名称
- **方向（Side）**: LONG（多仓）或 SHORT（空仓）
- **数量（Size）**: 持仓合约数量
- **开仓价（Entry Price）**: 平均开仓价格
- **盈亏（PnL）**: 未实现盈亏（美元金额 + 百分比）

### 订单历史
- 显示最近10条已完成订单
- 包含时间、交易对、方向、数量、价格、状态

---

## ⚙️ 策略配置

当前运行的策略参数：
- **策略名称**: RSI双向交易策略
- **市场类型**: 期货（永续合约）
- **杠杆倍数**: 5x
- **交易时间**: 24/7 全天候
- **RSI周期**: 14
- **超买阈值**: ≥ 70（触发做空信号）
- **超卖阈值**: ≤ 30（触发做多信号）
- **K线周期**: 1分钟

---

## 🔧 故障排查

### 问题1：Notebook显示"连接失败"

**原因**: `live_dashboard.py` 没有运行

**解决方法**:
```bash
# 检查服务是否运行
ps aux | grep live_dashboard

# 如果没有运行，启动服务
cd /home/jovyan/work/lxk/quant
nohup python3 live_dashboard.py > /tmp/dashboard.log 2>&1 &

# 等待5-10秒后重新运行Notebook
```

---

### 问题2：API请求超时

**原因**: OKX API网络连接问题

**解决方法**:
```bash
# 查看日志
tail -f /tmp/dashboard.log

# 重启服务
ps aux | grep live_dashboard | grep -v grep | awk '{print $2}' | xargs kill
nohup python3 live_dashboard.py > /tmp/dashboard.log 2>&1 &
```

---

### 问题3：静态报告生成失败

**原因**: API认证或网络问题

**解决方法**:
```bash
# 查看详细错误信息
python3 generate_report_simple.py

# 检查API配置是否正确
# 确保apiKey, secretKey, passphrase正确
```

---

## 📈 性能说明

### 资源占用
- **CPU**: < 5%
- **内存**: ~200MB
- **网络**: 每5秒一次API请求

### 数据刷新频率
- **Notebook自动刷新**: 5秒/次
- **Flask后台更新**: 5秒/次
- **静态报告**: 手动生成

---

## 🔒 安全说明

⚠️ **重要提示**：

1. 本文件夹中的Python文件包含API密钥
2. 请勿将这些文件上传到公共代码仓库
3. 建议使用环境变量存储敏感信息
4. 当前使用的是OKX模拟盘，不涉及真实资金

---

## 📝 更新日志

### 2025-10-13
- ✅ 创建 `dry_run_dashboard` 文件夹
- ✅ 添加 Jupyter Notebook 实时监控方案
- ✅ 添加 Flask 后端服务
- ✅ 添加静态报告生成器
- ✅ 完成文档说明

---

## 🆘 需要帮助？

如果遇到任何问题：
1. 查看 `/tmp/dashboard.log` 日志文件
2. 检查 `模拟盘.py` 是否正在运行
3. 确认API配置正确
4. 验证网络连接正常

---

**祝交易顺利！** 📈💰
