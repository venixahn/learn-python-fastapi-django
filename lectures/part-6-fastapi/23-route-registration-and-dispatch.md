# 23 — Route registration and dispatch

[Roadmap](../ROADMAP.md) · [Previous · 22 — Build framework mechanisms by hand](../part-5-web-foundations/22-build-framework-mechanisms-by-hand.md) · [Next · 24 — Pydantic, validation, and OpenAPI](24-pydantic-validation-and-openapi.md)

**Goal.** Explain what a FastAPI route decorator does when its module loads and trace the first request that reaches the registered function.

Why can `GET /books/stats` call two different Python functions in two apps that use the same endpoint code? Predict what changes if you reverse the order of registration, then follow the request through the route table.

[Lesson 22](../part-5-web-foundations/22-build-framework-mechanisms-by-hand.md) put two handlers into a route table by hand. Here FastAPI builds its route table while Python executes definitions, and Starlette matches each HTTP request against that table.

## Setup

From the repository root, create and activate a Python 3.14 environment and install the [Part 6 requirements](../../code/part-6-fastapi/requirements.txt).

```sh
python3 -m venv code/part-6-fastapi/.venv
. code/part-6-fastapi/.venv/bin/activate
python -m pip install -r code/part-6-fastapi/requirements.txt
```

In Windows PowerShell, activate with `code\part-6-fastapi\.venv\Scripts\Activate.ps1`. See [lesson 14](../part-3-python-projects/14-environments-dependencies-and-distribution.md) if your Python installation lacks `ensurepip`.

## Import time builds the routing table

In [routes.py](../../code/part-6-fastapi/23-route-registration-and-dispatch/routes.py), this definition registers a path operation.

```python
@app.get("/books/{isbn}")
async def get_book(isbn: str, compact: bool = False):
    return {"isbn": isbn, "compact": compact}
```

Python evaluates `app.get(...)`, creates the function object, and passes that function to the returned decorator. The decorator registers the function and returns it. Its body runs later, when the framework calls it. Registration supplies FastAPI with the method, path, endpoint object, and metadata to describe the API.

You can get at the same registration step explicitly. The variation in `routes.py` passes the already-created function to `reversed_app.add_api_route("/books/{isbn}", get_book, methods=["GET"])`. The trace reads three pieces of the resulting route object: `route.path` is `/books/{isbn}`, `route.methods` contains `GET`, and `route.endpoint` is `get_book`. The router uses the first two to select a route. FastAPI inspects the third to decide what to supply when it calls the function.

In FastAPI 0.128.0, registration reaches `APIRouter.add_api_route` and builds an `APIRoute`. `get_dependant` builds a description of the endpoint's arguments from its signature. FastAPI recognizes `isbn` from the path template and treats the additional scalar `compact` as a query parameter. Its signature supplies the Boolean annotation and the default. [FastAPI path parameters](https://fastapi.tiangolo.com/tutorial/path-params/) · [FastAPI query parameters](https://fastapi.tiangolo.com/tutorial/query-params/) · [FastAPI 0.128.0 routing source](https://github.com/fastapi/fastapi/blob/0.128.0/fastapi/routing.py)

## Request time matches a route and calls the endpoint

1. An ASGI server supplies a scope and the `receive` and `send` callables from [lesson 21](../part-5-web-foundations/21-http-from-the-wire-to-a-callable.md). The example uses HTTPX's in-process ASGI transport to supply the same application boundary without opening a socket.
2. The Starlette router checks routes in order. `Route.matches` compares the path and method and contributes matched values to `scope["path_params"]`. The router dispatches to the first full match. For an HTTP route, a matching path with the wrong method can become a 405 when no full match wins.
3. FastAPI resolves the inputs. For the URL `/books/9780141439587?compact=true`, the framework supplies the string `"9780141439587"` and the Boolean `True`. Router matching chose the handler before FastAPI validated the query value.
4. With valid inputs, `run_endpoint_function` invokes the asynchronous endpoint with those keyword arguments. FastAPI converts the returned dictionary to a JSON response, which sends ASGI messages back through the boundary. [Starlette route priority](https://www.starlette.io/routing/#route-priority) · [Starlette 0.50.0 routing source](https://github.com/encode/starlette/blob/0.50.0/starlette/routing.py)

The probe sends `compact=maybe` to the same route. Its 422 response locates the error at `["query", "compact"]`, and the trace confirms that the endpoint body never ran.

```mermaid
flowchart LR
    A["ASGI method and path"] --> B["Starlette chooses a route"]
    B --> C["FastAPI resolves and validates arguments"]
    C --> D["get_book receives isbn and compact"]
    D --> E["JSON response events"]
```

| Change one input | What happens in the probe | Where to look |
| --- | --- | --- |
| Send `POST` to the same parameterized path | `405` with `Allow: GET` | Path matches, HTTP method does not. Routing stops before query validation. |
| Keep `GET`, send `compact=maybe` | `422`, with the error at `query.compact` | Routing succeeded. Boolean input validation stopped the call. |
| Keep `GET`, declare the parameter route first | `200` with `isbn` set to `stats` | Both routes match. The first full match takes the request. |

## Literal routes can overlap parameter routes

Both `/books/stats` and `/books/{isbn}` match the path `/books/stats` for GET. The literal route wins when registered first. In the second app the same functions appear in reverse order, so the string parameter receives `"stats"`. Path matching and parameter validation are separate. A validation error in an already selected endpoint does not make routing try the next route. Put specific paths before overlapping broad paths.

## Worked experiment · Observe registration and dispatch

Follow the [setup](#setup) and run [trace_routes.py](../../code/part-6-fastapi/23-route-registration-and-dispatch/trace_routes.py) from the repository root. The probe observes function entries through Python's profiling hook and restores the previous hook afterward. It records the first entry per selected function. Intermediate calls still occur, and the internal function names can change across versions. The output is from FastAPI 0.128.0 and Starlette 0.50.0.

```sh
python code/part-6-fastapi/23-route-registration-and-dispatch/trace_routes.py
```

```text
import, first call per function: FastAPI.get -> APIRouter.add_api_route -> APIRoute.__init__ -> get_dependant -> get_typed_signature
registered: /books/stats ()
registered: /books/{isbn} (isbn: str, compact: bool = False)
route methods: ['GET']
ASGI scope: GET /books/9780141439587 query=b'compact=true'
ASGI response status: 200
request, first call per function: FastAPI.__call__ -> Router.app -> Route.matches -> solve_dependencies -> run_endpoint_function -> get_book
book: {'isbn': '9780141439587', 'compact': True}
ASGI scope: GET /books/stats query=b''
ASGI response status: 200
literal first: {'total': 1}
ASGI scope: GET /books/one query=b'compact=maybe'
ASGI response status: 422
bad query: 422 ['query', 'compact']
endpoint reached after invalid query: False
ASGI scope: POST /books/one query=b''
ASGI response status: 405
wrong method: 405 GET
parameter first: {'isbn': 'stats', 'compact': False}
```

The response dictionary lets you see the arguments that crossed the routing boundary. In [lesson 24](24-pydantic-validation-and-openapi.md) the same reading-list API takes the next step. The route accepts a complete book in the body and selects the fields it will send back.

## Check your understanding

Suppose `/books/{isbn}` is registered first, you change `isbn: str` to `isbn: int`, and you send `GET /books/stats`. Does the literal route get a turn?

<details>
<summary>Answer</summary>

The path pattern still matches the segment `stats`. FastAPI tries to turn the selected route's path argument into an integer and returns 422 when conversion fails. To make the router's pattern enforce digits, use a Starlette path converter such as `{isbn:int}`, or register the literal path first. An annotation controls validation after routing.

</details>

## Recap

- Importing the module registers routes and describes endpoint arguments.
- The request's path and method select a route, then the selected handler's inputs are resolved and validated.
- Look at route registration order when a parameter route unexpectedly accepts a literal path.
