#!/usr/bin/env python3
"""
LightGBM 机器学习量化交易框架

基于现有回测框架，集成LightGBM机器学习算法，用于多因子选股和策略优化

目录结构：
- data/: 数据预处理和特征工程
- models/: LightGBM模型训练和预测
- features/: 特征工程和因子处理
- strategies/: ML策略实现
- experiments/: 实验和调参
- utils/: 工具函数
- configs/: 配置文件
- results/: 实验结果
"""

__version__ = "1.0.0"
__author__ = "Quant ML Framework"

from .data import *
from .models import *
from .features import *
from .strategies import *