def add_tag(tags):
    tags.append("queued")
    tags = ["local"]
    return tags


def main():
    tags = ["new"]
    alias = tags
    returned = add_tag(alias)
    print("after call:", tags, returned, alias is tags)

    alias += ["urgent"]
    print("list +=:", tags, alias is tags)
    alias = alias + ["archived"]
    print("list +:", tags, alias, alias is tags)

    marks = ("new",)
    other_marks = marks
    marks += ("queued",)
    print("tuple +=:", marks, other_marks, marks is other_marks)

    record = ("978-000", ["history"])
    record[1].append("fiction")
    print("nested mutation:", record)
    try:
        record[1] += ["classic"]
    except TypeError as error:
        print("assignment back failed:", error)
    print("nested list after +=:", record[1])

    shared = same = []
    separate = []
    print("equal lists:", shared == separate, shared is separate, shared is same)

    title, *topics, year = ("Dune", "fiction", "desert", 1965)
    topic_count: int = len(topics)
    print("unpacked:", title, topics, year, topic_count)

    fields = {"draft": True}
    fields["title"] = title
    del fields["draft"]
    del title
    print("after del:", fields, "title" in locals())


if __name__ == "__main__":
    main()
