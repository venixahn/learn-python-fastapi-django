class Column:
    def __set_name__(self, owner, name):
        self.name = name
        print(f"name assigned: {owner.__name__}.{name}")


class ImportRow:
    formats = {}

    def __init_subclass__(cls, *, format_name, **kwargs):
        super().__init_subclass__(**kwargs)
        columns = tuple(value.name for value in vars(cls).values() if isinstance(value, Column))
        ImportRow.formats[format_name] = columns
        print(f"format registered: {format_name} {columns}")


def main():
    class BookRow(ImportRow, format_name="book"):
        isbn = Column()
        title = Column()

    print("registered columns:", ImportRow.formats["book"])
    print("ordinary attribute:", BookRow.title.name)


if __name__ == "__main__":
    main()
