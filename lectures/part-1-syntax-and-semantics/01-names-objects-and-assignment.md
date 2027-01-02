# 01 — Names, objects, and assignment

[Roadmap](../ROADMAP.md) · [Next · 02 — Expressions and control flow](02-expressions-and-control-flow.md)

**Goal.** Predict which objects change and which names change their bindings when a Python program runs.

## Bindings and identity

Which list changes when the function calls `append`, and which name changes when the function assigns a new list?

```python
def add_tag(tags):
    tags.append("queued")
    tags = ["local"]
    return tags

tags = ["new"]
alias = tags
returned = add_tag(alias)
```

Follow these three steps before seeing the output:

1. `alias = tags` points both caller names at the original list.
2. Calling `add_tag(alias)` binds the parameter to that same list. `append` edits the list every existing name sees.
3. The assignment in the function moves only its local name to a new list. The return value gives the caller a name for that new list.

```mermaid
flowchart LR
    A["caller: tags"] --> L["original list"]
    B["caller: alias"] --> L
    C["callee: tags before reassignment"] --> L
    D["callee: tags after reassignment"] --> N["new local list"]
```

Every object has an identity, a type, and a value. `a is b` asks whether there is one object behind both expressions. `a == b` asks for value equality as defined by the operands. Equal lists can have distinct identities and can subsequently diverge. Use `x is None` when testing the singleton and use `==` for comparing ordinary values.

| Expression | Observable effect for these operands |
| --- | --- |
| `alias += ["urgent"]` | A list implements in-place addition. Both names still refer to the list, and both see the new item. |
| `alias = alias + ["archived"]` | List concatenation produces a new list. Only `alias` is rebound. |
| `marks += ("queued",)` | Tuple concatenation supplies a replacement object here. The other name retains the original tuple. |

Augmented assignment evaluates the target once. It evaluates the right-hand side and then tries the in-place operation when the type supports it, falling back to ordinary operation dispatch when needed. It still assigns the result back to the target. That final assignment matters when the target is an item or attribute. A tuple's slots are fixed and can refer to objects whose contents change. In `record[1] += ["classic"]`, the list appends the value before Python tries to assign it back to the tuple slot. The assignment fails, and the append is already visible through the tuple. [Python data model](https://docs.python.org/3.14/reference/datamodel.html#objects-values-and-types) · [Augmented assignment](https://docs.python.org/3.14/reference/simple_stmts.html#augmented-assignment-statements)

## Assignment forms at a glance

- Simple assignment can target a name, an attribute, or an item. Chained assignment evaluates the right-hand side once and assigns its object to every target.
- Unpacking distributes iterable items over targets. A starred target collects the remaining items into a list. In `left, right = right, left`, the right-hand side is evaluated before the left-hand assignments.
- An annotated assignment attaches type information under the rules of its scope. The local declaration `topic_count: int = len(topics)` binds the value and lets a static checker reason about the name. A type annotation itself supplies no automatic runtime check.
- `del name` removes a binding. `del fields["draft"]` asks the mapping to remove an item. In the example, removing the name `title` leaves its former value reachable through `fields`.


### Worked variations · Change the operation

```python
alias += ["urgent"]
alias = alias + ["archived"]
```

After the first line, the two names still share the original list. The second expression constructs a new list before rebinding `alias`, so `tags` contains `"urgent"` and lacks `"archived"`. Compare the two lines of the trace that start with `list`.

Now assign through a tuple slot.

```python
record = ("978-000", ["history"])
try:
    record[1] += ["classic"]
except TypeError:
    print(record[1])
```

Predict the list after the failure. Python retrieves the list and extends it, then attempts to store it back into the tuple. The write to the tuple fails, but the list already contains `"classic"`. The experiment first adds `"fiction"` to the list, so its captured result has three entries.

Run the [binding experiment](../../code/part-1-syntax-and-semantics/01-names-objects-and-assignment/bindings.py) from the repository root.

```bash
python3 -B code/part-1-syntax-and-semantics/01-names-objects-and-assignment/bindings.py
```

```text
after call: ['new', 'queued'] ['local'] True
list +=: ['new', 'queued', 'urgent'] True
list +: ['new', 'queued', 'urgent'] ['new', 'queued', 'urgent', 'archived'] False
tuple +=: ('new', 'queued') ('new',) False
nested mutation: ('978-000', ['history', 'fiction'])
assignment back failed: 'tuple' object does not support item assignment
nested list after +=: ['history', 'fiction', 'classic']
equal lists: True False True
unpacked: Dune ['fiction', 'desert'] 1965 2
after del: {'title': 'Dune'} False
```

The first line separates mutation from rebinding across a function boundary. The two additions then make the effect on aliases visible. This way of tracing names also explains the shared default argument in [lesson 03](03-functions-scope-and-decorators.md).

## Source and literal forms at a glance

A logical line can span physical lines. Python implicitly joins lines inside parentheses, brackets, and braces. A backslash at the end of a line also joins it to the next line. A header such as `if condition:` introduces a suite, usually written as indented lines. Several simple statements can share that header line when separated by `;`. A `#` outside a string starts a comment. Source defaults to UTF-8. A comment such as `# coding: utf-8` on the first or second line can explicitly declare the encoding.

Identifiers can include Unicode letters. Reserved keywords such as `if` and `class` have fixed roles. Soft keywords such as `match`, `case`, `_`, and `type` have special roles only in specified grammar positions. Elsewhere, they are ordinary names. This experiment uses `match` as a variable.

| Literal family | Forms to recognize |
| --- | --- |
| Numeric | Decimal, binary `0b`, octal `0o`, hexadecimal `0x`, digit separators, exponent notation, and imaginary suffix `j`. |
| Singleton forms | `True`, `False`, `None`, and `...` for `Ellipsis`. `NotImplemented` is a built-in name for another singleton used by operation dispatch. |
| String and bytes | Single or double delimiters, triple quotes, adjacent literal concatenation, escapes, `r` to preserve most backslashes, and `b` for bytes. |
| Interpolated string | `f"{value!r:>7}"` applies a conversion and a format specifier. The debug form `f"{value=}"` includes the expression text. |
| Template string | `t"label={label!r:>7}"` creates a `string.templatelib.Template` in Python 3.14. It keeps literal strings and interpolation metadata separate. |

Both f-strings and t-strings evaluate their interpolation expressions. The difference is what happens next. The f-string evaluates to the final string. The t-string keeps the interpolation's value, expression text, conversion, and format spec available for a later consumer. Raw prefixes can be combined as `fr` or `rt`. Python requires a raw string to end with an even number of consecutive backslashes immediately before its closing delimiter. [Lexical analysis](https://docs.python.org/3.14/reference/lexical_analysis.html) · [Template string literals](https://docs.python.org/3.14/whatsnew/3.14.html#pep-750-template-string-literals)

Run the [source forms](../../code/part-1-syntax-and-semantics/01-names-objects-and-assignment/source_forms.py) on Python 3.14.

```bash
python3 -B code/part-1-syntax-and-semantics/01-names-objects-and-assignment/source_forms.py
```

```text
numbers: (1024, 10, 10, 10, 6.02e+23, (2+3j)) 10
singletons: True False None Ellipsis NotImplemented
inline suite: read 4
adjacent strings: reading
escapes: 'line\nnext\té' 'line\\n' b'A\n'
triple-quoted: 'line one\nline two'
formatted:   'ten' total=10 record\10
raw template: ('record\\', '')
identifiers: plain name 3
template: ('label=', '')
interpolation: ten label r >7
```

## Syntax survey index

| To review | Go to |
| --- | --- |
| Source layout, literal families, names, assignment, unpacking, and deletion | This lesson's two examples |
| Operators, calls, subscripts, displays, comprehensions, conditionals, loops, and matching | [02 — Expressions and control flow](02-expressions-and-control-flow.md) |
| Functions, binding, decorators, import forms, class headers, typing, and generator syntax | [03 — Functions, scope, and decorators](03-functions-scope-and-decorators.md) |
| Exception forms, context managers, and async syntax | [04 — Exceptions and resource ownership](04-exceptions-and-resource-ownership.md) |

Use the [Python 3.14 grammar](https://docs.python.org/3.14/reference/grammar.html) when you need to look up a particular form.

## Recap

- Assignment binds a target to a result. Mutation changes an existing object and is visible through aliases.
- Follow the actual type when reasoning about operators such as `+=`.
- The same characters can have distinct roles in source. Check the token's grammatical position and the kind of literal it starts.

## Check your understanding

Which object does `old` refer to at the end?

```python
items = ["a"]
old = items
items = items + ["b"]
del items
print(old)
```

<details>
<summary>Answer</summary>

The output is `['a']`. Concatenation makes a new list and the assignment binds `items` to it. Deleting that binding leaves `old` linked to the original list.

</details>
