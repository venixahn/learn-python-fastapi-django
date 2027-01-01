from collections import deque
from heapq import heappop, heappush
from itertools import count


class Scheduler:
    def __init__(self):
        self.now = 0
        self.ready = deque()
        self.timers = []
        self.sequence = count()

    def call_soon(self, callback):
        self.ready.append(callback)

    def call_later(self, delay, callback):
        heappush(self.timers, (self.now + delay, next(self.sequence), callback))

    def run(self):
        while self.ready or self.timers:
            if not self.ready:
                self.now = self.timers[0][0]
            while self.timers and self.timers[0][0] <= self.now:
                _, _, callback = heappop(self.timers)
                self.ready.append(callback)
            self.ready.popleft()()


def main():
    loop = Scheduler()

    def begin_read():
        print(f"{loop.now}: read suspended")
        loop.call_later(2, lambda: print(f"{loop.now}: read resumed"))

    loop.call_soon(begin_read)
    loop.call_soon(lambda: print(f"{loop.now}: another ready callback"))
    loop.call_later(1, lambda: print(f"{loop.now}: timer fired"))
    loop.run()


if __name__ == "__main__":
    main()
