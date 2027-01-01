import asyncio
from inspect import getcoroutinestate


async def child(label, gate):
    print(f"{label} starts")
    await gate
    print(f"{label} resumes")
    return gate.result()


async def demonstrate():
    loop = asyncio.get_running_loop()
    done = loop.create_future()
    done.set_result("cached")

    coroutine = child("direct", done)
    print("Calling created:", getcoroutinestate(coroutine))
    loop.call_soon(print, "Ready callback runs")
    print("Direct result:", await coroutine)
    print("Still in caller")

    gate = loop.create_future()
    task = asyncio.create_task(child("scheduled", gate), eager_start=False)
    print("After create_task")
    await asyncio.sleep(0)
    print("Task pending:", not task.done())
    gate.set_result("arrived")
    print("Future done, task done:", gate.done(), task.done())
    print("Task result:", await task)

    task = asyncio.create_task(child("eager", done), eager_start=True)
    print("Eager task already done:", task.done())


def main():
    asyncio.run(demonstrate())


if __name__ == "__main__":
    main()
