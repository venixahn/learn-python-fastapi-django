class CatalogueMeta(type):
    @classmethod
    def __prepare__(mcls, name, bases):
        print("Prepare namespace:", name)
        return super().__prepare__(name, bases)

    def __new__(mcls, name, bases, namespace):
        print("Build class:", name, "category:", namespace.get("category"))
        return super().__new__(mcls, name, bases, namespace)

    def __call__(cls, *args, **kwargs):
        print("Call class:", cls.__name__)
        return super().__call__(*args, **kwargs)


def main():
    class CatalogueEntry(metaclass=CatalogueMeta):
        print("Run the class body")
        category = "reference"

        def __init__(self, title):
            print("Initialize instance:", title)
            self.title = title

    print("Metaclass:", type(CatalogueEntry).__name__)
    print("Class still inherits from object:", CatalogueEntry.__bases__ == (object,))
    print("Metaclass derives from type:", issubclass(CatalogueMeta, type))
    entry = CatalogueEntry("Python Reference")
    print("Instance class:", type(entry).__name__)


if __name__ == "__main__":
    main()
