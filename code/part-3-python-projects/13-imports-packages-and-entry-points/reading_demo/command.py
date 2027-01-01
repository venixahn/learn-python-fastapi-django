def main():
    print("__name__:", __name__)
    print("__package__:", repr(__package__))
    print("spec name:", __spec__.name if __spec__ is not None else None)
    try:
        from .catalog import TITLE
    except ImportError as error:
        print(f"{type(error).__name__}: {error}")
    else:
        print("title:", TITLE)


if __name__ == "__main__":
    main()
