#!/usr/bin/python3
# -*- coding: utf-8 -*-
import pandas as pd
from utils.tools import scale_01
from utils.diff import add_diff



def signal(*args):
    # DzcciUpperSignal
    df = args[0]
    n = args[1]
    diff_num = args[2]
    factor_name = args[3]

    tp = df[['high', 'low', 'close']].sum(axis=1) / 3.
    ma = tp.rolling(n, min_periods=1).mean()
    md = (tp - ma).abs().rolling(n, min_periods=1).mean()
    cci = (tp - ma) / (1e-9 + 0.015 * md)
    cci_middle = pd.Series(cci).rolling(n, min_periods=1).mean()
    cci_upper = cci_middle + 2 * pd.Series(cci).rolling(n, min_periods=1).std()
    cci_ma = pd.Series(cci).rolling(max(1, int(n / 4)), min_periods=1).mean()

    signal = cci_ma - cci_upper
    df[factor_name] = scale_01(signal, n)
   
    if diff_num > 0:
        return add_diff(df, diff_num, factor_name)
    else:
        return df

