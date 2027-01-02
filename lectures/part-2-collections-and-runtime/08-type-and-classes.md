# 08 — What type is and what a class is

[Roadmap](../ROADMAP.md) · [Previous · 07 — Choosing and combining collections](07-choosing-and-combining-collections.md) · [Next · 09 — Attribute lookup, descriptors, and inheritance](09-attribute-lookup-descriptors-and-inheritance.md)

**Goal.** Explain what a `class` statement creates, what `type` does in its two call forms, and why a class's base and its metaclass describe different relationships.

## When does the class body run?

Where does each print happen if you create two books? Focus on the difference between executing the `class` statement and calling the class it produces.

```python
class Book:
    print("Inside the class body")
    category = "fiction"

    def __init__(self, title):
        print("Inside __init__:", title)
        self.title = title

first = Book("Emma")
second = Book("Dune")
```

1. Python chooses a metaclass. With these bases and no custom metaclass, it uses `type`.
2. Python runs the indented suite in a fresh namespace. The print runs immediately. The assignment stores `category`, and `def` stores a function under `__init__`. At this moment there is no book instance to initialize.
3. The metaclass receives the name, bases, and completed namespace. It creates the class object, and the statement binds that object to `Book`. If there are class decorators, they apply before the final binding.
4. Calling `Book("Emma")` runs the normal class-call machinery. It creates an instance with `__new__`, then calls `__init__` if the returned object is an instance of the class. The assignment to `self.title` now writes state on the instance. Calling `Book("Dune")` repeats instance creation using the same class object.

```mermaid
flowchart LR
    S["class Book suite"] -->|"once per execution of the statement"| C["Book class object"]
    C -->|"Book('Emma')"| E["book instance: Emma"]
    C -->|"Book('Dune')"| D["book instance: Dune"]
```

Run [class_phases.py](../../code/part-2-collections-and-runtime/08-type-and-classes/class_phases.py). The two titles are separate instance state, while they both look up the shared `category` on `Book`.

```bash
python3 code/part-2-collections-and-runtime/08-type-and-classes/class_phases.py
```

```text
Before the class statement
Inside the class body
After the class statement
Inside __init__: Emma
Inside __init__: Dune
Same class: True
Same instance: False
Instance state: {'title': 'Emma'} {'title': 'Dune'}
```

## Follow the two links out of a class

The question `type(first)` follows an instance-to-class link and returns `Book`. Follow the same link from `Book` and you reach its metaclass, `type`. Follow it once more and you stay there, because `type(type) is type`. The name `type` therefore gives you a callable class object. Calling it with one argument asks for the actual class of that argument.

```mermaid
flowchart LR
    E["first, the Emma instance"] -->|"instance of"| C["Book"]
    C -->|"instance of"| T["type"]
    T -->|"instance of"| T
    C -->|"inherits from"| O["object"]
    T -->|"inherits from"| O
    O -->|"instance of"| T
```

The inheritance link answers a different question. Read `Book.__bases__` to learn which classes supply inherited behavior to book instances. Its value is `(object,)`. Read `type(Book)` to learn what kind of object the class itself is. Its value is `type`. A custom metaclass can change the second answer while leaving the first answer alone. [The built-in type](https://docs.python.org/3.14/library/functions.html#type) · [The Python data model](https://docs.python.org/3.14/reference/datamodel.html#customizing-class-creation)

In Java, `Book.class` gives you a reflection object for the declared JVM type. In Python, executing `class Book:` binds the class object directly to the name `Book`. You pass it as a value, inspect it, and call that same object to make an instance. An annotation such as `book: Book` is a separate expression of the expected type.

## Build another class from a namespace

The second call form of `type` accepts the ingredients for a class. Here is the essential part of the next experiment.

```python
def describe(self):
    return self.category

DynamicReading = type(
    "DynamicReading",
    (),
    {"category": "memoir", "describe": describe},
)
```

The arguments give it a name, a tuple of bases, and a namespace containing class attributes. An empty bases tuple results in `object` as the base. The function object already exists when `type` receives it. The new class then exposes it as a method, so `DynamicReading().describe()` returns `"memoir"`.

That is the same result as an ordinary `Reading` using the same attributes, but each class has its own identity. Translating an arbitrary class statement takes more work. Class syntax handles namespace preparation, suite execution, decorating, and support for the `__class__` closure used by zero-argument `super()`.

## Worked variations · Change an instance, a base, or a binding

[class_objects.py](../../code/part-2-collections-and-runtime/08-type-and-classes/class_objects.py) builds a class inside a function so you can execute the same statement twice. Before running it, make three predictions.

- If one instance gets `category = "poetry"` and the class later gets `category = "memoir"`, the first instance finds its own value. An instance without a `category` entry finds the latest class attribute. Compare the two results.
- A subclass supplies a different exact type. Compare `type(annotated) is Reading`, which asks about identity, with `isinstance(annotated, Reading)`, which accepts an instance of a subclass. `issubclass(AnnotatedReading, Reading)` asks about the relationship between the two classes without creating an instance.
- Calling the factory again executes a fresh class statement. The new class has the same name and behavior, but earlier instances keep the class they were created from.

```bash
python3 code/part-2-collections-and-runtime/08-type-and-classes/class_objects.py
```

```text
Entering factory
Executing class body
Class namespace entries: ['category', 'describe']
Instance attribute and class fallback: poetry memoir
An instance is a Reading: True
Reading is an instance of type: True
type is an instance of type: True
Reading inherits from object: True
type inherits from object: True
object is an instance of type: True
Dynamic class name: DynamicReading
Equivalent behavior: True
Distinct class objects: True
Exact Reading: False
Accepts subclasses: True
Class inheritance: True
Entering factory
Executing class body
Repeated factory builds a new class: True
```

`type(value) is Reading` asks for exact class identity. `isinstance(value, Reading)` normally accepts subclasses and can also recognize additional relationships, such as virtual subclasses of abstract base classes. `issubclass` asks about classes. Checking exact identity makes sense when an operation depends on one specific concrete class. Use `isinstance` when the operation accepts that class's subclasses.

## Observe which hook runs in each phase

[metaclass_probe.py](../../code/part-2-collections-and-runtime/08-type-and-classes/metaclass_probe.py) adds logging to both phases of the first experiment. Watch for three points in the trace.

1. Before the class suite, `CatalogueMeta.__prepare__` supplies its namespace.
2. When the suite finishes, `CatalogueMeta.__new__` receives that namespace. It can read the `category` the suite just assigned and delegates construction to the standard metaclass.
3. When the resulting class is called, its metaclass handles the call through `CatalogueMeta.__call__`. The delegated normal instance construction then reaches `CatalogueEntry.__init__`.

The prints are deliberately on different objects. The metaclass sees the future class's name or the created class. The initializer sees the new instance.

```bash
python3 code/part-2-collections-and-runtime/08-type-and-classes/metaclass_probe.py
```

```text
Prepare namespace: CatalogueEntry
Run the class body
Build class: CatalogueEntry category: reference
Metaclass: CatalogueMeta
Class still inherits from object: True
Metaclass derives from type: True
Call class: CatalogueEntry
Initialize instance: Python Reference
Instance class: CatalogueEntry
```

The trace shows two separate delegation points. Class creation passes through `CatalogueMeta.__new__`. Instance creation passes through `CatalogueMeta.__call__`. [Lesson 10](10-protocols-and-object-design.md) covers cases where a simpler class hook can handle customization.

## Recap

- A class statement executes a body and binds the class object produced from its namespace.
- A base class provides inherited behavior. A metaclass determines the type of the class object and participates in how that class is created.
- `type(value)` asks for the exact class. Three-argument `type` builds a class, and `isinstance` is the usual question when subclasses are acceptable.


## Check your understanding

Suppose a module has an existing `Book` class and runs these statements. Will the last two prints give the same answer?

```python
class Book:
    pass

first = Book()
old_class = Book

class Book(old_class):
    pass

print(type(first) is Book)
print(isinstance(Book(), old_class))
```

<details>
<summary>Answer</summary>

The first prints `False`. Executing the second class statement rebinds the name `Book` to a fresh class, and `first` retains the original one. The second prints `True`. The new class inherits from `old_class`, so its new instance qualifies as an instance of that base.

</details>
