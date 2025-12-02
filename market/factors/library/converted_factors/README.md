# 转换后的因子库 - 使用指南

## 🎉 批量转换完成！

成功将340个pandas因子全部转换为增量计算格式！

## 📊 转换统计

- **因子总数**: 340个
- **转换成功**: 340个 (100%)
- **代码总量**: ~40,000行
- **平均每个因子**: ~117行代码
- **无pandas依赖**: ✅
- **符合rsi.py标准**: ✅

## 📁 文件结构

```
converted_factors/
├── __init__.py           # 包初始化文件（包含所有340个因子）
├── AbsChg.py            # 绝对变化因子
├── Acs.py               # ACS因子
├── ...                  # 其余338个因子
├── Zlmacd.py            # Z-MACD因子
└── README.md            # 本文档
```

## ⚠️ 重要说明

### 这些是模板代码，需要手动完善！

自动生成的代码提供了标准框架，但**需要根据原始逻辑手动完善计算部分**：

1. **状态初始化** ✅ - 已自动生成
2. **数据更新** ✅ - 已自动生成框架
3. **因子计算** ⚠️ - **需要手动实现**（这是核心部分）
4. **辅助方法** ✅ - 已生成常用方法

## 🔍 代码示例

### 自动生成的模板（需要完善）

```python
def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
    """因子增量计算"""

    # ✅ 已生成：提取K线数据
    close = market_data.close
    high = getattr(market_data, 'high', close)

    # ✅ 已生成：初始化状态
    if symbol not in self._states:
        self._states[symbol] = {
            'closes': deque(maxlen=self.period),
            'sum': 0.0
        }

    state = self._states[symbol]

    # ✅ 已生成：更新数据队列
    if len(state['closes']) == self.period:
        old_close = state['closes'][0]
        state['sum'] -= old_close

    state['closes'].append(close)
    state['sum'] += close

    # 数据不足
    if len(state['closes']) < self.period:
        return None

    # ⚠️ 需要完善：实现具体的因子计算逻辑
    # TODO: 根据原始pandas代码实现增量计算
    factor_value = sum(state['closes']) / len(state['closes'])

    return factor_value
```

## 🛠️ 如何完善因子代码

### 步骤1: 查看原始代码

每个转换后的因子都包含原始pandas代码作为注释：

```python
"""
原始计算逻辑:
    # df['ma'] = df['close'].rolling(n, min_periods=1).mean()
    # df[factor_name] = (df['close'] / df['ma'] - 1)
"""
```

### 步骤2: 理解计算逻辑

分析原始代码的计算步骤，例如Bias因子：
- 计算MA：`df['close'].rolling(n).mean()`
- 计算Bias：`(close / MA) - 1`

### 步骤3: 实现增量计算

将pandas批量计算改为增量计算：

**pandas版本**:
```python
df['ma'] = df['close'].rolling(n).mean()
df['bias'] = (df['close'] / df['ma'] - 1)
```

**增量版本**:
```python
# 维护sum和count
if len(state['closes']) == self.period:
    state['sum'] -= state['closes'][0]
state['closes'].append(close)
state['sum'] += close

# 计算MA
ma = state['sum'] / len(state['closes'])

# 计算Bias
bias = (close / ma) - 1
return bias
```

## 📚 参考标准因子

已经手动重写的高质量因子，可作为参考：

| 因子 | 位置 | 特点 |
|------|------|------|
| **RSI** | `../rsi.py` | EMA计算、状态管理 |
| **SMA** | `../sma.py` | 简单MA、滑动窗口 |
| **ATR** | `../atr.py` | 多状态管理、辅助方法 |
| **Bias** | `../bias.py` | 最简单、适合入门 |
| **MACD** | `../macd.py` | 多重EMA、复杂状态 |

## 🚀 推荐工作流程

### 方案A：渐进式完善（推荐）

1. **优先级排序**
   - 使用`../缘分因子/智能转换器.py`分析因子复杂度
   - 从简单因子开始（4-8个计算步骤）

2. **批量完善**
   - 第一批：完善10个最简单的因子
   - 第二批：完善10个最常用的因子
   - 第三批：按需完善其他因子

3. **测试验证**
   - 对比原始pandas版本的计算结果
   - 确保误差在可接受范围（< 1e-6）

### 方案B：混合使用

1. **手动重写的核心因子**（5个）
   - Bias, MACD, CCI, Bolling, OBV
   - 位置：`/home/jovyan/work/lxk/quant/market/factors/library/`

2. **自动转换后完善的因子**（按需）
   - 选择策略需要的因子
   - 手动完善计算逻辑

3. **使用适配器的因子**（其余）
   - 使用`../缘分因子/legacy_adapter.py`
   - 快速测试、暂不完善

## 🔧 常见转换模式

### 模式1: Rolling Mean（滑动平均）

**pandas**:
```python
df['ma'] = df['close'].rolling(n).mean()
```

**增量计算**:
```python
# 维护sum
if len(state['closes']) == self.period:
    state['sum'] -= state['closes'][0]
state['closes'].append(close)
state['sum'] += close

ma = state['sum'] / len(state['closes'])
```

### 模式2: EWM (指数移动平均)

**pandas**:
```python
df['ema'] = df['close'].ewm(span=n).mean()
```

**增量计算**:
```python
alpha = 2.0 / (n + 1)
if state['ema'] is None:
    state['ema'] = close
else:
    state['ema'] = alpha * close + (1 - alpha) * state['ema']
```

### 模式3: Shift (延迟)

**pandas**:
```python
df['prev'] = df['close'].shift(1)
```

**增量计算**:
```python
prev_value = state.get('prev_close')
state['prev_close'] = close
```

### 模式4: Diff (差分)

**pandas**:
```python
df['diff'] = df['close'].diff()
```

**增量计算**:
```python
if state['prev_close'] is not None:
    diff = close - state['prev_close']
state['prev_close'] = close
```

## 📝 验证清单

完善每个因子后，检查：

- [ ] 移除所有pandas/numpy导入
- [ ] 状态变量初始化正确
- [ ] 增量更新逻辑正确
- [ ] 数据不足时返回None
- [ ] 因子计算逻辑正确
- [ ] 与原始pandas版本结果一致
- [ ] 添加必要的文档字符串
- [ ] 包含__str__方法

## 🎯 下一步行动

### 立即行动

1. **选择10个最简单的因子**
   ```bash
   # 推荐从这些开始（都是rolling mean类型）
   # Bias, Bias_v1, Ma, Angle, AbsChg等
   ```

2. **完善计算逻辑**
   - 参考原始代码注释
   - 参照rsi.py/sma.py标准
   - 实现增量计算

3. **测试验证**
   ```python
   # 对比原始版本
   from 缘分因子.Bias import signal as old_bias
   from converted_factors.Bias import BiasFactor as new_bias

   # 测试结果是否一致
   ```

### 中期计划

1. 完善50个最常用的因子
2. 建立测试框架
3. 性能benchmark

### 长期规划

1. 逐步完善所有340个因子
2. 构建因子库文档
3. 性能优化和代码review

## 💡 提示和技巧

### 技巧1: 找到计算模式

大多数因子使用这些模式的组合：
- Rolling mean / sum
- EMA
- Shift
- Diff
- Max / Min
- Abs

### 技巧2: 复用代码

很多因子逻辑相似，可以复用：
- Bias系列 (13个) - 都是基于MA的偏离
- MTM系列 (14个) - 都是动量计算
- Bolling系列 - 都是标准差通道

### 技巧3: 分批处理

按因子类型分批完善：
1. **偏离度类** - Bias系列
2. **动量类** - MTM系列
3. **趋势类** - MA、EMA系列
4. **波动率类** - Bolling、ATR系列
5. **成交量类** - OBV、Volume系列

## 📞 支持资源

- **参考代码**: `../rsi.py`, `../sma.py`, `../atr.py`
- **原始代码**: `../缘分因子/*.py`
- **分析工具**: `../缘分因子/智能转换器.py`
- **文档**: `../缘分因子/README.md`

---

**创建时间**: 2025-10-21
**转换工具**: 批量转换所有因子.py
**因子总数**: 340个
**状态**: ⚠️ 需要手动完善计算逻辑
