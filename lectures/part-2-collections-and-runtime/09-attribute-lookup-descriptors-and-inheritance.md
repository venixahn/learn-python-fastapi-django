# 09 — Attribute lookup, descriptors, and inheritance

[Roadmap](../ROADMAP.md) · [Previous · 08 — What type is and what a class is](08-type-and-classes.md) · [Next · 10 — Protocols and object design](10-protocols-and-object-design.md)

**Goal.** Predict what `obj.name` resolves to, where a bound method gets its receiver, and which implementation `super()` will find.

`book.pages` could read a stored value, invoke a getter, or end in a fallback that computes an attribute. The spelling is identical. The class and instance state decide which path Python takes.


Why does this experiment still read 120 when the instance dictionary visibly contains `-1`?

```python
book = Book("Python's Data Model", 120)
book.__dict__["pages"] = -1
print(vars(book)["pages"])
print(book.pages)
```

The first print indexes the instance dictionary directly. The second uses the attribute protocol. Python finds `pages` on the class, discovers that the object there can intercept writes and reads, and calls its getter. The getter reads `_pages`, which the setter assigned during construction.

## How default instance lookup works

For a normal instance using `object.__getattribute__`, Python first looks for the name in the class's method resolution order (MRO). The first class definition it finds is the class-side candidate. It then selects a result in this order.

| Priority | Source | What Python does |
| --- | --- | --- |
| 1 | Class-side data descriptor with `__get__` | Calls its getter with the instance and the instance's class. |
| 2 | Instance dictionary, when present | Returns the value stored under that name. |
| 3 | Class-side non-data descriptor | Calls its getter with the instance and its class. |
| 4 | Other class-side value | Returns the value itself. |
| 5 | Missing attribute | Raises `AttributeError`. |

The lookup picks a single class-side candidate before applying precedence. A plain attribute on a subclass can therefore hide a data descriptor with the same name on a base class. A class can override `__getattribute__` and change the lookup. If `__getattribute__` raises `AttributeError`, ordinary attribute access calls `__getattr__` when defined. This also happens when a descriptor getter raises `AttributeError`. [Python descriptor guide](https://docs.python.org/3.14/howto/descriptor.html#invocation-from-an-instance)

## A descriptor changes what an attribute does

A descriptor is an object with `__get__`, `__set__`, or `__delete__` on its type. In the example, `PositivePages` defines `__get__` and `__set__`, so it is a **data descriptor**. `DisplayTitle` defines only `__get__`, so it is a **non-data descriptor**. Placing either object in the `Book` class namespace activates its behavior during default lookup.

`book.pages = 120` calls `PositivePages.__set__`, which validates the number and stores it as `book._pages`. The experiment then puts `-1` under the name `pages` directly in the instance dictionary, bypassing assignment logic. `book.pages` still returns `120`, because the data descriptor wins. A `property` also wins over a same-name dictionary entry. Its type provides `__set__`, and a getter-only property raises `AttributeError` when assigned through ordinary attribute syntax.

`book.display_title = "Data model notes"` stores an ordinary instance value. That entry wins over `DisplayTitle.__get__` until the entry is deleted. `book.short_title` comes from `__getattr__`, since regular lookup has no value for that name. `__getattr__` should raise `AttributeError` for names it does not handle, so callers such as `hasattr` can recognize a missing attribute.

## Class lookup and bound methods

Default class lookup can consult a metaclass as well as bases. When Python finds a descriptor in the class's own MRO during `Book.pages`, its getter receives `None` for the instance and `Book` for the owner. Here `PositivePages.__get__` returns the descriptor itself on that path. `vars(Book)["pages"]` reads the raw class dictionary entry, and `inspect.getattr_static` can inspect an attribute without invoking its getter. [Python descriptor guide](https://docs.python.org/3.14/howto/descriptor.html#invocation-from-a-class)

Python functions in a class dictionary are non-data descriptors. `book.label` returns a bound method with `__self__` set to `book` and `__func__` set to the underlying function. Calling that method supplies `book` as the first argument. `Book.label(book)` supplies the same argument explicitly. A function stored directly on an instance does not acquire a receiver through ordinary lookup.


### Worked variations · Follow the winning candidate

```python
book.display_title = "Data model notes"
print(book.display_title)
del book.display_title
print(book.display_title)
```

The class's `DisplayTitle` supplies only `__get__`. The new instance entry therefore wins the first read. Deleting the entry uncovers the descriptor again, and its getter returns the uppercase title. Compare that sequence with the `pages` read, which still uses the data descriptor even when a same-name entry exists.

A bound method gives another useful contrast. When you save `method = book.label`, the function's descriptor creates a callable with `__self__ = book` and `__func__` pointing to the function in the class dictionary. The receiver is already stored, so `method()` and `Book.label(book)` call the same underlying function with the same receiver.

### Worked experiment · Attribute lookup

Run from the repo root on Python 3.14. [attribute_lookup.py](../../code/part-2-collections-and-runtime/09-attribute-lookup-descriptors-and-inheritance/attribute_lookup.py)

```sh
python3 code/part-2-collections-and-runtime/09-attribute-lookup-descriptors-and-inheritance/attribute_lookup.py
```

```text
same-name entry: -1
data descriptor: 120
class lookup: True
static inspection: True
non-data descriptor: PYTHON'S DATA MODEL
instance shadows it: Data model notes
descriptor visible again: PYTHON'S DATA MODEL
property wins: Python's Data Model · 120 pages
fallback: Python's
unknown attribute present: False
method receiver: True
method function: True
both calls: Python's Data Model Python's Data Model
```

## `super()` continues through the MRO

Python uses C3 linearization to order bases while respecting the declared local base order and preserving the relative order already established in each base's MRO. It rejects hierarchies whose ordering requirements conflict. In multiple inheritance, reading `cls.__mro__` gives the actual lookup order for that class. [Python MRO](https://docs.python.org/3.14/howto/mro.html)

```mermaid
flowchart LR
    A["ReadingShelf"] --> B["NamedShelf"]
    B --> C["LoggedShelf"]
    C --> D["Shelf"]
    D --> E["object"]
```

In an ordinary instance method, zero-argument `super()` combines the class where the method is defined with the receiving instance. Inside `NamedShelf.steps`, it continues after `NamedShelf` in the receiver's MRO. For a `ReadingShelf`, the next `steps` is in `LoggedShelf`. For a direct `NamedShelf` instance, the next implementation would be `Shelf.steps`.

Cooperative methods agree on the call shape and pass control along with `super()`, ending in a method that handles the operation. Here `Shelf.steps` terminates the chain before `object`, which has no `steps`. Calling `Shelf.steps(self)` directly from `NamedShelf.steps` would skip the intervening `LoggedShelf` behavior.


Consider the two siblings in the chain. Both derive from `Shelf`, and both call the same expression, `super().steps()`. On a `ReadingShelf` receiver, the MRO places `LoggedShelf` after `NamedShelf`. The expression inside `NamedShelf.steps` continues there first, and the one inside `LoggedShelf.steps` then reaches `Shelf`. The probe's explicit `super(NamedShelf, shelf)` starts behind `NamedShelf`, so it returns only the last two steps.

### Worked experiment · A multiple-inheritance chain

Run from the repo root. [cooperative_super.py](../../code/part-2-collections-and-runtime/09-attribute-lookup-descriptors-and-inheritance/cooperative_super.py)

```sh
python3 code/part-2-collections-and-runtime/09-attribute-lookup-descriptors-and-inheritance/cooperative_super.py
```

```text
MRO: ReadingShelf → NamedShelf → LoggedShelf → Shelf → object
ordinary: ReadingShelf → NamedShelf → LoggedShelf → Shelf
after NamedShelf: LoggedShelf → Shelf
```

## Recap

- Find the first class-side candidate, then check descriptor precedence and instance state.
- Inspect the raw class dictionary or use `inspect.getattr_static` when reading the attribute would run code.
- A bound method carries its underlying function and the receiving object.
- Use the receiver's MRO and the defining class to predict where `super()` continues.

## Check your understanding

What does the subclass return even though its base has a getter for the same name?

```python
class Base:
    @property
    def pages(self):
        return 120

class Preview(Base):
    pages = 1

item = Preview()
item.__dict__["pages"] = 2
print(item.pages)
```

<details>
<summary>Answer</summary>

It prints `2`. Searching the MRO finds the plain `Preview.pages` first and chooses it as the class-side candidate. The instance value outranks that candidate. Lookup does not continue to the property's definition on `Base`.

</details>
