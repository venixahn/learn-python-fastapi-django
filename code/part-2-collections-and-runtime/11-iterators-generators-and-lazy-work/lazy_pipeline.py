from contextlib import closing
from inspect import getgeneratorstate
from io import StringIO


def read_titles(stream):
    print("enter source context")
    with stream:
        for line in stream:
            title = line.strip()
            print(f"read: {title!r}")
            if title:
                yield title
    print("reached the end of source")


def main():
    stream = StringIO("\nPython Data Model\nAlgorithms\n")
    titles = read_titles(stream)
    print("after call:", getgeneratorstate(titles))
    with closing(titles):
        shortened = (title.lower() for title in titles)
        for title in shortened:
            print("first normalized title:", title)
            break
        print("after break:", getgeneratorstate(titles), "closed:", stream.closed)
    print("after closing:", getgeneratorstate(titles), "closed:", stream.closed)
    print("next after close:", next(titles, "no further titles"))


if __name__ == "__main__":
    main()
