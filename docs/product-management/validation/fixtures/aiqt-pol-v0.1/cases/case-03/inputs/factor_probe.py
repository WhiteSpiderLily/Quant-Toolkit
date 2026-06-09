prices["forward_return_20d"] = prices.groupby("symbol")["close"].pct_change(20).shift(-20)
factor = prices.pivot(index="date", columns="symbol", values="forward_return_20d")
