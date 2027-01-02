# 13 — Imports, packages, and entry points

[Roadmap](../ROADMAP.md) · [Previous · 12 — Code objects, frames, and object lifetime](../part-2-collections-and-runtime/12-code-objects-frames-and-object-lifetime.md) · [Next · 14 — Environments, dependencies, and distribution](14-environments-dependencies-and-distribution.md)

**Goal.** Explain why Python executes a module, where it looks for one, and why the same file can behave differently when run by path or by module name.

Run the same source file as a script and as a module. Both runs set `__name__` to `"__main__"`. Why can only one of them resolve `from .catalog import TITLE`? Keep track of the module being executed and the package context Python uses to resolve that import.

## Resolve, cache, execute, bind

An import has two visible jobs. It obtains a module object and binds a name in the caller. The first look is in `sys.modules`, the interpreter-wide mapping from fully qualified import names to modules. Otherwise, finders look for a module specification and a loader uses it to initialize the module. The common path-based finder searches locations from `sys.path` for a top-level name, or from a parent package's `__path__` for a child. Other finders can supply built-in or frozen modules.

During loading, Python puts the module object in `sys.modules` before executing its top-level code. That permits a dependency to refer to a partially initialized module. After success, ordinary imports of that name reuse the existing object and its module globals. The first experiment separates discovery from execution. Asking `find_spec("reading_demo.catalog")` locates the child without running its code, although it imports the parent first. A regular package uses `__init__.py`; Python also supports namespace packages assembled from package directories without that file. [Python import system](https://docs.python.org/3.14/reference/import.html)

```mermaid
flowchart LR
    Start["Import qualified name"] --> Cache{"Cached module?"}
    Cache -->|"Yes"| Bind["Bind the requested name"]
    Cache -->|"No"| Find["Find a specification and loader"]
    Find --> Create["Create and cache module"]
    Create --> Execute["Execute top-level code"]
    Execute --> Bind
```

## Look up a module before deciding to execute it

The probe asks two different questions of the import system.

```python
name = "reading_demo.catalog"
spec = importlib.util.find_spec(name)
first = importlib.import_module(name)
second = importlib.import_module(name)
```

1. Finding the child requires consulting the parent's package path, so Python loads `reading_demo`. The specification tells us where `catalog.py` lives while the child itself remains absent from `sys.modules`.
2. The first import initializes the child. The line `executing reading_demo.catalog` comes from the module body, so it marks execution and differs from the earlier location report.
3. The second import gets the already-initialized object. The identity expression in the probe compares both references to the exact object stored under the qualified name.

## Catch a circular import at the point it fails

[inspect_imports.py](../../code/part-3-python-projects/13-imports-packages-and-entry-points/inspect_imports.py) loads [catalog.py](../../code/part-3-python-projects/13-imports-packages-and-entry-points/reading_demo/catalog.py) twice, then reproduces a cycle. [alpha.py](../../code/part-3-python-projects/13-imports-packages-and-entry-points/cycle_demo/alpha.py) imports [beta.py](../../code/part-3-python-projects/13-imports-packages-and-entry-points/cycle_demo/beta.py). Beta tries to read `alpha.TITLE` before alpha reaches that assignment.

```bash
python3 -B code/part-3-python-projects/13-imports-packages-and-entry-points/inspect_imports.py
```

```text
before lookup: False
resolved file: catalog.py
parent loaded: True
catalog loaded: False
executing reading_demo.catalog
same module: True
title: The Odyssey
cycle: ImportError
partially initialized: True
failed module cached: False
```

Here is the dependency at the line where the imports meet.

```python
# alpha.py
from . import beta
TITLE = "The Odyssey"

# beta.py
from .alpha import TITLE
```

Python caches the alpha module, starts its first statement, then initializes beta. Beta can find the alpha module in the cache. The assignment to `TITLE` is still below alpha's paused import, and beta needs that specific attribute immediately. The exception interrupts both initializations before alpha can bind the title.

A cycle can work when the modules only access each other's names after initialization. Here, resolving the name immediately fails. Python removes a failed module from the cache. Successfully imported dependencies can still be cached. A stable way to break this cycle is to put the shared constant in a third module that can be imported independently of the first two.

## An entry point supplies execution context

Running [command.py](../../code/part-3-python-projects/13-imports-packages-and-entry-points/reading_demo/command.py) as a file puts its directory on the normal script search path and starts it as `__main__`. It does not establish a parent package for the file's relative import.

```bash
python3 -B code/part-3-python-projects/13-imports-packages-and-entry-points/reading_demo/command.py
```

```text
__name__: __main__
__package__: None
spec name: None
ImportError: attempted relative import with no known parent package
```

With `-m`, Python searches for the qualified module from its import path and then executes the module as `__main__`. Its specification records the qualified name. Relative imports can find the parent package. Both commands start from the repository root. The subshell in the next command temporarily makes the demo directory importable.

```bash
(cd code/part-3-python-projects/13-imports-packages-and-entry-points && python3 -B -m reading_demo.command)
```

```text
__name__: __main__
__package__: 'reading_demo'
spec name: reading_demo.command
executing reading_demo.catalog
title: The Odyssey
```

| Evidence | Run by file | Run with `-m` |
| --- | --- | --- |
| `__name__` | `__main__` | `__main__` |
| `__package__` | `None` | `reading_demo` |
| Dot in `from .catalog` | Has no package to start from | Starts at `reading_demo` |

The successful run depends on the package context recorded in the second and third lines. Putting the guard in both files would leave those values unchanged.

In either mode, the main guard separates work needed by the command from work that runs merely because a module is imported. A package can also supply `__main__.py` to support `python -m package`. Lesson 14 adds an installed command that calls a named function. [Python command-line interface](https://docs.python.org/3.14/using/cmdline.html#cmdoption-m)

## Recap

- Diagnose import location with the module specification and the import path.
- Follow initialization order when one module sees another before its attributes have been set.
- Select execution by file, by module, or by installed command according to the package context you need.

## Check your understanding

Suppose a library has a top-level `print("loading")`. A script runs `import library as first` and then `import library as second`. With a fresh interpreter, how often does the print run? What does `first is second` test?

<details>
<summary>Answer</summary>

It prints once. The two import statements bind distinct names in the script to the same initialized module. Both look up the qualified key `library` in `sys.modules`, so the identity test succeeds.

</details>
