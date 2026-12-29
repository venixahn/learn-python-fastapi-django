# 08 — What type is and what a class is

[Roadmap](../ROADMAP.md) · [Previous · 07 — Choosing and combining collections](07-choosing-and-combining-collections.md) · [Next · 09 — Attribute lookup, descriptors, and inheritance](09-attribute-lookup-descriptors-and-inheritance.md)

**Goal.** Explain what a `class` statement creates, what `type` does in its two call forms, and why a class's base and its metaclass describe different relationships.

## Class objects also have a type

The built-in name `type` names a class object. It can be called, and the result depends on the arguments. `type(value)` returns the actual class of the value. `type(name, bases, namespace)` creates a class from a name, a tuple of bases, and a namespace dictionary.

In `reading = Reading()`, `reading` is an instance of `Reading`. The object `Reading` is itself an instance of a metaclass. For an ordinary class without a custom metaclass, that metaclass is `type`. At the end of this chain `type(type) is type`. A single object can serve as its own type, so looking for successive types reaches a fixed point.

```mermaid
flowchart LR
    R["reading"] -->|"instance of"| C["Reading"]
    C -->|"instance of"| T["type"]
    T -->|"instance of"| T
    C -->|"inherits from"| O["object"]
    T -->|"inherits from"| O
    O -->|"instance of"| T
```

Read the two kinds of arrows separately. `Reading.__bases__` identifies the direct parents that provide inherited behavior to readings. `type(Reading)` identifies the class of the class object. For the usual `class Reading: ...`, those answers are `(object,)` and `type` respectively. [The built-in type](https://docs.python.org/3.14/library/functions.html#type) · [The Python data model](https://docs.python.org/3.14/reference/datamodel.html#customizing-class-creation)

In Java, a class declaration defines a JVM type, and a class literal such as `Book.class` gives you a `Class<Book>` reflection object. In Python, the `class Book:` statement executes at runtime and binds the resulting class object directly to `Book`. The same object can be inspected, passed to another function, or called to create a book instance. A Python annotation such as `book: Book` is a separate construct.

## What happens when the class body runs

For the ordinary cases in this lesson, Python selects a metaclass from the resolved bases and any explicit `metaclass=` argument. The metaclass prepares a namespace, and Python executes the class suite using that namespace. An assignment in the suite adds an entry, a `def` statement creates a function and adds its name, and a `print` runs immediately. The metaclass creates the class using the resulting namespace. When the statement finishes, the class name binds to the result. A class decorator can replace the object that ends up bound to that name.

Running the same class statement twice creates two separate class objects in the example. A class attribute becomes visible to ordinary instances through attribute lookup. The script gives one instance its own `category`, then changes the class attribute. The second instance sees the class change, while the first resolves its own entry. Lesson 09 explains how methods and descriptors extend this lookup.

For a simple class, passing the attributes directly to three-argument `type` gives the same behavior in the example. The call starts with a prepared dictionary, so it skips the execution of a class suite and its namespace preparation step. A function created elsewhere can be supplied as an attribute. Class statements also handle details such as metaclass namespace preparation, decorators, and the compiler's handling of the `__class__` closure that can support zero-argument `super()` inside a method. An arbitrary class statement needs those semantics preserved when translated.

## Inspect class identity and inheritance

[class_objects.py](../../code/part-2-collections-and-runtime/08-type-and-classes/class_objects.py) runs a class statement inside a factory, compares it with a dynamic class, and tests an instance of a subclass. Run from the repository root.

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

## Observe a custom metaclass

[metaclass_probe.py](../../code/part-2-collections-and-runtime/08-type-and-classes/metaclass_probe.py) logs class creation and the later call of the class as separate events. The trace keeps the usual behavior by delegating through `super()`.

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

`CatalogueMeta.__prepare__` runs before the body, and `CatalogueMeta.__new__` receives its namespace after execution. Because `CatalogueEntry` is an instance of `CatalogueMeta`, calling `CatalogueEntry(...)` runs the metaclass's `__call__`. The standard behavior delegated to here creates an instance with `__new__` and initializes it with `__init__` when the result is an instance of the class. Lesson 10 covers cases where a simpler class hook can handle customization.

## Recap

- A class statement executes a body and binds the class object produced from its namespace.
- A base class provides inherited behavior. A metaclass determines the type of the class object and participates in how that class is created.
- `type(value)` asks for the exact class. Three-argument `type` builds a class, and `isinstance` is the usual question when subclasses are acceptable.
