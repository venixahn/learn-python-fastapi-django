# Repository Guidelines

## Project Structure

This repository is a Python, FastAPI, and Django curriculum. Start with `README.md` and `lectures/ROADMAP.md` for the lesson sequence. The published lessons cover Python syntax and semantics, collections, and runtime behavior.

- `lectures/part-*/NN-topic.md` contains numbered lesson notes, worked experiments, and sample output.
- `code/part-*/NN-topic/` contains the runnable scripts for the corresponding lesson. Match the part and lesson names when adding examples.
- `assets/` contains documentation images, including the README banner.

## Local Development

Parts 1 and 2 use the Python 3.14 standard library. The lessons record output from CPython 3.14.4. Run these commands from the repository root.

```sh
python3 --version
python3 code/part-1-syntax-and-semantics/01-names-objects-and-assignment/bindings.py
```

The first command checks your interpreter. The second runs the first lesson's bindings example. Each lesson lists commands for its own scripts. Run them directly without a build step or dependency installation.

## Coding and Lesson Conventions

Use four spaces for Python indentation, `snake_case` for modules and functions, and `PascalCase` for classes. Follow the existing `main()` and `if __name__ == "__main__":` pattern for runnable examples. Keep demonstrations small and give each one a clear purpose. Use zero-padded lesson numbers and hyphenated topic names. Include a relative link to each script, its root-relative run command, and representative output in the lesson.

## Verification

The repository currently has no configured test suite, coverage threshold, formatter, or linter. Run each changed example on Python 3.14 and compare its behavior with the lesson text and sample output. Check that relative links resolve, including roadmap and previous/next links when adding or moving a lesson.

## Commits and Pull Requests

Use short, imperative commit subjects. Recent lesson commits follow `Add lesson NN: Topic`. In pull requests, summarize the lesson or example changes, list the commands you ran, and link related issues when applicable.
