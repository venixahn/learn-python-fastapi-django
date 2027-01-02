# 02 — Expressions and control flow

[Roadmap](../ROADMAP.md) · [Previous · 01 — Names, objects, and assignment](01-names-objects-and-assignment.md) · [Next · 03 — Functions, scope, and decorators](03-functions-scope-and-decorators.md)

**Goal.** Predict evaluation order, short-circuiting, and control-flow exits from the expression or statement you see.

## Evaluate only what the expression asks for

How many times does Python call `observed` in this excerpt? Predict which expressions produce a value without entering the function.

```python
def observed(label, value):
    print("evaluated:", label)
    return value

empty = []
print(empty and observed("right of and", 0))
print(0 < observed("middle", 3) < 5)
```

Start with `empty and observed("right of and", 0)`. An empty list is false in a Boolean context, so `and` returns that list. The function call never runs. `or` returns the first truthy operand or the last operand if none are truthy. `not` always produces a Boolean. A conditional expression `yes if test else no` evaluates the test first and only evaluates the selected branch.

A comparison chain like `0 < middle() < 5` evaluates its middle expression once. The second comparison runs only if the first succeeds. The sequence in the captured output contains a single message from the middle expression.

| Expression family | What to remember |
| --- | --- |
| Arithmetic and unary | `*` binds more tightly than `+`. Exponentiation binds ahead of a unary operator on its left, so `-2**2` is `-(2**2)`. Exponentiation groups from the right. `//` floors the quotient, so `-7 // 2` is `-4`. |
| Bit operations | `~`, `<<`, `>>`, `&`, `^`, and `\|` operate on integers in the example. Other types can give some of the same operators their own semantics. |
| Comparison and identity | `<`, `<=`, `>`, `>=`, `==`, and `!=` compare operands. `is` and `is not` compare identity. `in` and `not in` test membership. |
| Attribute, call, and subscript | `obj.name` looks up an attribute. `f(...)` calls a callable. `obj[key]` and `obj[start:stop:step]` dispatch to the operand's access behavior. Built-in sequence slices exclude the stop position. |
| Displays and unpacking | `[*parts, last]` unpacks into a list. `{key: value, **mapping}` unpacks into a dict, where a later value wins for an equal key. A trailing comma makes `(3,)` a one-item tuple. A set display uses `{3}`, and `{}` is an empty dict. |
| Comprehensions and generators | A list, dict, or set comprehension builds a container. A generator expression produces its subsequent items on demand. The iterable expression in its leftmost `for` is evaluated when the generator expression is created. |
| Assignment expression | `(size := len(book))` binds a name and produces its value. Inside this list comprehension, `book` is local to the comprehension and `size` binds in the containing function. |

Comma-separated and starred subscripts pass a tuple as the key. The `ShowKey` example echoes that key, including a `slice` object when a colon appears in one of its positions. The script also tries `@` with two lists. The interpreter accepts it as matrix multiplication syntax, then raises `TypeError` because lists do not implement the operation. Raising at evaluation time tells you that the syntax parsed successfully. [Expressions and precedence](https://docs.python.org/3.14/reference/expressions.html)


### Worked variations · Reuse a value or skip it

For the chain, Python evaluates the middle expression once and reuses the resulting `3` for the two comparisons. Move the call to the rightmost position in `4 < 3 < observed("last", 5)` and the failed first comparison skips the call entirely.

The bitwise row in the trace also includes `0b1100 >> 2`. Shifting the binary `1100` right by two positions gives `11`, or decimal `3`. A shift is an operation on the integer, regardless of the base used to write it. Compare that with `0b0011 << 2`, which produces decimal `12`.

Run the [expression experiment](../../code/part-1-syntax-and-semantics/02-expressions-and-control-flow/expressions.py).

```bash
python3 -B code/part-1-syntax-and-semantics/02-expressions-and-control-flow/expressions.py
```

```text
arithmetic: 13 27 3.5 -4 1 -4
bits: -4 12 3 8 14 6
boolean: [] default True
conditional: empty
evaluated: middle
chained: True
access: Beloved ['Emma', 'Kindred'] ['Beloved', 'Emma'] True
subscript keys: (1, 2) (1, 2) (slice(1, None, None), 2)
comparison: True True False
identity: True
displays: ['Dune', 'Emma', 'Sula'] {'owned': 2} (3,) {3}
calls: DUNE 8 3
comprehensions: ['Dune', 'Emma'] 7 {'Dune': 4, 'Emma': 4, 'Kindred': 7, 'Beloved': 7} ['B', 'D', 'E', 'K']
generator expression: DUNE EMMA
matrix multiplication: unsupported operand type(s) for @: 'list' and 'list'
```

## Follow the exit path

An `if` statement selects the first true branch among `if` and any `elif` clauses, and falls back to an optional `else`. `pass` supplies an empty action in a place where syntax requires a statement. `assert condition, message` expresses a development invariant. Python can omit assertions when running with `-O`, so validation that users depend on needs an ordinary check.

A loop's `else` runs on exhaustion of the `for` iterable or when the `while` condition goes false. A `break` skips the `else`. A `continue` skips the rest of one iteration. In the experiment, a hit prints a result and a miss reaches the loop's `else`.


Here is the control-flow portion of the search.

```python
for item in items:
    if not item:
        continue
    if item == "Dune":
        print("found:", item)
        break
else:
    print("search exhausted")
```

With `["", "Emma", "Dune"]`, the empty string advances to the next iteration and the match breaks the loop. Remove the target and the loop completes normally, so its `else` prints. Even an empty input reaches that suite.

## Match data by shape

`match` evaluates the subject and considers cases in order. A structural pattern can check the subject and extract names from it. A guard runs after the pattern matches, with these names already bound. A false guard passes control to the next candidate.

| Pattern | What it does |
| --- | --- |
| `{"title": str(title), **metadata}` | Match a mapping with the required key, capture its string value, and collect the remaining entries. |
| `["book", str(title), *rest] as row` | Match an eligible sequence of the stated shape, capture trailing elements, and bind the whole subject to `row`. Strings themselves do not match sequence patterns. |
| `Book("Dune")` and `Book(title=title)` | Match a `Book` instance and inspect an attribute. The positional pattern in this example maps through `Book.__match_args__`. |
| `Status.RETURNED` | Look up and compare a qualified value. A bare name like `state` is a capture pattern in this position. |
| `(True \| None)` and `_` | Match either singleton in the grouped OR pattern, or match anything without binding a name with the wildcard. |

Pattern matching was added in Python 3.10. Use separate cases when alternatives need different captures. Alternatives in a single OR pattern must bind the same names. [Compound statements](https://docs.python.org/3.14/reference/compound_stmts.html#the-match-statement)


### Worked variation · A successful pattern and a failed guard

In `case {"title": str(title), **metadata} if title:`, the record `{"title": ""}` has the right shape and type. It binds `title` to an empty string and then fails the truth test. This function proceeds to its later cases and ultimately returns `"other"`. The populated record in the trace passes both stages.

Run the [control-flow experiment](../../code/part-1-syntax-and-semantics/02-expressions-and-control-flow/control_flow.py).

```bash
python3 -B code/part-1-syntax-and-semantics/02-expressions-and-control-flow/control_flow.py
```

```text
state: ready
found: Dune
search exhausted
remaining: 2
remaining: 1
condition ended the while loop
mapping Emma with ['year']
sequence Kindred with tail [1979]; length 3
Dune instance
book keyword pattern: Beloved
qualified value pattern
special value
other
```

## Recap

- Evaluate the branch that will actually run. Look for short-circuits, skipped branches, and references that are evaluated only once.
- A comprehension builds a container in scope, while a generator expression leaves work for iteration.
- Read a loop's `else` as normal completion and a match case as a structural test followed by an optional guard.

## Check your understanding

Which print runs, and what integer becomes the loop's subject?

```python
bits = 0b1000 >> 2
for value in (bits,):
    if value == 1 and print("right side"):
        break
else:
    print("finished", value)
```

<details>
<summary>Answer</summary>

The shift gives `2`. The equality is false, so `and` skips the print on its right. The only iteration finishes without a break and the loop prints `finished 2`.

</details>
