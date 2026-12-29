class Shelf:
    def steps(self):
        return ["Shelf"]


class NamedShelf(Shelf):
    def steps(self):
        return ["NamedShelf", *super().steps()]


class LoggedShelf(Shelf):
    def steps(self):
        return ["LoggedShelf", *super().steps()]


class ReadingShelf(NamedShelf, LoggedShelf):
    def steps(self):
        return ["ReadingShelf", *super().steps()]


def main():
    shelf = ReadingShelf()
    print("MRO:", " → ".join(cls.__name__ for cls in ReadingShelf.__mro__))
    print("ordinary:", " → ".join(shelf.steps()))
    print("after NamedShelf:", " → ".join(super(NamedShelf, shelf).steps()))


if __name__ == "__main__":
    main()
