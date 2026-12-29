import asyncio
import io
import unittest
from contextlib import asynccontextmanager, contextmanager


@contextmanager
def source():
    stream = io.StringIO("Dune\n")
    print("opened")
    try:
        yield stream
    finally:
        stream.close()
        print("closed")


def read_title():
    with source() as stream, io.StringIO() as audit:
        title = stream.readline().strip()
        audit.write(title)
        return audit.getvalue()


class ResourcePaths(unittest.TestCase):
    def test_failure(self):
        with self.assertRaisesRegex(ValueError, "rejected title"):
            with source() as stream:
                raise ValueError("rejected title")
        self.assertTrue(stream.closed)

    def test_success(self):
        with source() as stream:
            self.assertEqual(stream.readline().strip(), "Dune")
        self.assertTrue(stream.closed)


@asynccontextmanager
async def async_source():
    print("async open")
    try:
        yield ("dune", "emma")
    finally:
        print("async close")


async def async_titles(titles):
    for title in titles:
        await asyncio.sleep(0)
        yield title


async def collect_titles():
    async with async_source() as titles:
        as_list = [title.title() async for title in async_titles(titles)]
        print("async comprehension:", as_list)
        async for title in async_titles(titles):
            print("async item:", title)


def main():
    # Report reproducible test results without unittest's wall-clock timing.
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ResourcePaths)
    result = suite.run(unittest.TestResult())
    print("tests ran:", result.testsRun, "passed:", result.wasSuccessful())
    if not result.wasSuccessful():
        for _, details in result.failures + result.errors:
            print(details)
        raise SystemExit(1)

    print("title:", read_title())
    asyncio.run(collect_titles())


if __name__ == "__main__":
    main()
