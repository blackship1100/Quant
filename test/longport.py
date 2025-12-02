from datetime import datetime, date
from longport.openapi import QuoteContext, Config, Period, AdjustType, TradeSession, TradeSessions
import inspect


print("TradeSessions 可用值:")
print([attr for attr in dir(TradeSessions) if not attr.startswith('__')])

print("TradeSession 可用值:")  
print([attr for attr in dir(TradeSession) if not attr.startswith('__')])

config = Config(
    enable_overnight = True,
    app_key = "a64cc0469ebdae32723bb918f610b5ea",
    app_secret = "9cc79cf605f914339ab48d216aa0c03cb1140406128a5f996c2e32ffde108fcb",
    access_token = "m_eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJsb25nYnJpZGdlIiwic3ViIjoiYWNjZXNzX3Rva2VuIiwiZXhwIjoxNzYwMTYxMDUyLCJpYXQiOjE3NTIzODUwNDgsImFrIjoiYTY0Y2MwNDY5ZWJkYWUzMjcyM2JiOTE4ZjYxMGI1ZWEiLCJhYWlkIjoyMDg5NDAxMSwiYWMiOiJsYl9wYXBlcnRyYWRpbmciLCJtaWQiOjIwNzc5NzU0LCJzaWQiOiJmQVJDWXQvMkJ2aWtnV3hwYlVQQ0tnPT0iLCJibCI6MywidWwiOjAsImlrIjoibGJfcGFwZXJ0cmFkaW5nXzIwODk0MDExIn0.mWLEWNAGuUYfwfIRrcwuciQxiZsgdt7rv1rSTnZ-ITRAxN69eKQfQaD4ezecOQu89zRLO4R9HV60qqd5StcdQ6OIq5e7nndKx6oGt4lKgVm__R-69RPtDfncnOjm8cpqa3yS3Cyxqxlp5HOyYlZTIuw3gL_MjfkpDD5eaaD2sWBdDl-tdtiT9cxja1couINi4gAsSgM_nvdNEglhejneZiQuppNuUerAjX1DrhJ41dl-ttvkAa5n0l8bKt1Dbu5jfxzHkWzxynHzo4zet_rnFPjffTo1uGYF_D8pHXtuS_Sy0rIBG2nH6yFQ4cOjT65gqZSQjrzxF6IejRtMavL09seGfHs9hAQB1ywyImvxzw-W_2sckszjmtBuemJ8H9lq6ihjaC-rbJp02s7iEsTID8fD3_oYCOUUY1pPbLsYqsnmYbxQ2w7sF2elx412wTTDCrfQjKF0_M-nFbFmgJJtwCtTl5e1KfRYSy6IaygqRTWa5VP2iI4Pf8dQt5KZJ-zOIdrwoLHJWiM_woWHc261DqwCc4KbFa3nbSltcO_vgGjL6ykOAsq0NCVvp5phyPN5OG-YAw_QFipv7BLPonQQixPd_f9rWyBCnIs1xfEO6mMr2QyGgTC_b6brbEjsx1XMeNKanepZxr1RmA9PT8U1B5rVCLq6DfJJEnNKmnmlNFg"
)

ctx = QuoteContext(config)

print("\n函数签名:")
sig = inspect.signature(ctx.history_candlesticks_by_date)
print(sig)


resp_default = ctx.history_candlesticks_by_date(
    "AAPL.US", 
    Period.Min_1, 
    AdjustType.ForwardAdjust,
    date(2025, 1, 1), 
    date(2025, 1, 2)
)
print(f"默认参数成功，数据长度: {len(resp_default)}")


resp_intraday = ctx.history_candlesticks_by_date(
    "AAPL.US", 
    Period.Min_1, 
    AdjustType.ForwardAdjust,
    date(2025, 1, 1), 
    date(2025, 1, 2),
    TradeSessions.Intraday 
)
print(f"TradeSessions.Intraday 成功，数据长度: {len(resp_intraday)}")


resp_all = ctx.history_candlesticks_by_date(
    "AAPL.US", 
    Period.Min_1, 
    AdjustType.ForwardAdjust,
    date(2025, 1, 2), 
    date(2025, 1, 3),
    TradeSessions.All  
)
print(f"TradeSessions.All 成功，数据长度: {len(resp_all)}")