# 03 — Functions, scope, and decorators

[Roadmap](../ROADMAP.md) · [Previous · 02 — Expressions and control flow](02-expressions-and-control-flow.md) · [Next · 04 — Exceptions and resource ownership](04-exceptions-and-resource-ownership.md)

**Goal.** Explain what a definition creates, how a call binds arguments, and which bindings a function can observe after its defining scope returns.

## A definition runs before its function body

Why does the second result contain a tag from the first call? Find the moment the list is created.

```python
def tag_with_shared_default(tag, tags=[]):
    tags.append(tag)
    return list(tags)

first = tag_with_shared_default("fiction")
second = tag_with_shared_default("history")
```

During definition Python creates the empty list and stores it as a default. On each call that omits `tags`, parameter binding assigns that same list to the local name. The body mutates it and makes a separate shallow copy for the caller. Thus `first` keeps one item while `second` has two.

Executing a `def` creates a function object and binds its name. Each later call supplies bindings for that invocation's parameters.

When a function needs independent state per call, choose an immutable sentinel default such as `None` and create the list inside the body. That moves allocation to the call phase. A function's explicit `return expression` supplies the result. Bare `return` and falling off the end return `None`.

| Signature element | Call behavior |
| --- | --- |
| `isbn, /` | The caller supplies `isbn` by position. |
| `title="Untitled"` | A positional-or-keyword parameter uses its default if omitted. |
| `*tags` | Extra positional values are collected into a tuple. |
| `owner` after `*tags` | The caller must supply this required parameter by keyword. A bare `*` also introduces keyword-only parameters. |
| `**fields` | Extra keyword arguments go into a dict. |

In a call, `*` expands an iterable into positional arguments and `**` expands a mapping into keyword arguments. Duplicate assignments to a parameter raise `TypeError`. [Function definitions](https://docs.python.org/3.14/reference/compound_stmts.html#function-definitions) · [Calls](https://docs.python.org/3.14/reference/expressions.html#calls)

## Bindings can outlive their defining call

A read in an ordinary function can resolve to a local binding, an enclosing function binding, a module global, or a built-in. A binding operation such as assignment normally makes a name local throughout the function block. Reading such a local before it has been bound can raise `UnboundLocalError`. `global calls` targets the module binding, and `nonlocal count` targets an existing binding in an enclosing function.

A closure can retain access to an enclosing binding after the enclosing call returns. `make_counter` creates a fresh binding per call, so two counters can advance independently. The three loop lambdas created by one comprehension share one enclosing binding for `number`, and all see its final value when called. Giving each lambda its own default value captures the value at definition time. A lambda's body is a single expression.

## Decoration transforms the definition

```python
@count_calls
def register(isbn, /, title="Untitled", *tags, owner, **fields):
    return isbn, title, tags, owner, fields
```

When the definition runs, Python calls the decorator with the new function and binds `register` to the decorator's result. The wrapper later increments the count whenever a caller invokes it. With multiple decorators, the decorator closest to the `def` is applied first. `functools.wraps` preserves metadata and exposes `__wrapped__`. That lets `inspect.signature` show the original signature here even though the wrapper accepts `*args` and `**kwargs`.

In the default annotation mode in Python 3.14, function annotations are evaluated on demand. The annotation in `deferred` can name `CatalogEntry` before its class definition runs. Reading `deferred.__annotations__` after that definition resolves the name. The function's body still accepts any value passed by its callers. [Execution model](https://docs.python.org/3.14/reference/executionmodel.html) · [Deferred annotation evaluation in Python 3.14](https://docs.python.org/3.14/whatsnew/3.14.html#pep-649-pep-749-deferred-evaluation-of-annotations)


### Worked variations · Follow a call, then compare the closures

For `register("978-000", "Dune", "fiction", owner="Ada", year=1965)`, the wrapper receives the call first. It forwards the original arguments and the underlying function binds the first two positional values to `isbn` and `title`. The surplus string enters `tags`, `owner` binds directly, and `year` enters `fields`. The output's tuple records the result for each parameter kind.

Compare these two ways to build functions from the same loop values.

```python
late = [lambda: number for number in range(3)]
captured = [lambda number=number: number for number in range(3)]
```

The first form reads a shared cell when called. Its final value is `2`. The second reads the iteration's current value while evaluating each default. Predict the two result lists, then compare them with the `closures` line below.

Run the [function object experiment](../../code/part-1-syntax-and-semantics/03-functions-scope-and-decorators/function_objects.py).

```bash
python3 -B code/part-1-syntax-and-semantics/03-functions-scope-and-decorators/function_objects.py
```

```text
signature: (isbn, /, title='Untitled', *tags, owner, **fields)
bound: ('978-000', 'Dune', ('fiction',), 'Ada', {'year': 1965})
decorator calls: 1
bare star: Dune (1965)
shared default: ['fiction'] ['fiction', 'history']
independent closure cells: 1 2 101
closures: [2, 2, 2] [0, 1, 2]
deferred annotation resolved: True
annotations don't validate: a string
```

## Imports, classes, types, and generators at a glance

| Form | What happens in the example |
| --- | --- |
| `import math as maths` and `from collections import Counter, deque as Queue` | Import binds the module or selected objects under the requested names. Parentheses let the selected names span lines. |
| `from .labels import package_label` | A leading dot resolves the name relative to the current package. A second dot would start from its parent. |
| `from examples_package import *` | The package exports the names listed in `__all__`. An explicit import keeps the binding visible in the importing source. The future import at the top demonstrates its special placement and uses `generator_stop`, which is already mandatory in current Python. |
| `class Shelf[T = str](Parent): ...` | The header declares a generic subclass and the suite defines its methods. Executing the class statement creates a class object. |
| `type BookKey = tuple[str, int]` | The soft keyword `type` introduces a type alias. `__value__` on this alias exposes its evaluated right-hand side. |
| `type Bucket[T = str] = list[T]` | A type parameter can have a default. A colon can declare a bound or a tuple of constraints. `*Parts` and `**Args` declare a variadic sequence of types and a callable's parameter specification, respectively. |
| `yield` and `yield from` | A `def` containing `yield` is a generator function. A call creates a generator, while iteration starts or resumes its body. `yield from` delegates iteration to another iterable. |

Type alias declarations and the square-bracket type parameter syntax were added in Python 3.12. Defaults in type parameter lists were added in Python 3.13. The inline class and generator forms lead into lessons [08](../part-2-collections-and-runtime/08-type-and-classes.md) and [11](../part-2-collections-and-runtime/11-iterators-generators-and-lazy-work.md). [Simple statements](https://docs.python.org/3.14/reference/simple_stmts.html) · [Type parameter lists](https://docs.python.org/3.14/reference/compound_stmts.html#type-parameter-lists)

Run the [modern syntax examples](../../code/part-1-syntax-and-semantics/03-functions-scope-and-decorators/modern_forms.py).

```bash
python3 -B code/part-1-syntax-and-semantics/03-functions-scope-and-decorators/modern_forms.py
```

```text
imports: 9 2 3 reading list
alias: tuple[str, int]
type parameter default: str
bound: Parent
constraints: ['str', 'int']
variadic kinds: TypeVarTuple ParamSpec
class and generic function: base Dune
generator function: ['opening', 'middle', 'closing']
```

## Recap

- Separate definition time, call time, and first iteration when reasoning about functions.
- Closures retain access to bindings. Defaults evaluate during definition.
- Decorators transform the object bound to the defined name. Annotations provide information for tools and runtime consumers that choose to consult them.

## Check your understanding

Which value is saved as the default, and which comes from the closure?

```python
def build(base):
    def add(amount=base):
        return base + amount
    base += 1
    return add

print(build(4)(), build(8)(1))
```

<details>
<summary>Answer</summary>

It prints `9 10`. In the first call, the default captures `4` at definition, and the closure later reads `5` from that call's cell. The second call has its own cell, with final value `9`, and the explicit `1` supplies the argument.

</details>
