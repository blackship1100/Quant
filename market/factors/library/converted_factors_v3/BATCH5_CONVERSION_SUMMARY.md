# 第五批因子转换总结

## 转换统计

- **列表中的因子总数**: 30个
- **实际存在的因子**: 24个
- **成功转换**: 24个 (100%)
- **跳过因子**: 0个
- **不存在的因子**: 6个

## 不存在的因子

以下因子在第五批列表中但不存在于源目录:
1. Sema
2. Smio  
3. Srdm
4. Taema
5. AdxDi+mean
6. AdxDi-mean

注：实际转换了AdxDi+和AdxDi-，它们可能是列表中AdxDi+mean和AdxDi-mean的基础版本。

## 转换模式分类

### EWM模式因子 (3个)

使用指数加权移动平均进行平滑计算：

| 因子名 | 独特特征 |
|--------|----------|
| **MagicCci_v2** | 三重EWM平滑计算修正CCI指标，分别对high/low/close做EWM，计算典型价格tp=(hma+lma+cma)/3，再对tp和abs_diff做EWM |
| **MarketPl** | EWM平滑计算平均持仓成本，quote_volume_ema/volume_ema，收盘价相对成本的偏离度 |
| **T3** | Tillson T3三重指数平滑，va=0.5系数，六层EWM嵌套(ema→ema_ema→T1→T1_ema→T1_ema_ema→T2→T2_ema→T2_ema_ema→T3) |

### ROLLING模式因子 (19个)

使用deque维护固定窗口计算：

| 因子名 | 独特特征 |
|--------|----------|
| **Adx+mtm** | ADX的DI+指标与价格动量的乘积，计算PDM/TR_sum * MTM |
| **Adx-mtm** | ADX的DI-指标与价格动量的乘积，计算NDM/TR_sum * MTM |
| **AdxDi+** | ADX的正向方向指标DI+，PDM/TR |
| **AdxDi-** | ADX的负向方向指标DI-，NDM/TR |
| **Amv** | 成交量加权价格移动平均，AMOV=volume*(open+close)/2，AMV1=SUM(AMOV)/SUM(volume)，再做Min-Max归一化到0-1 |
| **Ar** | 人气指标，100 * SUM(high-open, n) / SUM(open-low, n) |
| **ArbrAr** | ARBR的AR部分，人气指标，SUM(HO)/SUM(OL)*100 |
| **ArbrBr** | ARBR的BR部分，意愿指标，SUM(HC)/SUM(CL)*100，使用前收盘价 |
| **Atr_count** | 统计价格突破ATR通道的次数，upper=middle+2*ATR，lower=middle-2*ATR，统计close>upper或<lower的次数 |
| **AtrPct** | ATR的n期变化率，atr.pct_change(n) |
| **Ax10** | 综合因子：mtm_mean * wd_atr * taker_buy_mean * 1e8，包含动量、波动率、主动买入三个维度，使用7个deque |
| **Bias36** | MA(close,3)-MA(close,6)的差值减去其均值，再做Min-Max归一化 |
| **Bias36ma** | MA(close,3)-MA(close,6)的差值的n期移动平均 |
| **BiasCubic_v2** | 三周期bias相乘再乘以成交量比率，使用n/2、n、2n三个周期 |
| **Bias_v1** | 基础bias的移动平均，MA((close/MA-1), n) |
| **Bias_v13** | 快慢均线偏离度的移动平均，MA((MA_fast/MA_slow-1), n) |
| **Bias_v14** | 快慢均线偏离度乘以成交量比率的移动平均 |
| **Bias_v3** | 对数bias，log(close/MA)/0.03进行归一化 |
| **Bias_v4** | 典型价格bias，ts=(high+low+close)/3，ts/MA(ts)-1 |

### MIXED模式因子 (4个)

结合EWM和ROLLING或其他特殊计算：

| 因子名 | 独特特征 |
|--------|----------|
| **MarketPl_v2** | 根据avg_p位置动态选择成本计算方式，如果low<=avg_p<=high则用EWM成本，否则用cost_ema |
| **MtmVolMean** | deque存储n期历史数据+EWM平滑，结合价格动量和成交量动量，两者都做EWM平滑后相乘 |
| **Ppo_v1** | 双EWM(周期N1和N2=2*N1)+deque存储历史+动量乘积计算，PPO=(ema_1/ema_1.shift-1)*abs(ema_2/ema_2.shift-1) |
| **Bias_v2** | 线性回归+EMA平滑+成交量加权，对close做线性回归得到new_close，再EMA平滑，close_adj=(high+low)/2*volume |

## 特殊处理说明

### 1. 最复杂因子
**Ax10**: 涉及7个deque缓冲区，多步骤计算：
- ts_buffer: 存储(high+low)/2
- close_ma_buffer: 存储ts的移动平均
- mtm_buffer: 存储动量
- tr_buffer: 存储真实波动范围
- close_buffer: 存储收盘价
- volume_buffer: 存储成交量
- taker_buy_ma_buffer: 存储主动买入比例

### 2. 最深层嵌套
**T3**: 六层EWM嵌套，va=0.5作为平滑系数：
```
close → ema → ema_ema → T1 → T1_ema → T1_ema_ema → T2 → T2_ema → T2_ema_ema → T3
```

### 3. 唯一使用高级数学函数的因子
- **Bias_v2**: 唯一使用numpy线性回归的因子
- **Bias_v3**: 唯一使用对数变换(math.log)的因子

### 4. 归一化处理
- **Amv**: Min-Max归一化到0-1
- **Bias36**: Min-Max归一化到0-1
- **Bias_v3**: 对数除以0.03进行归一化

### 5. 动态逻辑选择
**MarketPl_v2**: 根据avg_p与high/low的位置关系，动态选择两种不同的成本计算方式

## 保留的独特常量

| 因子 | 常量 | 用途 |
|------|------|------|
| T3 | va = 0.5 | Tillson T3的平滑系数 |
| Ar/ArbrAr | 100 | 百分比缩放 |
| ArbrBr | 100 | 百分比缩放 |
| Atr_count | 2 | ATR通道宽度系数 |
| Bias_v3 | 0.03 | 对数归一化系数 |
| Ax10 | 100000000 (1e8) | 结果放大系数 |
| Bias36 | 3, 6 | 快慢均线周期 |
| BiasCubic_v2 | n/2, n, 2n | 三个不同周期 |
| Bias_v13/v14 | n/2, n | 快慢均线周期 |

## 边界情况处理

所有因子都实现了以下边界处理：
1. **除零保护**: 在所有除法操作前检查分母是否为0
2. **None返回**: 历史数据不足时返回None
3. **异常处理**: Bias_v2的线性回归和Bias_v3的对数计算都有try-except保护

## 数据依赖关系

### 基础OHLCV数据
- Open: MarketPl_v2, Amv, Ar, ArbrAr, Ax10
- High: 大部分因子
- Low: 大部分因子  
- Close: 所有因子
- Volume: Amv, Bias_v2, Ax10

### 扩展数据
- quote_volume: MarketPl, MarketPl_v2, MtmVolMean, Ax10, BiasCubic_v2, Bias_v14
- taker_buy_quote_asset_volume: Ax10

## 性能特征

### 内存占用 (按deque数量)
- 高 (5+个deque): Ax10(7), Adx+mtm(4), Adx-mtm(4)
- 中 (2-4个deque): BiasCubic_v2(5), Bias_v2(3), MtmVolMean(4), Ppo_v1(4)
- 低 (1-2个deque): 大部分Bias系列, Ar系列

### 计算复杂度
- 高: Ax10(多步骤), T3(六层嵌套), Bias_v2(线性回归)
- 中: ADX系列, BiasCubic_v2
- 低: 简单的MA和EMA类

## 测试建议

1. **基础功能测试**: 验证每个因子的计算结果与pandas版本一致
2. **边界测试**: 测试除零、空值、极端值情况
3. **性能测试**: 对比增量计算vs批量计算的性能差异
4. **内存测试**: 监控长时间运行的内存占用
5. **特殊因子测试**:
   - Bias_v2: 验证线性回归计算正确性
   - Bias_v3: 验证对数变换不会出现负数或无穷大
   - T3: 验证六层嵌套的正确性
   - Ax10: 验证多个deque的同步更新

## 转换完成时间

转换日期: 2025-10-23
转换批次: 第五批
转换因子数: 24/24 (100%)

---
*本文档由Claude自动生成*
