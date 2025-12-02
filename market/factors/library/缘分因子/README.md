# 缘分因子库使用指南

## 概述

本文件夹包含 340 个技术指标因子，这些因子最初使用 pandas/numpy 编写。为了与系统的增量计算架构兼容，提供了以下工具和方案。

## 当前状况

### 📊 因子统计
- **总因子数**: 340 个
- **中等复杂度** (4-8步): 99 个 (29%)
- **高复杂度** (>8步): 241 个 (71%)
- **可半自动转换**: 243 个 (71.5%)
- **需手动处理**: 97 个 (28.5%)

### 🔍 复杂度分类说明
- **中等**: 计算步骤较少，逻辑清晰，易于转换
- **复杂**: 多重嵌套计算，需要仔细分析后转换

## 解决方案

由于完全重写340个因子工作量巨大，我们提供 **三种使用方案**：

### 方案1: 轻量级包装器（推荐快速使用）

使用 `legacy_adapter.py` 将旧因子包装成新接口，虽然内部仍使用 pandas，但可以立即在系统中使用。

**优点**:
- ✅ 无需修改代码，立即可用
- ✅ 所有340个因子都能使用

**缺点**:
- ❌ 仍依赖 pandas/numpy
- ❌ 性能不如纯增量计算

**使用示例**:
```python
from market.factors.library.缘分因子.legacy_adapter import create_legacy_factor

# 创建RSI因子
rsi_factor = create_legacy_factor('Rsi', period=14, window_size=200)

# 在回测中使用
value = rsi_factor.calculate(symbol='BTCUSDT', market_data=kline_event)
```

### 方案2: 智能半自动转换

使用 `智能转换器.py` 分析因子并生成转换模板，然后手动完善计算逻辑。

**优点**:
- ✅ 提供转换框架，减少工作量
- ✅ 生成符合系统标准的代码
- ✅ 生成详细分析报告

**缺点**:
- ❌ 仍需手动完善计算逻辑
- ❌ 每个因子需要单独处理

**使用步骤**:
```bash
# 1. 运行智能转换器分析所有因子
cd /home/jovyan/work/lxk/quant/market/factors/library/缘分因子
python3 智能转换器.py

# 2. 查看分析报告
cat ../缘分因子_converted/conversion_report.md

# 3. 从简单因子开始转换，查看生成的模板
ls ../缘分因子_converted/

# 4. 手动完善计算逻辑
```

### 方案3: 完全手动重写（推荐重要因子）

参考 `sma.py`, `rsi.py`, `atr.py` 的标准格式，手动重写因子。

**优点**:
- ✅ 完全符合系统架构
- ✅ 性能最优 (O(1) 增量计算)
- ✅ 无依赖，易维护

**缺点**:
- ❌ 工作量大
- ❌ 需要深入理解因子逻辑

**适用场景**:
- 核心策略使用的关键因子
- 需要高性能实时计算的因子
- 需要长期维护的因子

## 推荐使用策略

### 阶段1: 快速验证 (使用方案1)
使用 `legacy_adapter` 快速验证哪些因子对你的策略有效：

```python
# 批量测试多个因子
factors_to_test = ['Rsi', 'Macd', 'Adx', 'Cci', 'Macd']
factor_instances = {}

for factor_name in factors_to_test:
    try:
        factor_instances[factor_name] = create_legacy_factor(
            factor_name,
            period=14,
            window_size=200,  # 保留200根K线用于计算
            update_interval=1  # 每个事件都更新
        )
    except Exception as e:
        print(f"无法加载 {factor_name}: {e}")

# 在回测中使用
for symbol in symbols:
    for factor_name, factor in factor_instances.items():
        value = factor.calculate(symbol, kline_event)
        print(f"{factor_name}: {value}")
```

### 阶段2: 优化核心因子 (使用方案3)
确定哪些因子最有效后，手动重写这些核心因子：

1. 找到最有效的5-10个因子
2. 参考标准格式手动重写
3. 实现 O(1) 增量计算
4. 彻底去除 pandas/numpy 依赖

**重写模板** (参考 `sma.py`):
```python
class YourFactor(BaseFactor):
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        # 初始化
        if symbol not in self._states:
            self._states[symbol] = {
                'prices': deque(maxlen=self.period),
                'sum': 0.0
            }

        state = self._states[symbol]

        # 增量更新
        if len(state['prices']) == self.period:
            state['sum'] -= state['prices'][0]

        state['prices'].append(market_data.close)
        state['sum'] += market_data.close

        # 返回结果
        return state['sum'] / len(state['prices'])
```

### 阶段3: 持续优化 (可选)
根据需要逐步转换其他因子。

## 工具说明

### 1. legacy_adapter.py
旧因子适配器，提供即插即用的解决方案。

**关键参数**:
- `window_size`: 保留多少条K线数据用于计算 (默认200)
- `update_interval`: 每N个事件重新计算一次 (默认1，每个事件都计算)

### 2. 智能转换器.py
分析因子并生成转换报告和代码模板。

**功能**:
- 分析因子复杂度
- 识别计算模式 (rolling mean, EMA, shift, diff等)
- 生成增量计算框架
- 输出详细报告

### 3. factor_converter.py
简单的批量转换工具 (基础版)。

## 因子列表速查

### 趋势类因子 (Trend)
- SMA系列: Ma, Dema, Tema, T3, Tma, Hma, Wma
- MACD系列: Macd, MacdVol, Macd_v2
- 移动平均: Ema, Kama, Vidya, Zlmacd

### 动量类因子 (Momentum)
- RSI系列: Rsi, Rsi_v2, Rsih, Rsimean, Rsis, Rsiv, Rsj
- MTM系列: Mtm, MtmBear, MtmBull, MtmHcm, MtmMax, MtmMean...
- 其他: Roc, Sroc, Cmo, Pmo, Tsi

### 波动率因子 (Volatility)
- Bolling系列: Bolling, BollingWidth, Bolling_v2/v3/v4
- ATR系列: Atr, AtrLower, AtrUpper, AtrPct, Atr_count
- 其他: Bbw, Cci, Dc, VixBw

### 成交量因子 (Volume)
- 成交量: Volume, VolumeStd, Vr, Vramt
- VWAP系列: Vwap, VwapBbw, VwapSignal, Vwapbias
- 其他: Obv, Cmf, Mfi, Emv, Nvi, Pvi

### 偏离度因子 (Bias)
- Bias系列: Bias, Bias36, BiasVol, Bias_v1/v2/v3/v4/v11/v13/v14
- 其他: BbiBias, TmaBias, Rbias

### 方向性因子 (Directional)
- ADX系列: Adx, AdxDi+, AdxDi-, Adxr, Adxr_v2
- 其他: Dmi, Vi, Vi+, Vi-, Arron

### 复合因子 (Composite)
- 振幅: ZhenFu, ZhenFuBear, ZhenFuBull, ZhenFuStd, ZhenFu_v2
- 涨跌幅: ZhangDieFu, ZhangDieFuAllHour, ZhangDieFuSkew, ZhangDieFuStd
- 其他: Ax10, Dbcd, Fisher, Pfe, Qstick

## 常见问题

### Q1: 为什么不能直接使用这些pandas因子?
A: 系统使用事件驱动的增量计算架构，需要 O(1) 时间复杂度的实时计算。pandas批量计算会导致性能问题和内存开销。

### Q2: legacy_adapter的性能如何?
A: 适配器会缓存最近的K线数据（默认200根），定期调用原函数计算。性能取决于 `window_size` 和 `update_interval` 参数。对于大多数场景足够使用。

### Q3: 我应该转换所有因子吗?
A: 不需要。建议先用适配器测试所有因子，找出最有效的5-10个，然后手动重写这些核心因子即可。

### Q4: 如何选择 window_size?
A: 根据因子的计算周期设置。例如，RSI(14) 建议至少 window_size=100，MACD(12,26,9) 建议 window_size=200。

### Q5: 转换后的因子如何测试?
A: 使用少量历史数据对比转换前后的因子值，确保计算结果一致。

## 下一步

1. **快速开始**: 尝试使用 `legacy_adapter` 运行几个因子
2. **阅读标准**: 仔细阅读 `sma.py`, `rsi.py`, `atr.py` 的实现
3. **选择因子**: 根据策略需要选择3-5个核心因子
4. **手动重写**: 参考标准格式重写核心因子
5. **性能测试**: 对比转换前后的性能和准确性

## 联系与支持

如有问题，请查看：
- 系统文档: `/home/jovyan/work/lxk/quant/README.md`
- 标准因子示例: `../sma.py`, `../rsi.py`, `../atr.py`
- 转换分析报告: `../缘分因子_converted/conversion_report.md`
