<p align="center">
  <img src="assets/banner.webp" alt="Quick Learn Python + FastAPI + Django — a wizard snake holding a bottle of 'The Fantastic Glue Language'" width="100%">
</p>

# 🐍 Learn Python + FastAPI + Django

> *"Python is the second-best language for everything."* — and here we use it for three things at once.

This is my playground for learning Python and the two frameworks built on it.
Expect experiments, half-finished ideas, and quite a few `print("why??")` statements.

## 🧱 The Stack (bottom to top, like any good sandwich)

| Layer | What it is | Its vibe |
|-------|------------|----------|
| 🐍 **Python** | The base: simple, friendly, powerful | Glues everything together |
| ⚡ **FastAPI** | Fast, modern APIs with type hints | Asks for your type hints and gives you free docs back |
| 🟩 **Django** | Full-featured web framework | "Batteries included." Also the charger, and probably the toaster. |

## 📚 Curriculum

The [40-lesson roadmap](lectures/ROADMAP.md) assumes you already know basic Python syntax. It opens with a concise tour of Python syntax, then goes deeper into collections, runtime behavior, concurrency, and building and debugging FastAPI and Django applications.

| Part | What we'll investigate |
| --- | --- |
| 1. [Syntax and semantics](lectures/ROADMAP.md#part-1--syntax-review-and-precise-semantics) | A quick syntax survey, then names, expressions, functions, and exceptions |
| 2. [Collections and runtime](lectures/ROADMAP.md#part-2--collections-objects-and-execution) | Lists, tuples, dictionaries, sets, `type`, descriptors, generators, and frames |
| 3. [Python projects](lectures/ROADMAP.md#part-3--build-and-maintain-a-python-project) | Imports, packaging, typing, testing, and releases |
| 4. [Concurrency](lectures/ROADMAP.md#part-4--concurrency-and-the-event-loop) | Threads, processes, coroutines, the event loop, and cancellation |
| 5. [Web foundations](lectures/ROADMAP.md#part-5--the-boundary-between-the-web-server-and-your-code) | HTTP, WSGI, ASGI, and a small app built by hand |
| 6. [FastAPI](lectures/ROADMAP.md#part-6--fastapi-in-depth) | Routing, validation, dependencies, authorization, streaming, and load tests |
| 7. [Django](lectures/ROADMAP.md#part-7--django-in-depth) | App setup, models, migrations, SQL, forms, and the sync/async boundary |
| 8. [Deployment and diagnosis](lectures/ROADMAP.md#part-8--diagnose-and-operate-both-applications) | Logs, profiling, load testing, and debugging both frameworks |

A reading-list importer, API, and web UI connect the lessons. Notes and runnable examples follow the layout of the [Java/Spring Boot companion project](https://github.com/venixahn/learn-java-springboot).

## 🚀 Getting Started

The examples use Python 3.14 and the recorded output comes from CPython 3.14.4. Run commands from the repo root. Parts 1, 2, and 4 use the standard library. Follow the lesson setup for [FastAPI](lectures/ROADMAP.md#part-6--fastapi-in-depth) and [Django](lectures/ROADMAP.md#part-7--django-in-depth). The final deployment exercises use both in a local environment.

```bash
git clone https://github.com/venixahn/learn-python-fastapi-django.git
cd learn-python-fastapi-django
python3 --version
python3 code/part-1-syntax-and-semantics/01-names-objects-and-assignment/bindings.py
```

Start with [Names, objects, and assignment](lectures/part-1-syntax-and-semantics/01-names-objects-and-assignment.md).

## 📜 Rules of the Repo

1. Indentation matters. Python will remind you if you forget.
2. If it works, don't touch it. If it doesn't work, `print()` it.
3. Snakes are friends. 🐍💛
