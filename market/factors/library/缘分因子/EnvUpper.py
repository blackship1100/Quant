#!/usr/bin/python3
# -*- coding: utf-8 -*-

from utils.tools import scale_01
from utils.diff import add_diff



def signal(*args):
    # EnvUpper
    df = args[0]
    n = args[1]
    diff_num = args[2]
    factor_name = args[3]

    upper = (1 + 0.05) * df['close'].rolling(n, min_periods=1).mean()

    signal = upper
    df[factor_name] = scale_01(signal, n)

    if diff_num > 0:
        return add_diff(df, diff_num, factor_name)
    else:
        return df
