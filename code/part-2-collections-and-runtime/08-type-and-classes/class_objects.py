def make_class():
    print("Entering factory")

    class Reading:
        print("Executing class body")
        category = "novel"

        def describe(self):
            return self.category

    return Reading


def describe(self):
    return self.category


def main():
    Reading = make_class()
    print("Class namespace entries:", sorted({"category", "describe"} & vars(Reading).keys()))
    first = Reading()
    second = Reading()
    first.category = "poetry"
    Reading.category = "memoir"
    print("Instance attribute and class fallback:", first.describe(), second.describe())
    print("An instance is a Reading:", type(first) is Reading)
    print("Reading is an instance of type:", type(Reading) is type)
    print("type is an instance of type:", type(type) is type)
    print("Reading inherits from object:", Reading.__bases__ == (object,))
    print("type inherits from object:", type.__bases__ == (object,))
    print("object is an instance of type:", type(object) is type)

    DynamicReading = type(
        "DynamicReading",
        (),
        {"category": "memoir", "describe": describe},
    )
    print("Dynamic class name:", DynamicReading.__name__)
    print("Equivalent behavior:", DynamicReading().describe() == second.describe())
    print("Distinct class objects:", DynamicReading is not Reading)

    class AnnotatedReading(Reading):
        pass

    annotated = AnnotatedReading()
    print("Exact Reading:", type(annotated) is Reading)
    print("Accepts subclasses:", isinstance(annotated, Reading))
    print("Class inheritance:", issubclass(AnnotatedReading, Reading))
    print("Repeated factory builds a new class:", make_class() is not Reading)


if __name__ == "__main__":
    main()
