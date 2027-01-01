import importlib
import importlib.util
from pathlib import Path
import sys


def main():
    name = "reading_demo.catalog"
    print("before lookup:", name in sys.modules)
    spec = importlib.util.find_spec(name)
    print("resolved file:", Path(spec.origin).name)
    print("parent loaded:", "reading_demo" in sys.modules)
    print("catalog loaded:", name in sys.modules)
    first = importlib.import_module(name)
    second = importlib.import_module(name)
    print("same module:", first is second is sys.modules[name])
    print("title:", first.TITLE)

    try:
        importlib.import_module("cycle_demo.alpha")
    except ImportError as error:
        print("cycle:", type(error).__name__)
        print("partially initialized:", "partially initialized" in str(error))
    print("failed module cached:", "cycle_demo.alpha" in sys.modules)


if __name__ == "__main__":
    main()
