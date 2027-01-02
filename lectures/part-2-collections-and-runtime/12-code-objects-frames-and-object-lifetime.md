# 12 — Code objects, frames, and object lifetime

[Roadmap](../ROADMAP.md) · [Previous · 11 — Iterators, generators, and lazy work](11-iterators-generators-and-lazy-work.md) · [Next · 13 — Imports, packages, and entry points](../part-3-python-projects/13-imports-packages-and-entry-points.md)

**Goal.** Separate instructions, function state, and live execution, then use references to explain what keeps an object alive.


Why can two calls run the same compiled instructions and produce different results using the same argument? Inspect this simplified version of the factory.

```python
def make_adjuster(offset):
    def adjust(value, scale=2):
        return value * scale + offset
    return adjust

low = make_adjuster(3)
high = make_adjuster(10)
print(low(4), high(4))
```

The calls print `11 18`. To explain the difference, trace when each piece of state first appears.

## Source, function, and frame

CPython compiles Python source into code objects containing bytecode and metadata. For example, `compile(source, filename, "exec")` produces code without executing it. Executing a `def` statement creates a function object from code and attaches runtime state such as a globals namespace, evaluated defaults, and any closure cells. Calling the function gives its execution a frame with local bindings, position, and a link to its caller. Recursive or simultaneous calls can have distinct frames running the same code.

| Object | Inspect | What it tells you |
| --- | --- | --- |
| Code object | `fn.__code__`, `co_name`, `co_freevars`, `dis.get_instructions(fn)` | What was compiled, including which names the code expects from a closure. |
| Function | `inspect.signature(fn)`, `fn.__globals__`, `inspect.getclosurevars(fn)` | What call interface, globals, and closure values the function carries. |
| Frame | `frame.f_code`, `frame.f_locals`, `frame.f_back` | What code a live execution is using, its current local bindings, and its caller. |

`make_adjuster` returns two functions created from one nested definition in this CPython run. They share the compiled code, but their `offset` cells come from different calls to the factory. `offset` is named in the code metadata without storing `3` or `10` as the closure value there. The `adjust` call combines the function's captured offset with the current argument and its default scale. [Python data model](https://docs.python.org/3.14/reference/datamodel.html#internal-types) · [Python inspect](https://docs.python.org/3.14/library/inspect.html)

```mermaid
flowchart LR
    A["Compiled adjust code"] --> B["Function with offset 3"]
    A --> C["Function with offset 10"]
    B --> D["Active call frame"]
    C --> E["Another call frame"]
```

## Reading instructions and live locals

`dis.get_instructions` shows CPython's compiled instructions. This experiment displays the two arithmetic operations so that they can be matched to `value * scale + offset`. The instruction names and argument formats are from CPython 3.14.4. Bytecode may differ across versions and implementations. Inspect the source and the function signature first when an explanation only requires portable behavior. [Python dis](https://docs.python.org/3.14/library/dis.html)

The example copies a few local values for printing. Retaining a frame can retain its locals and the calling frame. The example deletes its local `frame` reference in `finally` so the frame does not keep a reference to itself through that name. Python implementations can omit `inspect.currentframe()` support. Debuggers and tracebacks can also hold on to frame references so that local values remain available after an error. [Python frame inspection](https://docs.python.org/3.14/library/inspect.html#the-interpreter-stack)


### Worked variations · Change the closure, then the active call

1. The nested source produces one compiled code object in this CPython run. Its metadata says it needs an `offset`. There is no particular offset value in its multiplication and addition instructions.
2. Each execution of the factory creates a new function with access to that execution's `offset` cell. The probe observes two function identities and one code identity.
3. Calling either function creates a frame carrying the current `value` and `scale`. The two calls both use 4 and 2. Their different frames read offset 3 and offset 10 from the respective function's environment.
4. Vary `scale` in `low(4, scale=3)` and the result becomes 15. The explicit argument changes that call's frame while the function still uses the same code and offset cell.

### Worked experiment · Two closures and their frames

Run from the repo root. [code_and_frames.py](../../code/part-2-collections-and-runtime/12-code-objects-frames-and-object-lifetime/code_and_frames.py)

```sh
python3 code/part-2-collections-and-runtime/12-code-objects-frames-and-object-lifetime/code_and_frames.py
```

```text
same function: False
same code: True
signature: (value, scale=2)
closure name: True
closure values: 3 10
CPython arithmetic instructions: [('BINARY_OP', '*'), ('BINARY_OP', '+')]
active code: adjust
caller: main
locals: {'value': 4, 'scale': 2, 'offset': 3, 'result': 11}
first result: 11
active code: adjust
caller: main
locals: {'value': 4, 'scale': 2, 'offset': 10, 'result': 18}
second result: 18
```

## Lifetime follows references

`del name` removes that binding. An object can remain reachable through another name, a container, a closure, or a frame. A weak reference can observe a weak-referenceable object without keeping it alive. Calling it returns the target if available or `None` after it is gone, and retaining the result creates a strong reference while that result is held.

CPython combines reference counting with cycle detection. The experiment disables automatic cyclic collection to separate them. Removing the last strong reference to the acyclic node immediately clears the weak reference in this run. The other node points to itself, so after its outer name is deleted it survives until the explicit `gc.collect()` detects the unreachable cycle. In both cases the experiment checks availability through the weak reference and avoids depending on how many objects the collector reports. It restores the previous automatic collection setting when finished. [Python weak references](https://docs.python.org/3.14/library/weakref.html) · [Python garbage collector](https://docs.python.org/3.14/library/gc.html)

Python permits unreachable objects to be collected and leaves collection timing to the implementation. Use `with`, `try`/`finally`, or an explicit close operation to manage external resources whose lifetime must end at a known point. [Python object lifetime model](https://docs.python.org/3.14/reference/datamodel.html#objects-values-and-types)


Compare the two shapes before running the capture.

```mermaid
flowchart LR
    A["acyclic name"] --> N["acyclic node"]
    L["alias name"] --> N
    C["cyclic name"] --> S["cyclic node"]
    S -->|"link"| S
```

With cycle detection temporarily disabled, deleting the `acyclic` binding leaves the alias arrow. Deleting the alias drops the last strong reference and the weak reference clears. The self-link still holds the cyclic node after its last name is removed. Explicit collection detects the unreachable cycle and then clears the weak reference.

### Worked experiment · Acyclic and cyclic references

Run from the repo root. This is the observed result on CPython 3.14.4. [object_lifetime.py](../../code/part-2-collections-and-runtime/12-code-objects-frames-and-object-lifetime/object_lifetime.py)

```sh
python3 code/part-2-collections-and-runtime/12-code-objects-frames-and-object-lifetime/object_lifetime.py
```

```text
another strong reference: True
acyclic after last name: True
cycle before explicit collection: True
cycle after explicit collection: True
```

## Recap

- Code is the compiled recipe, a function carries its environment, and a frame describes an active or suspended execution.
- Inspect objects to locate a binding or caller. Treat bytecode and frame support as implementation details.
- Trace strong references to find what keeps an object reachable. Use explicit cleanup for resources that need a predictable lifetime.

## Check your understanding

Why can a closure keep an otherwise unreachable object available through a weak reference?

```python
import weakref

class Node:
    pass

def observer(node):
    return lambda: node

value = Node()
reference = weakref.ref(value)
read = observer(value)
del value
print(reference() is read())
```

<details>
<summary>Answer</summary>

It prints `True`. The cell captured by `read` holds the node, so deleting the global name leaves a strong reference in that cell. The weak reference can still return the object without itself keeping it alive.

</details>
