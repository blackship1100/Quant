#!/usr/bin/env python3
"""
50个自研精选指标因子库

包含从TradingView Pine Script转换而来的50个技术指标因子
每个因子都继承自BaseFactor，实现增量计算

使用示例：
    from market.factors.library.50因子 import MultiEMA

    factor = MultiEMA(name="multi_ema")
    value = factor.calculate(symbol, kline_event)
"""

# 导入所有因子
from .multi_ema import MultiEMA
from .volume_histogram import VolumeHistogram
from .macd_cross import MACDCross
from .rsi_divergence import RSIDivergence
from .std_channel import StdChannel
from .atr_channel import ATRChannel
from .volatility_indicator import VolatilityIndicator
from .support_resistance import SupportResistance
from .bbi_bull_bear import BBIBullBear
from .dmi_directional import DMIDirectional
from .dual_cci import DualCCI
from .ema_dual_channel import EMADualChannel
from .force_index import ForceIndex
from .heikin_ashi_sr import HeikinAshiSR
from .ichimoku_cloud import IchimokuCloud
from .kdj_cross import KDJCross
from .macd_fast import MACDFast
from .macd_divergence import MACDDivergence
from .mfi_divergence import MFIDivergence
from .obv_ema import OBVEMA
from .obv_zones import OBVZones
from .double_bottom_ema import DoubleBottomEMA
from .bias_triple import BiasTriple
from .nine_turn_sequence import NineTurnSequence
from .ten_finger_resonance import TenFingerResonance
from .williams_r import WilliamsR
from .ema_cloud_color import EMACloudColor
from .turtle_trading import TurtleTrading
from .dpo_color import DPOColor
from .ema_dpo import EMADPO
from .guppy_mma import GuppyMMA
from .rsi_divergence_pro import RSIDivergencePro
from .us_market_heatmap import USMarketHeatmap
from .oops_atr import OOPSATR
from .macd_daily_weekly import MACDDailyWeekly
from .ttm_squeeze import TTMSqueeze
from .ema_group_sr import EMAGroupSR
from .chandelier_exit import ChandelierExit
from .central_support import CentralSupport
from .high_low_points import HighLowPoints
from .normalized_supertrend import NormalizedSupertrend
from .trend_indicator import TrendIndicator
from .oscillator_indicator import OscillatorIndicator
from .target_range import TargetRange
from .sentiment_wave import SentimentWave
from .rsi_heatmap import RSIHeatmap
from .mfi_rsi_mom_trend import MFIRSIMOMTrend
from .momentum_indicator import MomentumIndicator
from .bull_bear_line import BullBearLine
from .abcd_patterns import ABCDPatterns

# 导出列表
__all__ = [
    'MultiEMA',  # 混合均线
    'VolumeHistogram',  # 成交量柱状图
    'MACDCross',  # MACD金死叉
    'RSIDivergence',  # RSI背离
    'StdChannel',  # 标准差通道
    'ATRChannel',  # ATR通道
    'VolatilityIndicator',  # 波动率指标
    'SupportResistance',  # 压力支撑位
    'BBIBullBear',  # BBI多空指标
    'DMIDirectional',  # DMI动向指标
    'DualCCI',  # 双CCI指标
    'EMADualChannel',  # EMA双通道
    'ForceIndex',  # Force Index强力指数
    'HeikinAshiSR',  # Heikin Ashi平均K线支撑压力版
    'IchimokuCloud',  # 一目均衡表
    'KDJCross',  # KDJ随机指标金死叉
    'MACDFast',  # MACD快速版
    'MACDDivergence',  # MACD背离版
    'MFIDivergence',  # MFI背离版
    'OBVEMA',  # OBV均线版
    'OBVZones',  # OBV正负区域版
    'DoubleBottomEMA',  # W双底EMA支撑阻力版
    'BiasTriple',  # 乖离率三线版
    'NineTurnSequence',  # 九转序列
    'TenFingerResonance',  # 十指共振指标
    'WilliamsR',  # 威廉指标
    'EMACloudColor',  # EMA云变色版
    'TurtleTrading',  # 海龟交易法
    'DPOColor',  # DPO正负值变色版
    'EMADPO',  # EMA均线DPO
    'GuppyMMA',  # 顾比均线指标
    'RSIDivergencePro',  # RSI背离PRO版
    'USMarketHeatmap',  # 美股大盘热力图
    'OOPSATR',  # OOPS形态ATR版
    'MACDDailyWeekly',  # MACD日周期共振版
    'TTMSqueeze',  # TTM挤压指标
    'EMAGroupSR',  # 均线群支撑压力指标
    'ChandelierExit',  # 吊灯移动出场指标
    'CentralSupport',  # 中枢支撑指标
    'HighLowPoints',  # 最高最低点位
    'NormalizedSupertrend',  # 标准化超趋势振荡器
    'TrendIndicator',  # 趋势指标
    'OscillatorIndicator',  # 振荡器指标
    'TargetRange',  # 目标范围
    'SentimentWave',  # 情绪波动
    'RSIHeatmap',  # RSI热力图
    'MFIRSIMOMTrend',  # MFI + RSI + MOM多空趋势
    'MomentumIndicator',  # Momentum指标
    'BullBearLine',  # 多空分界线
    'ABCDPatterns',  # ABCD Patterns
]

# 因子数量
FACTOR_COUNT = 50

# 因子说明
FACTOR_DESCRIPTIONS = {
    'MultiEMA': '混合均线',
    'VolumeHistogram': '成交量柱状图',
    'MACDCross': 'MACD金死叉',
    'RSIDivergence': 'RSI背离',
    'StdChannel': '标准差通道',
    'ATRChannel': 'ATR通道',
    'VolatilityIndicator': '波动率指标',
    'SupportResistance': '压力支撑位',
    'BBIBullBear': 'BBI多空指标',
    'DMIDirectional': 'DMI动向指标',
    'DualCCI': '双CCI指标',
    'EMADualChannel': 'EMA双通道',
    'ForceIndex': 'Force Index强力指数',
    'HeikinAshiSR': 'Heikin Ashi平均K线支撑压力版',
    'IchimokuCloud': '一目均衡表',
    'KDJCross': 'KDJ随机指标金死叉',
    'MACDFast': 'MACD快速版',
    'MACDDivergence': 'MACD背离版',
    'MFIDivergence': 'MFI背离版',
    'OBVEMA': 'OBV均线版',
    'OBVZones': 'OBV正负区域版',
    'DoubleBottomEMA': 'W双底EMA支撑阻力版',
    'BiasTriple': '乖离率三线版',
    'NineTurnSequence': '九转序列',
    'TenFingerResonance': '十指共振指标',
    'WilliamsR': '威廉指标',
    'EMACloudColor': 'EMA云变色版',
    'TurtleTrading': '海龟交易法',
    'DPOColor': 'DPO正负值变色版',
    'EMADPO': 'EMA均线DPO',
    'GuppyMMA': '顾比均线指标',
    'RSIDivergencePro': 'RSI背离PRO版',
    'USMarketHeatmap': '美股大盘热力图',
    'OOPSATR': 'OOPS形态ATR版',
    'MACDDailyWeekly': 'MACD日周期共振版',
    'TTMSqueeze': 'TTM挤压指标',
    'EMAGroupSR': '均线群支撑压力指标',
    'ChandelierExit': '吊灯移动出场指标',
    'CentralSupport': '中枢支撑指标',
    'HighLowPoints': '最高最低点位',
    'NormalizedSupertrend': '标准化超趋势振荡器',
    'TrendIndicator': '趋势指标',
    'OscillatorIndicator': '振荡器指标',
    'TargetRange': '目标范围',
    'SentimentWave': '情绪波动',
    'RSIHeatmap': 'RSI热力图',
    'MFIRSIMOMTrend': 'MFI + RSI + MOM多空趋势',
    'MomentumIndicator': 'Momentum指标',
    'BullBearLine': '多空分界线',
    'ABCDPatterns': 'ABCD Patterns',
}
