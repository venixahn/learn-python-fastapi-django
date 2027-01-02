# 21 — HTTP from the wire to a callable

[Roadmap](../ROADMAP.md) · [Previous · 20 — Cancellation, backpressure, and shutdown](../part-4-concurrency/20-cancellation-backpressure-and-shutdown.md) · [Next · 22 — Build framework mechanisms by hand](22-build-framework-mechanisms-by-hand.md)

**Goal.** Follow a single HTTP request across the web-server boundary and see the two Python interfaces that carry it.

Suppose a server receives the body in two pieces, `b"Du"` and `b"ne"`. Where must those pieces be combined? Use one echo request to distinguish the bytes on the socket, the gateway's Python interface, and the application code that reads the body.

Start with `POST /echo?q=python HTTP/1.1` and the four body bytes `Dune`. A server listens on a socket, parses the request line and headers, and delegates to the application. The application sends its response through the gateway interface. The server serializes the response back onto the connection. WSGI and ASGI define the Python side of that handoff.

```mermaid
sequenceDiagram
    participant C as curl
    participant S as HTTP server
    participant A as Python application
    C->>S: POST /echo?q=python plus body bytes
    S->>A: Gateway interface
    A-->>S: Status, headers, and body
    S-->>C: HTTP response over the socket
```

## WSGI gives a callable an environment

In [gateway_apps.py](../../code/part-5-web-foundations/21-http-from-the-wire-to-a-callable/gateway_apps.py), `wsgi_app(environ, start_response)` takes the method, path, and query string from `environ`. The body is a byte stream at `wsgi.input`. The example reads the number of bytes announced by `CONTENT_LENGTH`. It calls `start_response` with a status string and text header pairs, then returns an iterable of byte strings. The server pulls body bytes from that iterable. A WSGI iterable can produce several pieces, for example through a generator. [PEP 3333](https://peps.python.org/pep-3333/)

The core of the WSGI handler reads from the stream and returns a one-item iterable. The caller of `start_response` supplies response metadata; the return value supplies response bytes.

```python
length = int(environ.get("CONTENT_LENGTH") or 0)
body = environ["wsgi.input"].read(length)
start_response(
    "200 OK",
    [("Content-Type", "text/plain"), ("Content-Length", str(len(body)))],
)
return [body]
```

Trace the request once. `PATH_INFO` is `/echo`, while `QUERY_STRING` is `q=python`. The application reads four bytes independent of the request line and the query. The server gets its status and headers from the callback, then iterates the returned list for the body.

The [probe](../../code/part-5-web-foundations/21-http-from-the-wire-to-a-callable/probe.py) starts the standard library's WSGI reference server on a free loopback port, invokes curl, and shuts the server down. It shows selected request and response lines from curl's verbose trace and prints the body separately. Run it from the repository root with Python 3.14 and curl.

```sh
python3 code/part-5-web-foundations/21-http-from-the-wire-to-a-callable/probe.py wsgi
```

```text
curl: POST /echo?q=python with four body bytes
WSGI environ: POST /echo query='q=python', input=b'Dune'
WSGI start_response: 200 OK
> POST /echo?q=python HTTP/1.1
> Content-Length: 4
> Content-Type: application/x-www-form-urlencoded
< HTTP/1.0 200 OK
< Content-Type: text/plain
< Content-Length: 4
curl body: 'Dune'
```

Here `>` and `<` show lines sent and received by curl. The request used HTTP/1.1 and the reference server answered with HTTP/1.0. That is a property of this server's response. WSGI defines Python objects and a calling convention independently of those protocol versions.

## ASGI gives a coroutine a scope and two channels

For the HTTP scope in `asgi_app(scope, receive, send)`, the method and path are strings. The query string is bytes. Request-body bytes arrive in `http.request` events received by awaiting `receive()`. An event with `more_body=True` tells the app to keep receiving. Boundaries between socket reads, HTTP framing, and ASGI events can differ. An `http.disconnect` on this path ends the echo early.

The app awaits `send()` with `http.response.start`, supplying an integer status and byte header pairs. It then sends `http.response.body`. In this single-event response `more_body=False` completes the body. ASGI gives one HTTP scope to each request, including requests sharing a connection. The demonstration handles HTTP scopes only, so the Uvicorn probe disables the separate lifespan protocol. [ASGI HTTP message format](https://asgi.readthedocs.io/en/latest/specs/www.html#http)

The ASGI handler makes the chunk boundary visible. Here is its receive loop with the diagnostic print omitted.

```python
chunks = []
while True:
    event = await receive()
    if event["type"] == "http.disconnect":
        return
    chunk = event.get("body", b"")
    more = event.get("more_body", False)
    chunks.append(chunk)
    if not more:
        break

body = b"".join(chunks)
```

| Value at the application boundary | WSGI | ASGI |
| --- | --- | --- |
| Query | A text value in `environ` | Bytes in the HTTP scope |
| Body | App reads from `wsgi.input` | App awaits request events until the final body event |
| Response start | Status string and text headers via `start_response` | Integer status and byte headers in a send event |
| Response body | Server pulls bytes from an iterable | App sends bytes in one or more events |

### Watch the same request through Uvicorn

Create a Python 3.14 virtual environment and install Uvicorn 0.40.0. In these POSIX shell commands, `python` selects the interpreter from the activated environment.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install 'uvicorn==0.40.0'
python code/part-5-web-foundations/21-http-from-the-wire-to-a-callable/probe.py asgi
```

```text
curl: POST /echo?q=python with four body bytes
ASGI scope: POST /echo query=b'q=python'
ASGI receive: http.request body=b'Dune', more_body=False
ASGI send: http.response.start 200
ASGI send: http.response.body body=b'Dune', more_body=False
> POST /echo?q=python HTTP/1.1
> Content-Length: 4
> Content-Type: application/x-www-form-urlencoded
< HTTP/1.1 200 OK
< content-type: text/plain
< content-length: 4
curl body: 'Dune'
```

Uvicorn delivers one request body event in this run. The application still loops because the interface permits more events. The headers tell curl how to interpret the four body bytes. The server serializes status and header information that the application supplied in Python objects.

### Test the handoff with two events

The same probe's contract mode drives the application directly. The fake `receive` supplies two request events and the fake `send` records outgoing events. Its assertions check status and headers, the concatenated body, and the final event flag. This one runs with the standard library alone.

```sh
python3 code/part-5-web-foundations/21-http-from-the-wire-to-a-callable/probe.py contract
```

```text
ASGI scope: POST /echo query=b'q=python'
ASGI receive: http.request body=b'Du', more_body=True
ASGI receive: http.request body=b'ne', more_body=False
ASGI send: http.response.start 200
ASGI send: http.response.body body=b'Dune', more_body=False
ASGI contract: two chunks became one response
```

### Read the two ASGI observations together

The real Uvicorn run hands the app one body event and the contract test hands it two. In the contract test, the first carries `more_body=True`, so the handler keeps waiting even after it has some bytes. When the second sets the flag to false, both handlers have the same complete body to echo. The contract test controls event boundaries deliberately, while curl confirms what actual HTTP peers see.

## Recap

- The server deals with connections and HTTP framing. The Python callable deals with the values supplied by its gateway.
- WSGI passes an environment and pulls a byte iterable. ASGI passes a scope and moves body data and response metadata through awaited events.
- A gateway-level test isolates application behavior. A network probe also checks how the server carries it over HTTP.

## Check your understanding

In the contract test, replace the second chunk with an `http.disconnect` event. Does the ASGI echo send a partial response containing `Du`? What branch decides this?

<details>
<summary>Answer</summary>

The echo returns when it receives the disconnect, before it reaches either response send. It has buffered `Du`, but the code requires a completed request body before it emits response headers. A different application could deliberately begin a response earlier.

</details>
