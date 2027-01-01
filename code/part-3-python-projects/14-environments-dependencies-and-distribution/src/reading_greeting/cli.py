from importlib.metadata import requires, version

from packaging.version import Version


def main():
    installed = version("reading-greeting")
    print("distribution:", "reading-greeting", Version(installed))
    print("import name:", __package__)
    print("declared requirement:", requires("reading-greeting")[0])
    print("resolved packaging:", version("packaging"))


if __name__ == "__main__":
    main()
