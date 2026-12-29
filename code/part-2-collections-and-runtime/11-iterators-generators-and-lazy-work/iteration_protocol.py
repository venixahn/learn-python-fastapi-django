class ReadingRange:
    def __init__(self, first, stop):
        self.first = first
        self.stop = stop

    def __iter__(self):
        return PageIterator(self.first, self.stop)


class PageIterator:
    def __init__(self, next_page, stop):
        self.next_page = next_page
        self.stop = stop

    def __iter__(self):
        return self

    def __next__(self):
        if self.next_page >= self.stop:
            raise StopIteration
        page = self.next_page
        self.next_page += 1
        return page


def main():
    pages = ReadingRange(4, 7)
    first = iter(pages)
    second = iter(pages)
    print("independent cursors:", next(first), next(first), next(second))
    print("iterator returns itself:", iter(first) is first)

    remaining = []
    while True:
        try:
            page = next(first)
        except StopIteration:
            break
        remaining.append(page)

    print("rest of first cursor:", remaining)
    print("first cursor again:", list(first))
    print("fresh iteration:", list(pages))


if __name__ == "__main__":
    main()
