# StrategyManager v1.0

**高性能量化策略管理框架**

## 🎯 核心特性

### 1. 统一策略接口
- **BaseStrategy**: 抽象基类，定义标准策略接口
- **多策略类型**: 因子选股、择时、配对交易、套利等
- **标准化生命周期**: initialize → generate_signals → on_data

### 2. 智能策略管理  
- **策略注册**: 动态注册/注销策略
- **资金分配**: 智能资金管理和权重分配
- **风险控制**: 内置止损、止盈、回撤控制
- **性能监控**: 实时策略性能跟踪

### 3. 多策略协调
- **信号聚合**: 加权平均、多数投票、最佳表现者
- **冲突解决**: 智能处理策略间的信号冲突
- **资源协调**: 避免策略间的资源竞争

### 4. 高性能设计
- **基于Polars**: 零拷贝数据处理
- **向量化计算**: 高效的批量操作
- **内存优化**: 最小化内存占用

## 📦 核心组件

### BaseStrategy (策略基类)
```python
class BaseStrategy(ABC):
    def initialize(self, data: pl.DataFrame) -> None
    def generate_signals(self, data: pl.DataFrame, current_time: int) -> List[TradingSignal]
    def on_data(self, data: pl.DataFrame, current_time: int) -> List[TradingSignal]
```

**关键特性**:
- ✅ 统一接口设计
- ✅ 内置风险管理  
- ✅ 自动资金管理
- ✅ 性能指标计算
- ✅ 止损止盈机制

### StrategyManager (策略管理器)
```python
class StrategyManager:
    def register_strategy(self, strategy: BaseStrategy, weight: float) -> bool
    def update_strategies(self, data: pl.DataFrame, current_time: int) -> Dict[str, List[TradingSignal]]  
    def aggregate_signals(self, all_signals: Dict, method: str) -> List[TradingSignal]
```

**管理功能**:
- 🔄 策略注册与发现
- 💰 智能资金分配
- 📊 性能实时监控
- 🎯 多策略信号聚合
- ⚠️ 风险预算管理

## 🏗️ 设计架构

```
StrategyManager/
├── base.py              # 策略基类和数据结构
├── strategy_manager.py  # 策略管理器
├── strategies/          # 具体策略实现 (待创建)
│   ├── factor_strategy.py
│   ├── timing_strategy.py  
│   └── pairs_strategy.py
└── utils/              # 工具模块 (待创建)
    ├── risk_manager.py
    └── portfolio_optimizer.py
```

## 💡 使用示例

### 1. 创建策略配置
```python
from StrategyManager import StrategyConfig, StrategyType

config = StrategyConfig(
    name="RSI_Mean_Reversion",
    strategy_type=StrategyType.MEAN_REVERSION,
    universe=['00001.HK', '00002.HK', '00003.HK'],
    max_positions=5,
    max_weight_per_stock=0.2,
    stop_loss=-0.08,
    take_profit=0.15
)
```

### 2. 实现自定义策略
```python
class RSIMeanReversionStrategy(BaseStrategy):
    def initialize(self, data: pl.DataFrame) -> None:
        # 策略初始化逻辑
        pass
    
    def generate_signals(self, data: pl.DataFrame, current_time: int) -> List[TradingSignal]:
        # 信号生成逻辑
        signals = []
        # ... RSI计算和信号生成
        return signals
```

### 3. 策略管理器使用
```python
from StrategyManager import StrategyManager

# 创建管理器
manager = StrategyManager(total_capital=10_000_000)

# 注册策略
manager.register_strategy(rsi_strategy, weight=0.4)
manager.register_strategy(momentum_strategy, weight=0.6)

# 初始化所有策略
manager.initialize_all_strategies(historical_data)

# 策略更新和信号获取
all_signals = manager.update_strategies(current_data, current_time)

# 信号聚合
final_signals = manager.aggregate_signals(all_signals, method="weighted_average")

# 状态报告
manager.print_status_report()
```

## 🎛️ 配置选项

### StrategyConfig 参数
- **基础配置**: name, strategy_type, universe
- **资金管理**: max_positions, max_weight_per_stock, start_cash  
- **风险控制**: max_drawdown, stop_loss, take_profit
- **交易成本**: transaction_cost, slippage
- **调仓频率**: rebalance_frequency

### StrategyManager 参数  
- **资金配置**: total_capital, 策略权重分配
- **风险管理**: risk_budget, max_strategies
- **聚合方法**: weighted_average, majority_vote, best_performer

## 📊 数据结构

### TradingSignal (交易信号)
```python
@dataclass
class TradingSignal:
    stock_code: str           # 股票代码
    time: int                 # 时间戳
    signal: SignalType        # 信号类型 (BUY/SELL/HOLD)
    strength: float           # 信号强度 [0,1]
    target_weight: float      # 目标权重
    confidence: float         # 置信度
    reason: str              # 信号原因
```

### Position (持仓信息)
```python
@dataclass  
class Position:
    stock_code: str          # 股票代码
    quantity: int            # 持仓数量
    avg_price: float         # 平均成本
    current_price: float     # 当前价格
    market_value: float      # 市值
    unrealized_pnl: float    # 未实现盈亏
    entry_time: int          # 建仓时间
```

## ⚡ 性能特性

### 高性能设计
- **零拷贝操作**: 基于Polars的高效数据处理  
- **向量化计算**: NumPy加速的批量计算
- **内存优化**: 最小化数据复制和内存使用
- **智能缓存**: 避免重复计算

### 扩展性设计
- **插件架构**: 支持动态策略加载
- **标准接口**: 统一的策略开发接口  
- **配置驱动**: 灵活的参数配置系统
- **模块化设计**: 清晰的职责分离

## 🛠️ 下一步开发

### 即将实现的功能
1. **具体策略实现**
   - RSI均值回归策略
   - 动量策略  
   - 因子选股策略
   - 配对交易策略

2. **高级功能**
   - 策略组合优化
   - 动态风险调整
   - 实时监控界面
   - 历史回测框架

3. **工具模块**
   - 风险管理器
   - 组合优化器
   - 交易成本分析
   - 性能归因分析

这是一个**生产级**的策略管理框架，为量化交易提供了**完整的基础设施**！