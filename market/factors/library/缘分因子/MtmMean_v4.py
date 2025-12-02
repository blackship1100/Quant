#!/usr/bin/python3
# -*- coding: utf-8 -*-

import numpy  as np
import pandas as pd
import talib as ta
from utils.diff import add_diff, eps


def signal(*args):
    # MtmMean 指标
    df = args[0]
    n = args[1]
    diff_num = args[2]
    factor_name = args[3]
    df['mtm'] = df['close'] / df['close'].shift(n) - 1

    #判断df['mtm']是否全为Na，是的话则给因子赋值nan并返回
    if df['mtm'].isnull().all():
        df[factor_name] = np.nan
        return df

    df[factor_name] = ta.LINEARREG(df['mtm'], timeperiod=n)
    
    if diff_num > 0:
        return add_diff(df, diff_num, factor_name)
    else:
        return df
