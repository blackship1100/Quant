#!/usr/bin/python3
# -*- coding: utf-8 -*-

import numpy  as np
import pandas as pd
import talib as ta
from utils.diff import add_diff, eps


def signal(*args):
    # Vr
    df = args[0]
    n  = args[1]
    diff_num = args[2]
    factor_name = args[3]

    '''
    N=40 
    AV=IF(CLOSE>REF(CLOSE,1),VOLUME,0) 
    BV=IF(CLOSE<REF(CLOSE,1),VOLUME,0) 
    CV=IF(CLOSE=REF(CLOSE,1),VOLUME,0) 
    AVS=SUM(AV,N)
    BVS=SUM(BV,N)
    CVS=SUM(CV,N) 
    VR=(AVS+CVS/2)/(BVS+CVS/2)
    
    VR 用过去 N 日股价上升日成交量与下降日成交量的比值来衡量多空力量对比。当 VR 小于 70 时，表示市场较为低迷; 上穿 70 时表示市场可能有好转;
    上穿 250 时表示多方力量压倒空方力量。当 VR>300 时，市场可能过热、买方力量过强，下穿 300 表明市场可能要反转。 如果 VR 上穿 250，则产生买入信号; 
    如果 VR 下穿 300，则产生卖出信号。
    '''

    av = np.where(df['close'] > df['close'].shift(1), df['volume'], 0)
    bv = np.where(df['close'] < df['close'].shift(1), df['volume'], 0)
    _cv = np.where(df['close'] == df['close'].shift(1), df['volume'], 0)

    avs = pd.Series(av).rolling(n, min_periods=1).sum()
    bvs = pd.Series(bv).rolling(n, min_periods=1).sum()
    cvs = pd.Series(_cv).rolling(n, min_periods=1).sum()

    signal = (avs + 0.5 * cvs) / (eps + bvs + 0.5 * cvs)

    df[factor_name] = pd.Series(signal)

    if diff_num > 0:
        return add_diff(df, diff_num, factor_name)
    else:
        return df
