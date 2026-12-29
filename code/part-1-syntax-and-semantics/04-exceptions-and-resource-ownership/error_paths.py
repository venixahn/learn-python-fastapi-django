import traceback


def parse_year(value):
    try:
        return int(value)
    except ValueError as error:
        raise ValueError(f"invalid publication year: {value!r}") from error


def route(value):
    try:
        year = parse_year(value)
    except ValueError as error:
        frames = traceback.extract_tb(error.__traceback__)
        print("stack:", " -> ".join(frame.name for frame in frames))
        print("cause:", type(error.__cause__).__name__)
        print("error:", error)
    else:
        print("accepted:", year)
    finally:
        print("finished")


def group_failures():
    try:
        raise ExceptionGroup("import", [ValueError("year"), FileNotFoundError("file")])
    except* ValueError as group:
        print("validation:", [str(error) for error in group.exceptions])
    except* OSError, LookupError:
        print("I/O or lookup subgroup handled")


def handler_forms():
    try:
        raise LookupError("missing index")
    except (LookupError, ValueError) as error:
        print("parenthesized:", error)

    try:
        raise ValueError("bad row")
    except LookupError, ValueError:
        print("unparenthesized: matched")

    try:
        try:
            raise LookupError("missing")
        except LookupError:
            raise
    except LookupError as error:
        print("re-raised:", error)

    try:
        try:
            raise LookupError("missing")
        except LookupError:
            raise ValueError("cannot import") from None
    except ValueError as error:
        print("suppressed display context:", error.__suppress_context__)


def main():
    route("1965")
    route("today")
    group_failures()
    handler_forms()


if __name__ == "__main__":
    main()
