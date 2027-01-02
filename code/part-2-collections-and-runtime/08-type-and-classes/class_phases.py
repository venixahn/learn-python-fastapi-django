def main():
    print("Before the class statement")

    class Book:
        print("Inside the class body")
        category = "fiction"

        def __init__(self, title):
            print("Inside __init__:", title)
            self.title = title

    print("After the class statement")
    first = Book("Emma")
    second = Book("Dune")
    print("Same class:", type(first) is type(second) is Book)
    print("Same instance:", first is second)
    print("Instance state:", vars(first), vars(second))


if __name__ == "__main__":
    main()
