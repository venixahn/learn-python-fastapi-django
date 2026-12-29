from collections import deque
from itertools import islice


def main():
    chapters = [["binding"], ["hashing"], ["iteration"]]
    alias = chapters
    selected = chapters[:2]
    another_copy = chapters.copy()
    outline = tuple(chapters)

    selected[0].append("scope")
    selected[1] = ["sets"]
    alias.append(["frames"])

    print("Original:", chapters)
    print("Slice:", selected)
    print("List copy:", another_copy)
    print("Tuple snapshot:", outline)
    print("Last chapter:", chapters[-1])
    print("Every second chapter:", chapters[::2])

    stack = ["syntax", "classes"]
    stack.append("descriptors")
    print("Stack removes:", stack.pop())

    pending = deque(["import", "validate"])
    pending.append("index")
    print("Queue removes:", pending.popleft())
    pending.appendleft("retry")
    print("Queue ends:", pending[0], pending[-1])
    print("Queue prefix:", list(islice(pending, 2)))

    recent = deque(["syntax", "classes"], maxlen=2)
    recent.append("descriptors")
    print("Bounded history:", list(recent))


if __name__ == "__main__":
    main()
