# 15 — Typing and API boundaries

[Roadmap](../ROADMAP.md) · [Previous · 14 — Environments, dependencies, and distribution](14-environments-dependencies-and-distribution.md) · [Next · 16 — Testing, tooling, and releases](16-testing-tooling-and-releases.md)

**Goal.** Use a structural contract to keep type information through a collection pipeline, and give external data an explicit runtime validation boundary.

## Keep the concrete type through a generic pipeline

`unique_by_isbn[T: HasISBN]` accepts an iterable of values with a readable string `isbn` and yields the same concrete item type `T`. `HasISBN` is a `Protocol`. A class such as `Book` satisfies it by providing that attribute without inheriting from the protocol. A read-only property on the protocol describes the access the function needs and permits a frozen dataclass to satisfy it. The bound lets the checker accept `item.isbn` and infer that an `Iterator[Book]` yields items with `title` as well. [Mypy protocols](https://mypy.readthedocs.io/en/stable/protocols.html)

At runtime the generator looks up an attribute the usual way. The annotations neither do the lookup nor enforce the contract. Type checkers follow calls and assignments ahead of execution. This matters for lazy code where the first invalid access may be far from the call site.

## Validate before constructing a domain object

`json.loads` accepts text from outside the program and its type signature is flexible. Giving its result an `object` annotation makes the next step explicit. Confirm the shape and narrow each value with `isinstance` before passing it to the domain object. The validator also checks the nonblank requirement, a value-level constraint that `str` alone cannot express.

The `NonBlank` alias carries metadata through `Annotated`. A static checker treats it as `str`; a runtime consumer can decide what to do with the metadata. The explicit validator in this lesson enforces the rule. Reading `get_type_hints(..., include_extras=True)` displays the alias object for the modern `type` declaration. Inspecting the alias's `__value__` reveals the annotated value and its metadata. Compare the direct dataclass call with the checked decoder. [Python typing documentation](https://docs.python.org/3.14/library/typing.html#typing.Annotated)

```mermaid
flowchart LR
    Text["Incoming JSON text"] --> Parse["Decode to Python objects"]
    Parse --> Validate["Check shape and field values"]
    Validate --> Book["Build a typed Book"]
    Book --> Use["Use in a protocol-based pipeline"]
```

## Compare execution with static analysis

[contract.py](../../code/part-3-python-projects/15-typing-and-api-boundaries/contract.py) validates JSON, deduplicates good values, and rejects a number in a title field. Run from the repository root.

```bash
python3 -B code/part-3-python-projects/15-typing-and-api-boundaries/contract.py
```

```text
deduplicated: ['The Odyssey']
alias: NonBlank
metadata: ('nonblank',)
direct construction: ''
boundary rejected: title must be a nonblank string
```

[static_error.py](../../code/part-3-python-projects/15-typing-and-api-boundaries/static_error.py) intentionally supplies strings to the pipeline. Executing this script creates a generator. Its body has yet to run.

```bash
python3 -B code/part-3-python-projects/15-typing-and-api-boundaries/static_error.py
```

```text
generator created: generator
```

Install the checker into an activated virtual environment with `python -m pip install mypy==1.19.1`. Then run both checks from the repository root. The second command exits with status 1.

```bash
python -m mypy --strict code/part-3-python-projects/15-typing-and-api-boundaries/contract.py
```

```text
Success: no issues found in 1 source file
```

```bash
python -m mypy --strict code/part-3-python-projects/15-typing-and-api-boundaries/static_error.py
```

```text
code/part-3-python-projects/15-typing-and-api-boundaries/static_error.py:5: error: Value of type variable "T" of "unique_by_isbn" cannot be "str"  [type-var]
Found 1 error in 1 file (checked 1 source file)
```

A runtime test for this particular misuse would need to advance the generator. The static check reports the invalid argument at the call site. In lesson 16 the importer uses the same pattern of parsing input as unknown data and checking required fields before persistence.

## Recap

- A protocol defines operations or attributes a consumer needs. A type variable preserves the caller's concrete type through the operation.
- Use static checks at code boundaries and explicit runtime checks at external-data boundaries.
- `Annotated` carries metadata for tools that elect to inspect it.
