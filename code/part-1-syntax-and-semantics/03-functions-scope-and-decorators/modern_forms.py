from __future__ import generator_stop

import math as maths
from collections import (
    Counter,
    deque as Queue,
)
from collections.abc import Callable

from examples_package import *


type BookKey = tuple[str, int]
type Bucket[T = str] = list[T]
type BoundItems[T: Parent] = list[T]
type StringOrInteger[T: (str, int)] = list[T]
type Packet[*Parts] = tuple[*Parts]
type Handler[**Args] = Callable[Args, str]


class Parent:
    def describe(self):
        return "base"


class Shelf[T = str](Parent):
    def __init__(self, value: T):
        self.value = value


def first[T](items: list[T]) -> T:
    return items[0]


def sequence():
    yield "opening"
    yield from ("middle", "closing")


def main():
    print("imports:", maths.isqrt(81), Counter("aa")["a"], Queue([3]).popleft(), package_label)
    print("alias:", BookKey.__value__)
    print("type parameter default:", Bucket.__type_params__[0].__default__.__name__)
    print("bound:", BoundItems.__type_params__[0].__bound__.__name__)
    print("constraints:", [kind.__name__ for kind in StringOrInteger.__type_params__[0].__constraints__])
    print("variadic kinds:", type(Packet.__type_params__[0]).__name__,
          type(Handler.__type_params__[0]).__name__)
    shelf = Shelf[str]("Dune")
    print("class and generic function:", shelf.describe(), first([shelf.value]))
    print("generator function:", list(sequence()))


if __name__ == "__main__":
    main()
