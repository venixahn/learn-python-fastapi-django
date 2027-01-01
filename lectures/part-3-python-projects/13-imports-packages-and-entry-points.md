# 13 — Imports, packages, and entry points

[Roadmap](../ROADMAP.md) · [Previous · 12 — Code objects, frames, and object lifetime](../part-2-collections-and-runtime/12-code-objects-frames-and-object-lifetime.md) · [Next · 14 — Environments, dependencies, and distribution](14-environments-dependencies-and-distribution.md)

**Goal.** Explain why Python executes a module, where it looks for one, and why the same file can behave differently when run by path or by module name.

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

In either mode, the main guard separates work needed by the command from work that runs merely because a module is imported. A package can also supply `__main__.py` to support `python -m package`. Lesson 14 adds an installed command that calls a named function. [Python command-line interface](https://docs.python.org/3.14/using/cmdline.html#cmdoption-m)

## Recap

- Diagnose import location with the module specification and the import path.
- Follow initialization order when one module sees another before its attributes have been set.
- Select execution by file, by module, or by installed command according to the package context you need.
