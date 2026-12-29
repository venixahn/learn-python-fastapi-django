# coding: utf-8


def main():
    # Inside brackets, the expression can continue on the next physical line.
    numbers = (
        1_024, 0b1010, 0o12, 0xA,
        6.02e23, 2 + 3j,
    )
    total = 4 + \
        6
    print("numbers:", numbers, total)
    print("singletons:", True, False, None, ..., NotImplemented)

    if total == 10: verbs = "read"; verb_count = len(verbs)
    print("inline suite:", verbs, verb_count)

    # The suite is the indented body. A comment adds no statement to it.
    if total == 10:
        label = "ten"
    print("adjacent strings:", "read" "ing")
    print("escapes:", repr("line\nnext\t\u00e9"), repr(r"line\n"), b"\x41\n")
    print("triple-quoted:", repr("""line one
line two"""))
    print("formatted:", f"{label!r:>7}", f"{total=}", fr"record\{total}")
    print("raw template:", rt"record\{total}".strings)

    # Soft keywords remain available as identifiers outside their special forms.
    match = "plain name"
    édition = 3
    print("identifiers:", match, édition)

    template = t"label={label!r:>7}"
    interpolation = template.interpolations[0]
    print("template:", template.strings)
    print(
        "interpolation:",
        interpolation.value,
        interpolation.expression,
        interpolation.conversion,
        interpolation.format_spec,
    )


if __name__ == "__main__":
    main()
