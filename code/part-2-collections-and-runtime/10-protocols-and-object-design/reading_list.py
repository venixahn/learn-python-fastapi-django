from dataclasses import dataclass, field


@dataclass(frozen=True)
class Entry:
    key: str
    title: str


@dataclass
class ReadingList:
    _entries: list[Entry] = field(default_factory=list)

    def add(self, entry):
        self._entries.append(entry)

    def __len__(self):
        return len(self._entries)

    def __iter__(self):
        return iter(self._entries)

    def __getitem__(self, index):
        return self._entries[index]


def main():
    reading_list = ReadingList()
    reading_list.add(Entry("design", "The Design of Everyday Things"))
    reading_list.add(Entry("algorithms", "Grokking Algorithms"))
    print("length:", len(reading_list))
    print("last:", reading_list[-1].title)
    print("iteration:", [entry.title for entry in reading_list])
    print("equal entry found:", Entry("algorithms", "Grokking Algorithms") in reading_list)
    print("new list length:", len(ReadingList()))

    reading_list.__len__ = lambda: 99
    print("explicit method call:", reading_list.__len__())
    print("implicit special lookup:", len(reading_list))


if __name__ == "__main__":
    main()
