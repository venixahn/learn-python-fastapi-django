from inspect import getattr_static


class PositivePages:
    def __get__(self, instance, owner):
        if instance is None:
            return self
        return instance._pages

    def __set__(self, instance, value):
        if value <= 0:
            raise ValueError("pages must be positive")
        instance._pages = value


class DisplayTitle:
    def __get__(self, instance, owner):
        if instance is None:
            return self
        return instance.title.upper()


class Book:
    pages = PositivePages()
    display_title = DisplayTitle()

    def __init__(self, title, pages):
        self.title = title
        self.pages = pages

    @property
    def summary(self):
        return f"{self.title} · {self.pages} pages"

    def label(self):
        return self.title

    def __getattr__(self, name):
        if name == "short_title":
            return self.title.split()[0]
        raise AttributeError(name)


def main():
    book = Book("Python's Data Model", 120)
    book.__dict__["pages"] = -1
    print("same-name entry:", vars(book)["pages"])
    print("data descriptor:", book.pages)
    print("class lookup:", Book.pages is vars(Book)["pages"])
    print("static inspection:", getattr_static(book, "pages") is Book.pages)

    print("non-data descriptor:", book.display_title)
    book.display_title = "Data model notes"
    print("instance shadows it:", book.display_title)
    del book.display_title
    print("descriptor visible again:", book.display_title)

    book.__dict__["summary"] = "cached text"
    print("property wins:", book.summary)
    print("fallback:", book.short_title)
    print("unknown attribute present:", hasattr(book, "author"))

    method = book.label
    print("method receiver:", method.__self__ is book)
    print("method function:", method.__func__ is vars(Book)["label"])
    print("both calls:", method(), Book.label(book))


if __name__ == "__main__":
    main()
