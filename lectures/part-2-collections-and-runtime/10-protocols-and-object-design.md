# 10 — Protocols and object design

[Roadmap](../ROADMAP.md) · [Previous · 09 — Attribute lookup, descriptors, and inheritance](09-attribute-lookup-descriptors-and-inheritance.md) · [Next · 11 — Iterators, generators, and lazy work](11-iterators-generators-and-lazy-work.md)

**Goal.** Give an object useful behavior through a small protocol, model value and state with composition, and run setup at class creation time.

A reading list can support `len(reading_list)`, `reading_list[-1]`, and `for entry in reading_list` while keeping control of how entries are stored and added. Start with the operations people need, then provide the corresponding methods.


If you give one instance a function named `__len__`, does `len(instance)` call that function? First look at the type's implementation.

```python
@dataclass
class ReadingList:
    _entries: list[Entry] = field(default_factory=list)

    def __len__(self):
        return len(self._entries)

    def __iter__(self):
        return iter(self._entries)

    def __getitem__(self, index):
        return self._entries[index]
```

The dataclass defines how the wrapper stores state, and the special methods define what built-ins and syntax can do with that state. For `reading_list[-1]`, the interpreter finds `__getitem__` on the wrapper's class and the implementation forwards `-1` to the internal list.

## Behavior through protocols

In this lesson a protocol is a set of behaviors Python operations expect. An object can support iteration by implementing `__iter__`. It can support indexing by implementing `__getitem__`. Python has a sequence-style fallback that tries integer keys from zero when `__iter__` is absent, stopping when `__getitem__` raises `IndexError`. Implementing `__iter__` directly lets the object define exactly what it yields.

| Use | Method or fallback |
| --- | --- |
| `len(x)` | Looks for `__len__` on the type. |
| `x[i]` | Uses `__getitem__` for instance subscription. |
| `for item in x` | Gets an iterator using `iter(x)` and pulls values with `next`. |
| `value in x` | Uses `__contains__` if present. Otherwise it iterates, including the integer `__getitem__` fallback when `__iter__` is absent. Setting `__iter__ = None` disables that fallback. |
| `bool(x)` | Uses `__bool__` if defined, then `__len__` if defined. By default an object is truthy. |

These operations also have different error requirements. A sequence wrapper can delegate indexing to a list and preserve `IndexError` and slice behavior. Membership falls back to checking identity or equality against items encountered during iteration. [Python data model](https://docs.python.org/3.14/reference/datamodel.html#emulating-container-types)

## Composition and dataclasses

`Entry` is a frozen dataclass holding a key and title. A dataclass generates common methods such as `__init__`, `__repr__`, and, by default, field-based `__eq__` for instances of the same class. That makes a newly constructed `Entry` with matching fields compare equal during membership. `frozen=True` restricts ordinary field reassignment. A mutable object held in a field could still change.

`ReadingList` is a dataclass that holds a list and delegates to it. Composition lets it expose only the operations it supports. `add` is its write operation, and it exposes list-backed `len`, iteration, and indexing. `field(default_factory=list)` creates a fresh list for each instance whose `_entries` argument is omitted. A caller that passes a list explicitly shares that list with the wrapper. An ordinary class with an explicit initializer is a good fit when you need to copy or validate that input or enforce a richer invariant. [Python dataclasses](https://docs.python.org/3.14/library/dataclasses.html)

## Explicit versus implicit method lookup

`reading_list.__len__()` is ordinary attribute lookup. Assigning a same-name function to this instance changes the explicit call. `len(reading_list)` uses implicit special-method lookup on the type, so it still calls `ReadingList.__len__`. When defining behavior for Python syntax or built-ins, implement the special methods on the class. [Python special-method lookup](https://docs.python.org/3.14/reference/datamodel.html#special-method-lookup)


### Worked variations · Pass through or intercept

1. Create two wrappers with no `_entries` argument. The default factory runs separately for each, so adding to the first leaves the second at length zero.
2. Look for a fresh `Entry` with the same key and title as a stored entry. Membership uses iteration and equality, and the dataclass's equality makes the fresh record match.
3. Assign `reading_list.__len__ = lambda: 99` and compare the explicit call with `len(reading_list)`. The explicit call reads the new instance attribute. The built-in still uses the type's implementation and reports the actual stored count.

### Worked experiment · A list-backed abstraction

Run from the repo root on Python 3.14. [reading_list.py](../../code/part-2-collections-and-runtime/10-protocols-and-object-design/reading_list.py)

```sh
python3 code/part-2-collections-and-runtime/10-protocols-and-object-design/reading_list.py
```

```text
length: 2
last: Grokking Algorithms
iteration: ['The Design of Everyday Things', 'Grokking Algorithms']
equal entry found: True
new list length: 0
explicit method call: 99
implicit special lookup: 2
```

## Class-creation hooks can prepare a registry

Imagine an importer that needs to discover the columns for each row format. A subclass can specify those columns in its class body and pass a `format_name` in the class header. With standard `type` class creation, two hooks can turn that declaration into a registry entry in this order.

1. `type.__new__` calls `__set_name__(owner, name)` on objects in the new class namespace that provide it. Each `Column` learns the name it was assigned. This hook works even on an object that implements no descriptor methods.
2. Python invokes the `__init_subclass__` hook on the immediate parent in the new class's MRO. The hook can inspect columns that have already received their names. It handles its own class keyword and forwards any remaining keywords using `super()`.

This example registers only columns declared in the new subclass, because `vars(cls)` reads its own namespace. The inherited registry is a single dictionary owned by `ImportRow`, and this example lets later declarations replace an existing format key. A full importer can choose different rules for inherited columns or duplicate names. [Python class creation](https://docs.python.org/3.14/reference/datamodel.html#creating-the-class-object)


The declaration the registry consumes is ordinary class syntax.

```python
class BookRow(ImportRow, format_name="book"):
    isbn = Column()
    title = Column()
```

The first two lines of the trace show each `Column` receiving a name. The third line shows the registry reading those names. Remove one column from this class body and the registered tuple loses that column as soon as the statement runs. No row needs to be constructed.

### Worked experiment · Setup during class creation

Run from the repo root. The registration messages appear before a `BookRow` instance is ever needed. [registration_hooks.py](../../code/part-2-collections-and-runtime/10-protocols-and-object-design/registration_hooks.py)

```sh
python3 code/part-2-collections-and-runtime/10-protocols-and-object-design/registration_hooks.py
```

```text
name assigned: BookRow.isbn
name assigned: BookRow.title
format registered: book ('isbn', 'title')
registered columns: ('isbn', 'title')
ordinary attribute: title
```

## Recap

- Decide which operations an object should expose and implement the corresponding methods on its class.
- A dataclass can generate value-oriented methods, while composition lets you choose which operations to delegate.
- Class-creation hooks can collect metadata during class definition. Under standard class creation, `__set_name__` runs before `__init_subclass__`.

## Check your understanding

Can this object be iterated even though it has no `__iter__` method, and what changes when a subclass explicitly disables that method?

```python
class Three:
    def __getitem__(self, index):
        return ("a", "b", "c")[index]

class LookupOnly(Three):
    __iter__ = None

print(list(Three()))
print(LookupOnly()[1])
```

<details>
<summary>Answer</summary>

The prints show `['a', 'b', 'c']` and `b`. The first object uses the integer-index fallback until the tuple raises `IndexError`. For `LookupOnly`, `iter` would raise `TypeError` because the subclass explicitly disabled iteration. Direct indexing still uses the inherited `__getitem__`.

</details>
