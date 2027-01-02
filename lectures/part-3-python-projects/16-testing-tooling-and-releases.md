# 16 — Testing, tooling, and releases

[Roadmap](../ROADMAP.md) · [Previous · 15 — Typing and API boundaries](15-typing-and-api-boundaries.md) · [Next · 17 — Workloads, threads, processes, and the GIL](../part-4-concurrency/17-workloads-threads-processes-and-the-gil.md)

**Goal.** Ship an installable reading-list CLI, verify its transaction across failure paths, and exercise the same release artifacts a user receives.

Your importer reads the first line, inserts a book, and then reads malformed JSON on line two. The process exits with status 1. How can a test prove that the first write rolled back? Make the test observe the database as another caller would, after the import has ended.

## Decide what commits and what rolls back

The [reading-list importer](../../code/part-3-python-projects/16-testing-tooling-and-releases/src/reading_list/importer.py) accepts one UTF-8 JSON object per line. Each record must have `isbn`, `title`, and `author` as nonblank strings that can be encoded as UTF-8. Values are preserved as provided, and each ISBN is an opaque, case-sensitive key. Additional fields are allowed and still need valid JSON values. A blank line, malformed JSON, invalid field, or duplicate ISBN fails the import. The [sample JSONL](../../code/part-3-python-projects/16-testing-tooling-and-releases/examples/books.jsonl) contains two valid rows.

See where the exception travels in the transaction body. The complete importer also handles duplicate keys and initializes the table.

```python
with closing(sqlite3.connect(database_path, autocommit=False)) as connection:
    with connection:
        for line_number, book in read_books(source):
            connection.execute(
                "INSERT INTO books (isbn, title, author) VALUES (?, ?, ?)",
                (book.isbn, book.title, book.author),
            )
```

The loop advances a generator. It can raise while asking for the next record, even if the last call to `execute()` succeeded. In that case the exception escapes the transaction block. A row can have been inserted within the open transaction and still be absent from all later readers. A test that only checks the exception misses that difference.

The reader yields books one at a time. The application holds one write transaction for the entire import so reading progressively and committing progressively remain separate decisions. Each row is inserted using SQL placeholders. The connection context manager commits when its block exits successfully and rolls back on an exception. A separate `closing` scope closes the connection in either case. On a first run that fails, a database file may have been created, but changes inside the failed transaction are rolled back. On a failed later import, earlier imports remain committed. A single transaction also keeps the write lock for its duration once writing begins, which matters if other writers share the database. [SQLite transaction control](https://docs.python.org/3.14/library/sqlite3.html#transaction-control-via-the-autocommit-attribute)

```mermaid
flowchart LR
    A["Open the file and transaction"] --> B["Read and validate one line"]
    B --> C["Insert the row"]
    C -->|"More input"| B
    C -->|"End of input"| D["Commit"]
    B -->|"Invalid input"| E["Roll back"]
    C -->|"Duplicate or database error"| E
    D --> F["Close the connection"]
    E --> F
```

The [CLI module](../../code/part-3-python-projects/16-testing-tooling-and-releases/src/reading_list/cli.py) maps expected failures to a log message on stderr and status 1. It reports successful imports on stdout. The functions that parse and persist records stay independently callable in tests.

## Test the boundaries separately

The [pytest suite](../../code/part-3-python-projects/16-testing-tooling-and-releases/tests/test_importer.py) checks the parser's incremental behavior, field validation, commits on success, error reporting, and duplicate rejection. The midpoint-failure test starts with one committed book, inserts a valid new row from a second input, and then encounters invalid JSON. After the command fails, a separate connection queries the database and sees only the previous book. That observes persistence rather than inferring rollback from the exception alone.

### Worked variation · Change the rejected input

| Input after one earlier batch has committed | Command behavior | What the later reader sees |
| --- | --- | --- |
| A new valid book followed by malformed JSON | Reports the failing line and exits with status 1 | Earlier committed rows only |
| A new valid book followed by a duplicate ISBN | Reports the duplicate line and exits with status 1 | Earlier committed rows only |
| Two valid new records | Reports the imported count | Both new rows |

The parser and database reject different things. In the first variant the generator raises on its next advancement. In the second variant it has already produced the record, and the database detects the conflict. The transaction handles both in the same place.

Separate temporary databases let every test run independently. For diagnosis, run a focused check such as `python -m pytest -q -k rolls_back` from inside the project. Inspect the reported source line in CLI errors first, then use the test traceback to see whether failure happened during validation or persistence. The [project configuration](../../code/part-3-python-projects/16-testing-tooling-and-releases/pyproject.toml) keeps runtime dependencies empty, adds reproducible top-level tool versions in the `dev` extra, and configures strict mypy over `src`. [Pytest temporary paths](https://docs.pytest.org/en/stable/how-to/tmp_path.html)

## Run the same quality gates locally and in CI

These commands copy the project to a temporary directory so builds and test caches stay outside the checkout. Start from the repository root. The activated environment supplies `python` and the tools. See lesson 14 for alternate environment setup when `ensurepip` is unavailable.

```bash
importer_project="$PWD/code/part-3-python-projects/16-testing-tooling-and-releases"
importer_work=$(mktemp -d)
printf '%s\n' "$importer_work"
cp -R "$importer_project" "$importer_work/project"
python3 -m venv "$importer_work/dev-env"
. "$importer_work/dev-env/bin/activate"
cd "$importer_work/project"
python -m pip install '.[dev]'
python -m pytest -q
python -m mypy
python -m ruff check src tests
```

```text
..........                                                               [100%]
10 passed in 0.04s
Success: no issues found in 3 source files
All checks passed!
```

The transcript starts after dependency installation. In a CI job, select Python 3.14 and use the lesson project as the working directory. Run the same install, test, type check, and lint commands as separate steps or with fail-fast shell behavior. Add the build, metadata validation, and isolated wheel smoke test below as release gates. Keep the verified wheel and source distribution as build artifacts so later release steps can use those exact files.

## Build, inspect, and install the release

Continue in the activated development environment and copied project. The build output directory sits outside the source tree so earlier artifacts cannot affect this build.

```bash
python -m build --outdir "$importer_work/dist"
(cd "$importer_work/dist" && python -m twine check --strict reading_list_course-0.1.0-py3-none-any.whl reading_list_course-0.1.0.tar.gz)
```

The final build line and metadata check results:

```text
Successfully built reading_list_course-0.1.0.tar.gz and reading_list_course-0.1.0-py3-none-any.whl
Checking reading_list_course-0.1.0-py3-none-any.whl: PASSED
Checking reading_list_course-0.1.0.tar.gz: PASSED
```

Check the installed wheel's generated console command in a new environment. Run it from the temporary directory. The input fixture lives in the copied project and the database begins empty.

```bash
python3 -m venv "$importer_work/consumer"
"$importer_work/consumer/bin/python" -m pip install "$importer_work/dist/reading_list_course-0.1.0-py3-none-any.whl"
(
    cd "$importer_work"
    consumer/bin/reading-list --version
    consumer/bin/reading-list project/examples/books.jsonl reading.sqlite3
    consumer/bin/python -m pip check
)
```

```text
0.1.0
Imported 2 books.
No broken requirements found.
```

Running the same import against that database exits with status 1 and logs the reason.

```bash
(cd "$importer_work" && consumer/bin/reading-list project/examples/books.jsonl reading.sqlite3)
```

```text
ERROR Import failed: line 1: duplicate ISBN
```

Check the source distribution independently by substituting the tarball in a new consumer environment and using a new database. The verified source install reported `Imported 2 books.` and `No broken requirements found.` A release-quality smoke test confirms that the artifact installs, its metadata is usable, and its command reaches the intended code.

### Where the project goes next

This checkpoint turns the typed reading-list data from [lesson 15](15-typing-and-api-boundaries.md) into a command that consumes files and owns a real transaction. [Lesson 20](../part-4-concurrency/20-cancellation-backpressure-and-shutdown.md) produces JSON Lines with the same row shape. [Lesson 22](../part-5-web-foundations/22-build-framework-mechanisms-by-hand.md) opens the SQLite database this command creates.

## Recap

- Let the database transaction own the commit or rollback, and use tested boundaries for input validation and reporting.
- Use tests for behavior, mypy for static contracts, and Ruff for lint checks. Follow those checks with a clean install and a real command invocation.
- Build and validate both distribution formats. Retain the artifacts that passed the release gates.

## Check your understanding

You modify the importer to commit after each successful insert. After a valid first record and a bad second record, would the error status change? What change should the rollback test detect?

<details>
<summary>Answer</summary>

The command can still exit with status 1 because the second line fails. The first record has already been committed in its own transaction, so the later reader can see it. The test should detect that this breaks the CLI's all-or-nothing import behavior.

</details>
