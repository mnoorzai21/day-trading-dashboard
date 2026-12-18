"""The symbols a live stream carries, changeable while it runs."""

from collections.abc import Iterable, Iterator, Sequence
from typing import overload


class StreamSymbols(Sequence[str]):
    """An uppercase, duplicate-free list of symbols with a version number.

    Whoever owns it calls `set()`; the stream loop compares `version` between messages and
    catches up with ADD and UNSUBS. It is a normal Sequence, so code that only reads it works
    the same as with a list.
    """

    def __init__(self, symbols: Iterable[str] = ()) -> None:
        self._symbols: tuple[str, ...] = ()
        self.version = 0
        self.set(symbols)

    def set(self, symbols: Iterable[str]) -> None:
        """Replace the symbols. The version only changes if the list really changed."""
        cleaned = tuple(dict.fromkeys(s.strip().upper()
                        for s in symbols if s.strip()))
        if cleaned != self._symbols:
            self._symbols = cleaned
            self.version += 1

    @overload
    def __getitem__(self, index: int) -> str: ...
    @overload
    def __getitem__(self, index: slice) -> Sequence[str]: ...

    def __getitem__(self, index: int | slice) -> str | Sequence[str]:
        return self._symbols[index]

    def __len__(self) -> int:
        return len(self._symbols)

    def __iter__(self) -> Iterator[str]:
        return iter(self._symbols)

    def __repr__(self) -> str:
        return f"StreamSymbols({list(self._symbols)!r})"
