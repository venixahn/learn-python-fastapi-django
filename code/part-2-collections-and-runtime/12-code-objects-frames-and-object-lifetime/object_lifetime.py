import gc
import weakref


class Node:
    def __init__(self):
        self.link = None


def main():
    automatic_collection = gc.isenabled()
    gc.disable()
    try:
        acyclic = Node()
        alias = acyclic
        acyclic_ref = weakref.ref(acyclic)
        del acyclic
        print("another strong reference:", acyclic_ref() is alias)
        del alias
        print("acyclic after last name:", acyclic_ref() is None)

        cyclic = Node()
        cyclic.link = cyclic
        cyclic_ref = weakref.ref(cyclic)
        del cyclic
        print("cycle before explicit collection:", cyclic_ref() is not None)
        gc.collect()
        print("cycle after explicit collection:", cyclic_ref() is None)
    finally:
        if automatic_collection:
            gc.enable()


if __name__ == "__main__":
    main()
