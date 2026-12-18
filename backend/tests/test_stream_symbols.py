from app.brokers.symbols import StreamSymbols


def test_cleans_up_symbols():
    symbols = StreamSymbols([" spy", "QQQ", "SPY", ""])
    assert list(symbols) == ["SPY", "QQQ"]
    assert len(symbols) == 2
    assert symbols[0] == "SPY"
    assert "QQQ" in symbols


def test_version_changes_only_when_the_symbols_do():
    symbols = StreamSymbols(["SPY"])
    first = symbols.version
    symbols.set(["spy"])
    assert symbols.version == first
    symbols.set(["SPY", "AAPL"])
    assert symbols.version == first + 1
