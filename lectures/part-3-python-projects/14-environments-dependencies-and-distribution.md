# 14 — Environments, dependencies, and distribution

[Roadmap](../ROADMAP.md) · [Previous · 13 — Imports, packages, and entry points](13-imports-packages-and-entry-points.md) · [Next · 15 — Typing and API boundaries](15-typing-and-api-boundaries.md)

**Goal.** Build a source distribution and a wheel, install the wheel into a fresh environment, and trace what its generated command loads.

You built a wheel on one machine and its command works in the build environment. Could the wheel still fail for a new user? Treat the build environment and the consumer environment as separate experiments. Each contains a different set of things that can accidentally make the command work.

## An environment selects an interpreter and installed packages

Create a virtual environment with the Python version you intend to run. In a normal virtual environment, `sys.prefix` identifies the environment and `sys.base_prefix` identifies the base Python. Activation selects interpreter and command paths for the current shell by changing `PATH`. Running the environment's interpreter by its path also works. Use `python -m pip` to tie pip to that interpreter. [Python virtual environments](https://docs.python.org/3.14/library/venv.html)

The fixture's [pyproject.toml](../../code/part-3-python-projects/14-environments-dependencies-and-distribution/pyproject.toml) separates three concerns.

| Configuration | What reads it |
| --- | --- |
| `[build-system]` | The build frontend uses this to provision a build backend. In this project, `build` calls setuptools in an isolated build environment. |
| `[project]` | Installers read distribution metadata including the project name, version, Python requirement, and runtime dependency ranges. |
| `[project.scripts]` | A compatible installer reads the entry-point metadata and creates a command that calls the specified function. |

Here the distribution name is `reading-greeting`, the import package is `reading_greeting`, and the command is `reading-greeting`. These names come from distinct configuration and source locations. The [CLI module](../../code/part-3-python-projects/14-environments-dependencies-and-distribution/src/reading_greeting/cli.py) uses `importlib.metadata` to inspect the installed distribution.

## Read the three names in the project file

Look at the dependency and entry-point declarations in the fixture.

```toml
[project]
name = "reading-greeting"
version = "0.1.0"
requires-python = ">=3.14"
dependencies = ["packaging>=24,<27"]

[project.scripts]
reading-greeting = "reading_greeting.cli:main"
```

The left side of the script entry selects the shell command. Its value names an importable module and the callable to invoke. Inside the command, metadata lookup uses the distribution name. This is how the example can report `reading-greeting` from installed metadata while the Python package it imported is named `reading_greeting`.

| Operation | Data it reads | What it produces |
| --- | --- | --- |
| Build | Source and backend configuration | Archives for installation |
| Install | Artifact metadata and dependency requirements | Installed package files and a generated command |
| Run | Generated command and installed modules | Calls the Python entry point |

## Build artifacts and see what actually gets resolved

A source distribution contains source and build metadata. Installing it can require a build step. A wheel holds files ready for the installer, plus metadata under a `.dist-info` directory. In the example wheel name, `py3-none-any` describes compatibility with Python 3, no Python ABI requirement, and no platform requirement. The Python version constraint still applies. A binary wheel can have more specific tags.

The runtime metadata says `packaging>=24,<27`. The resolver picks a compatible version available for the target environment. Installing again with a different index, Python version, or package set can change the selected version. A tested constraints file or project lock can record a resolution for controlled reuse. `pip check` verifies the installed dependency constraints. [Packaging projects](https://packaging.python.org/en/latest/tutorials/packaging-projects/) · [Dependency specifiers](https://packaging.python.org/en/latest/specifications/dependency-specifiers/)

Run the following from the repository root with CPython 3.14. The copied project and both environments live in the printed temporary directory. These are POSIX shell commands. On Windows the corresponding Python and console command executables are under the virtual environment's `Scripts` directory.

```bash
greeting_project="$PWD/code/part-3-python-projects/14-environments-dependencies-and-distribution"
greeting_work=$(mktemp -d)
printf '%s\n' "$greeting_work"
cp -R "$greeting_project" "$greeting_work/project"
python3 -m venv "$greeting_work/build-env"
"$greeting_work/build-env/bin/python" -m pip install build==1.3.0
"$greeting_work/build-env/bin/python" -m build --outdir "$greeting_work/dist" "$greeting_work/project"
```

```text
Successfully built reading_greeting-0.1.0.tar.gz and reading_greeting-0.1.0-py3-none-any.whl
```

This excerpt shows the last build line. Both default artifacts are built, and the wheel is built from the source distribution.

```bash
python3 -m venv "$greeting_work/consumer"
"$greeting_work/consumer/bin/python" -m pip install "$greeting_work/dist/reading_greeting-0.1.0-py3-none-any.whl"
"$greeting_work/consumer/bin/python" -c 'import sys; print("inside virtual environment:", sys.prefix != sys.base_prefix)'
"$greeting_work/consumer/bin/reading-greeting"
"$greeting_work/consumer/bin/python" -m pip check
```

Output after the installation log in one clean environment:

```text
inside virtual environment: True
distribution: reading-greeting 0.1.0
import name: reading_greeting
declared requirement: packaging<27,>=24
resolved packaging: 26.4
No broken requirements found.
```

### Read the two observations separately

The final build line checks that both artifact formats exist. It says nothing about which version of a runtime dependency the consumer will import. The clean installation supplies that second observation. The command reports the published constraint and the actual version separately. `26.4` in this capture is one version satisfying `>=24,<27`. The reported selected version may vary.

The clean environment also shows why the command name matters. Running the module from the source tree can pass even when the wheel omitted the package or the installer never generated the command.

This exercise needs access to the named distributions. The sample run used a predownloaded directory of wheels. On a Python installation without `ensurepip`, one equivalent setup is to create the environment with `--without-pip` and use an already available pip to target it with `python3 -m pip --python /path/to/env install pip`. For a local wheel directory, add `--no-index --find-links /path/to/wheels` to installation commands. For the isolated build, set `PIP_NO_INDEX=1` and `PIP_FIND_LINKS=/path/to/wheels` in the environment so the subprocess sees the same wheel directory. [Pip environment targeting](https://pip.pypa.io/en/stable/topics/python-option/)

## Recap

- The selected interpreter, installed distribution metadata, and import names answer different questions.
- Build artifacts are the inputs to an installation. Test a wheel in a clean environment so undeclared dependencies and missing files in the artifact can surface.
- A declared dependency range describes acceptable versions. The installed environment contains concrete resolved versions.

## Check your understanding

A new release removes the `[project.scripts]` entry but still packages the same Python files. In a fresh consumer environment, could importing `reading_greeting.cli` succeed while running `reading-greeting` fails?

<details>
<summary>Answer</summary>

Yes. The import uses the files installed from the wheel. The command wrapper comes from the separate script entry point. Without that entry, the installer has no instruction to create the wrapper.

</details>
