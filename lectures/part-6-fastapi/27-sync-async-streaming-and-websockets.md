# 27 — Sync, async, streaming, and WebSockets

[Roadmap](../ROADMAP.md) · [Previous · 26 — Auth, authorization, and API errors](26-auth-authorization-and-api-errors.md) · [Next · 28 — API tests and production behavior](28-api-tests-and-production-behavior.md)

**Goal.** Predict whether a handler lets its peers run, then verify what closes when an HTTP stream or WebSocket session ends.

**Question.** Two requests arrive at the same server. The first is waiting for work and the second could release it. Can the second actually run? Then ask what happens to the first request's resource if its client disconnects mid-stream.

## Where a handler runs

FastAPI awaits an `async def` endpoint on the event loop. The endpoint shares that loop with other requests, so a blocking call delays them too. An asynchronous wait such as `await event.wait()` gives the loop a chance to run other tasks while the event is unset. FastAPI dispatches a plain `def` endpoint to an AnyIO worker thread and awaits its result. A synchronous helper called directly inside `async def` runs wherever its caller runs. [FastAPI concurrency](https://fastapi.tiangolo.com/async/) · [Starlette thread pool](https://starlette.dev/threadpool/)

| Endpoint design | While one request waits |
| --- | --- |
| `def` with a blocking call | A worker thread stays occupied, and the event loop can dispatch another request. |
| `async def` with an asynchronous wait | The task suspends and the event loop can dispatch another request. |
| `async def` with a blocking call | The event-loop thread stays occupied and peer requests wait for it. |

In [handler_scheduling.py](../../code/part-6-fastapi/27-sync-async-streaming-and-websockets/handler_scheduling.py), a request signals that its work has begun, then `/peer` tries to release it. The sync case uses a thread event. The async case uses an asyncio event. The blocking case waits on a thread event on the loop itself, so the peer can only run once the 120 ms wait expires. The experiment uses HTTPX's in-process ASGI transport to control scheduling on a single loop. [HTTPX ASGI transport](https://www.python-httpx.org/advanced/transports/#asgi-transport)

### Follow the peer request

The experiment makes the wait causal: the first request announces that its work started, and the peer tries to release it. These are the three wait expressions used by the handlers.

| Worker implementation | Where the wait is executed | What can release it |
| --- | --- | --- |
| `release_thread.wait(2)` in plain `def` | A worker thread | `/peer` can set the thread event on the loop. |
| `await release_async.wait()` in `async def` | The current task suspends on the loop | `/peer` can run and set the async event. |
| `release_thread.wait(0.12)` in `async def` | The loop's OS thread blocks | The wait's own timeout gives the loop back to `/peer`. |

```python
@app.get("/peer")
async def peer():
    release_thread.set()
    release_async.set()
    return {"delay_ms": (perf_counter() - began) * 1000}
```

Predict which line will say `loop thread: True` and `peer released work: False`. The two booleans report different facts: where the first handler spent its wait, and whether the peer actually unblocked it.

Follow the [FastAPI setup](23-route-registration-and-dispatch.md#setup) and run from the repository root. Delays are from one run and vary by machine.

```sh
python code/part-6-fastapi/27-sync-async-streaming-and-websockets/handler_scheduling.py
```

```text
sync     loop thread: False; peer released work: True; delay: 1.7 ms
async    loop thread: True; peer released work: True; delay: 1.0 ms
blocking loop thread: True; peer released work: False; delay: 121.6 ms
```

Choose the handler shape based on the operations it calls. Synchronous database access in the reading-list API belongs in a sync endpoint or an explicit offload. Offloading moves the wait and still uses a finite worker resource, which [lesson 28](28-api-tests-and-production-behavior.md) measures.

## Keep a streaming resource open for the streaming body

A normal JSON response assembles its body before sending it. A `StreamingResponse` consumes an iterator and sends pieces as they become available. The endpoint returns the response before the iterator has finished. Open the cursor, file, or upstream response inside the iterator's scope, and close it as the iterator exits. See [lesson 25](25-dependencies-lifespan-and-persistence.md) for the request and function scopes of yielded dependencies. [Starlette streaming responses](https://starlette.dev/responses/#streamingresponse)

[aborted_stream.py](../../code/part-6-fastapi/27-sync-async-streaming-and-websockets/aborted_stream.py) starts Uvicorn on an OS-selected loopback port. The endpoint exports newline-delimited JSON, a format where the client can parse one complete record at a time. It yields a sample book and waits indefinitely for another. HTTPX reads the first line, then closes the response context before the stream ends. The probe waits for the generator to unwind and for a context manager to signal cleanup. This run exercises an actual socket disconnect. The scope's ASGI HTTP spec version and server behavior affect how a streaming response learns the connection closed. [ASGI disconnect and send behavior](https://asgi.readthedocs.io/en/latest/specs/www.html#disconnect-receive-event) · [Starlette 0.50.0 streaming implementation](https://github.com/encode/starlette/blob/0.50.0/starlette/responses.py)

```sh
python code/part-6-fastapi/27-sync-async-streaming-and-websockets/aborted_stream.py
```

```text
Status: 200
Content-Type: application/x-ndjson
First line: {"isbn": "public-example", "title": "The Odyssey", "author": "Homer"}
Resource closed before abort: False
Resource closed after abort: True
```

The response object and the async generator it consumes live through different intervals. Condensed to the relevant steps, the example does this:

```python
async def records():
    with sample_cursor(closed) as books:
        for book in books:
            yield json.dumps(book) + "\n"
        waiting_for_next.set()
        await asyncio.Event().wait()

return StreamingResponse(records(), media_type="application/x-ndjson")
```

Calling `records()` creates an async generator. The endpoint returns the response, and the response begins iterating. Only then does the generator enter the resource context. The first line can reach the client while `closed` is false. By waiting on `waiting_for_next` the client verifies the server reached the suspended read before closing its socket. The trace confirms that abort unwinds the generator and signals cleanup. This is the same ownership principle as [lesson 11's early generator exit](../part-2-collections-and-runtime/11-iterators-generators-and-lazy-work.md).

The 200 status confirms that the response started. The stream can still end early, so verify cleanup and decide how clients detect an incomplete export. This probe keeps its sample source independent of the authenticated reading-list database.

## A WebSocket has a connection lifetime

A WebSocket endpoint accepts a connection and then exchanges messages in both directions. A single connection can carry a sequence of independent messages. In [websocket_lifetime.py](../../code/part-6-fastapi/27-sync-async-streaming-and-websockets/websocket_lifetime.py), the handler accepts once, receives two titles, and replies to each. When the client exits its session, another receive raises `WebSocketDisconnect`. The `finally` block releases connection state. The test client models the ASGI messages in process, while the previous experiment uses an actual connection to exercise transport cleanup. [FastAPI WebSocket tests](https://fastapi.tiangolo.com/advanced/testing-websockets/) · [ASGI WebSocket events](https://asgi.readthedocs.io/en/latest/specs/www.html#websocket)

```sh
python code/part-6-fastapi/27-sync-async-streaming-and-websockets/websocket_lifetime.py
```

```text
First reply: {'received': 'The Odyssey'}
Second reply: {'received': 'Emma'}
Lifecycle: accepted → disconnected with code 1000 → released connection state
```

## Worked variations · Change the lifetime

- **Change only the wait.** In the scheduling probe, replace a cooperative task wait with a blocking wait in an async route. The trace's peer delay rises to approximately the blocking timeout. The worker variant holds a thread but does let the peer run.
- **Stop after the first record.** The client reads the first line of the HTTP response and exits before the next line is available. The resource flag changes from false to true even though the stream never produced a natural final line.
- **Keep the connection for another message.** The WebSocket probe receives a second reply on the same connection. Its lifecycle log records release only after the WebSocket disconnect, so the first successful reply is a message boundary rather than a connection boundary.

## Recap

- Blocking work on the loop delays peer requests. An asynchronous wait or a sync endpoint can let the loop continue.
- Give the streaming iterator ownership of resources it needs while producing the body. Verify release when the client aborts.
- Handle connection-scoped cleanup for a WebSocket after its last message or disconnect.

## Check your understanding

A route returns `StreamingResponse(records())` from inside a `with open(...) as source:` block. The generator reads from that already-open source. Where should the file be opened if disconnects and the regular response both need cleanup?

<details>
<summary>Answer</summary>

Open the file inside the iterator or generator that reads it. Returning the response first exits the route's file context, while the response consumes the iterator later. With the context inside the generator, the file remains open while producing chunks and can close when the generator finishes or unwinds after cancellation.

</details>
