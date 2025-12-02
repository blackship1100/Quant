#!/usr/bin/python3
# -*- coding: utf-8 -*-

import pandas as pd
import numpy as np
import talib
from utils.diff import add_diff, eps


def signal(*args):
    # VAO 指标
    df = args[0]
    n = args[1]
    diff_num = args[2]
    factor_name = args[3]

    """
    # VAO 指标
    WEIGHTED_VOLUME=VOLUME*(CLOSE-(HIGH+LOW)/2) 
    VAO=REF(VAO,1)+WEIGHTED_VOLUME
    N1=10
    N2=30
    VAO_MA1=MA(VAO,N1) 
    VAO_MA2=MA(VAO,N2)

    VAO 与 PVT 类似，都综合考虑成交量和价格,以价格的变化为权重对成交量进行加权。
    但是 PVT 考虑的是两天的价格变化率，而 VAO 考虑的是日内的价格。
    当 VAO 的短期均线上穿 VAO 的长期均线时，做多;反之做空。
    """

    df['WV'] = df['volume'] * (df['close'] - 0.5 * df['high'] - 0.5 * df['low'])
    df['VAO'] = df['WV'] + df['WV'].shift(1)
    df['VAO_MA1'] = df['VAO'].rolling(n, min_periods=1).mean()
    df['VAO_MA2'] = df['VAO'].rolling(3 * n, min_periods=1).mean()
    df['VAO_2'] = df['VAO_MA1'] - df['VAO_MA2']

    # 去量纲
    df[factor_name] = df['VAO_2'] / df['VAO_2'].rolling(n, min_periods=1).mean()

    if diff_num > 0:
        return add_diff(df, diff_num, factor_name)
    else:
        return df
