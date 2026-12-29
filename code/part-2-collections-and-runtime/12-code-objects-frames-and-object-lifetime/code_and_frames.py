import dis
import inspect


def make_adjuster(offset):
    def adjust(value, scale=2):
        result = value * scale + offset
        frame = inspect.currentframe()
        if frame is None:
            raise RuntimeError("this demonstration needs Python frame support")
        try:
            names = ("value", "scale", "offset", "result")
            local_values = {key: frame.f_locals[key] for key in names}
            print("active code:", frame.f_code.co_name)
            print("caller:", frame.f_back.f_code.co_name)
            print("locals:", local_values)
        finally:
            del frame
        return result

    return adjust


def main():
    adjust_low = make_adjuster(3)
    adjust_high = make_adjuster(10)
    code = adjust_low.__code__
    print("same function:", adjust_low is adjust_high)
    print("same code:", code is adjust_high.__code__)
    print("signature:", inspect.signature(adjust_low))
    print("closure name:", "offset" in code.co_freevars)
    low_closure = inspect.getclosurevars(adjust_low).nonlocals
    high_closure = inspect.getclosurevars(adjust_high).nonlocals
    print("closure values:", low_closure["offset"], high_closure["offset"])
    arithmetic = [
        (instruction.opname, instruction.argrepr)
        for instruction in dis.get_instructions(adjust_low)
        if instruction.opname == "BINARY_OP" and instruction.argrepr in {"*", "+"}
    ]
    print("CPython arithmetic instructions:", arithmetic)
    print("first result:", adjust_low(4))
    print("second result:", adjust_high(4))


if __name__ == "__main__":
    main()
