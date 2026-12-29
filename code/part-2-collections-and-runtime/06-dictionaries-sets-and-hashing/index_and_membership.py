from dataclasses import dataclass


@dataclass(frozen=True, eq=False)
class EditionKey:
    isbn: str

    def __eq__(self, other):
        if type(self) is not type(other):
            return NotImplemented
        return self.isbn == other.isbn

    def __hash__(self):
        return hash(self.isbn)


class CollisionKey(EditionKey):
    __slots__ = ()

    def __hash__(self):
        return 0


def main():
    by_isbn = {
        "9780140449136": "The Odyssey",
        "9780141439518": "Pride and Prejudice",
    }
    by_isbn["9780140449136"] = "The Odyssey, revised entry"
    print("After replacement:", list(by_isbn.values()))
    title = by_isbn.pop("9780140449136")
    by_isbn["9780140449136"] = title
    print("After delete and reinsert:", list(by_isbn.values()))
    print("Missing ISBN:", by_isbn.get("unknown", "missing"))

    current = {"classics", "translation"}
    incoming = {"classics", "history"}
    print("Union:", sorted(current | incoming))
    print("Intersection:", sorted(current & incoming))
    print("Current only:", sorted(current - incoming))
    print("Exactly one source:", sorted(current ^ incoming))
    print("Set deduplicates:", sorted(set(["history", "classics", "history"])))
    print("Frozen set is a key:", {frozenset(current): "eligible"}[frozenset(current)])

    key = EditionKey("9780140449136")
    another_key = EditionKey("9780140449136")
    editions = {key: "The Odyssey"}
    print("Separate objects:", key is not another_key)
    print("Equal keys, equal hashes:", key == another_key, hash(key) == hash(another_key))
    print("Lookup with equal key:", editions[another_key])

    one = CollisionKey("first")
    two = CollisionKey("second")
    collided = {one: "First", two: "Second"}
    print("Equal hashes, unequal keys:", hash(one) == hash(two), one != two)
    print("Both survive:", list(collided.values()))

    for candidate in (("tags", ["classics"]), ["classics"]):
        try:
            hash(candidate)
        except TypeError as error:
            print(f"{type(candidate).__name__} key rejected:", error)


if __name__ == "__main__":
    main()
