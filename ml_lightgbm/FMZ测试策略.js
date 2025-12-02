// FMZ平台测试策略 - 用于与Python回测对比
function main() {
    // 清空日志
    LogReset()
    
    // 策略参数
    var symbol = "BTCUSDT"
    var period = "1h"
    var initialBalance = 100000
    
    // 获取历史数据
    var records = exchange.GetRecords(period)
    if (!records || records.length < 50) {
        Log("历史数据不足")
        return
    }
    
    Log("开始回测，数据点数:", records.length)
    Log("起始时间:", new Date(records[0].Time * 1000))
    Log("结束时间:", new Date(records[records.length-1].Time * 1000))
    
    // 计算技术指标
    var sma14 = TA.SMA(records, 14)
    var rsi14 = TA.RSI(records, 14)
    var ema14 = TA.EMA(records, 14)
    
    // 输出前几个指标值用于对比
    Log("=== 技术指标对比数据 ===")
    for (var i = 20; i < Math.min(25, records.length); i++) {
        if (sma14[i] && rsi14[i] && ema14[i]) {
            Log("时间:", new Date(records[i].Time * 1000).toISOString())
            Log("收盘价:", records[i].Close.toFixed(8))
            Log("SMA14:", sma14[i].toFixed(8))
            Log("EMA14:", ema14[i].toFixed(8))
            Log("RSI14:", rsi14[i].toFixed(4))
            Log("---")
        }
    }
    
    // 简单交易逻辑测试 - RSI策略
    var position = 0
    var balance = initialBalance
    var trades = []
    var entryPrice = 0
    
    for (var i = 30; i < records.length - 1; i++) {
        var currentPrice = records[i].Close
        var nextPrice = records[i + 1].Open // 下一根K线开盘价成交
        
        // 买入信号：RSI < 30 且无持仓
        if (rsi14[i] < 30 && position === 0) {
            var quantity = Math.floor(balance * 0.9 / nextPrice * 100000000) / 100000000
            var cost = quantity * nextPrice
            var fee = cost * 0.001
            
            if (balance >= cost + fee) {
                balance -= (cost + fee)
                position = quantity
                entryPrice = nextPrice
                
                trades.push({
                    time: records[i + 1].Time,
                    side: "buy",
                    price: nextPrice,
                    quantity: quantity,
                    fee: fee,
                    rsi: rsi14[i]
                })
                
                Log("买入:", "时间:", new Date(records[i + 1].Time * 1000).toISOString(),
                    "价格:", nextPrice.toFixed(8), "数量:", quantity.toFixed(8), 
                    "手续费:", fee.toFixed(4), "RSI:", rsi14[i].toFixed(2))
            }
        }
        
        // 卖出信号：RSI > 70 且有持仓
        if (rsi14[i] > 70 && position > 0) {
            var revenue = position * nextPrice
            var fee = revenue * 0.001
            
            balance += (revenue - fee)
            
            var pnl = (nextPrice - entryPrice) * position - trades[trades.length-1].fee - fee
            
            trades.push({
                time: records[i + 1].Time,
                side: "sell", 
                price: nextPrice,
                quantity: position,
                fee: fee,
                rsi: rsi14[i],
                pnl: pnl
            })
            
            Log("卖出:", "时间:", new Date(records[i + 1].Time * 1000).toISOString(),
                "价格:", nextPrice.toFixed(8), "数量:", position.toFixed(8), 
                "手续费:", fee.toFixed(4), "RSI:", rsi14[i].toFixed(2),
                "盈亏:", pnl.toFixed(4))
            
            position = 0
            entryPrice = 0
        }
    }
    
    // 最终平仓
    if (position > 0) {
        var finalPrice = records[records.length - 1].Close
        var revenue = position * finalPrice
        var fee = revenue * 0.001
        balance += (revenue - fee)
        
        var finalPnl = (finalPrice - entryPrice) * position - fee
        
        Log("强制平仓:", "价格:", finalPrice.toFixed(8), "数量:", position.toFixed(8),
            "盈亏:", finalPnl.toFixed(4))
        position = 0
    }
    
    // 计算统计指标
    var totalPnL = balance - initialBalance
    var returnRate = (balance / initialBalance - 1) * 100
    var totalFees = 0
    var winCount = 0
    var lossCount = 0
    
    for (var j = 0; j < trades.length; j++) {
        totalFees += trades[j].fee
        if (trades[j].side === "sell" && trades[j].pnl > 0) {
            winCount++
        } else if (trades[j].side === "sell" && trades[j].pnl < 0) {
            lossCount++
        }
    }
    
    var winRate = winCount / (winCount + lossCount) * 100
    
    // 输出最终结果
    Log("=== 回测结果 ===")
    Log("初始资金:", initialBalance.toFixed(4))
    Log("最终余额:", balance.toFixed(4))
    Log("总收益:", totalPnL.toFixed(4))
    Log("收益率:", returnRate.toFixed(2) + "%")
    Log("总交易次数:", trades.length)
    Log("盈利交易:", winCount)
    Log("亏损交易:", lossCount)
    if (winCount + lossCount > 0) {
        Log("胜率:", winRate.toFixed(2) + "%")
    }
    Log("总手续费:", totalFees.toFixed(4))
    
    // 详细交易记录
    Log("=== 详细交易记录 ===")
    for (var k = 0; k < trades.length; k++) {
        var trade = trades[k]
        var logMsg = new Date(trade.time * 1000).toISOString() + " " +
                    trade.side + " " +
                    "价格:" + trade.price.toFixed(8) + " " +
                    "数量:" + trade.quantity.toFixed(8) + " " +
                    "手续费:" + trade.fee.toFixed(8) + " " +
                    "RSI:" + trade.rsi.toFixed(2)
        
        if (trade.pnl !== undefined) {
            logMsg += " 盈亏:" + trade.pnl.toFixed(4)
        }
        
        Log(logMsg)
    }
    
    // 输出关键参数供Python对比
    Log("=== 对比验证数据 ===")
    Log("数据起始:", new Date(records[0].Time * 1000).toISOString())
    Log("数据结束:", new Date(records[records.length-1].Time * 1000).toISOString())
    Log("数据点数:", records.length)
    Log("手续费率:", "0.1%")
    Log("订单执行:", "下一K线开盘价")
    Log("RSI周期:", "14")
    Log("买入阈值:", "RSI < 30")
    Log("卖出阈值:", "RSI > 70")
    
    // 输出第一个和最后一个价格用于验证
    Log("首根K线:", "时间:", new Date(records[0].Time * 1000).toISOString(),
        "开盘:", records[0].Open.toFixed(8),
        "收盘:", records[0].Close.toFixed(8))
    Log("末根K线:", "时间:", new Date(records[records.length-1].Time * 1000).toISOString(), 
        "开盘:", records[records.length-1].Open.toFixed(8),
        "收盘:", records[records.length-1].Close.toFixed(8))
}

/* 
策略使用说明：
1. 在FMZ平台创建新策略，复制此代码
2. 设置交易对为BTCUSDT，K线周期为1小时
3. 运行策略，观察日志输出
4. 将关键数据与Python回测结果对比

重点对比项目：
- 技术指标数值(SMA14, EMA14, RSI14)
- 交易信号时机和价格
- 最终收益率和交易次数
- 手续费总额

注意事项：
- 确保使用相同的历史数据时间范围
- 检查时区设置是否一致
- 验证手续费率设置
- 对比价格精度处理
*/