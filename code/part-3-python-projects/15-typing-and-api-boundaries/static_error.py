from contract import unique_by_isbn


def main() -> None:
    records = unique_by_isbn(["id-1"])
    print("generator created:", type(records).__name__)


if __name__ == "__main__":
    main()
