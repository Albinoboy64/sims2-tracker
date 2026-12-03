"""How many upvalues each function in a Lua script uses, from Lua 5.1 bytecode (lupa compiles it, string.dump gives
the bytes). The game runs Lua 5.0, which refuses a whole script if any function has more than 32 upvalues (5.1 allows
60), so the bridge must stay within 32 (found in game on 3 Dec 2026: bridge 4 didn't load at all)."""
LUA50_MAX_UPVALUES = 32


def upvalues(dump):
    """[(line defined, upvalue count)] for every function in a Lua 5.1 bytecode dump, the main chunk first."""
    if dump[:4] != b"\x1bLua" or dump[4] != 0x51:
        raise ValueError("not Lua 5.1 bytecode")
    little, int_size, size_t, instr, num_size = dump[6] == 1, dump[7], dump[8], dump[9], dump[10]
    pos = 12
    out = []

    def take(n):
        nonlocal pos
        b = dump[pos:pos + n]
        pos += n
        return b

    def integer():
        return int.from_bytes(take(int_size), "little" if little else "big", signed=True)

    def size():
        return int.from_bytes(take(size_t), "little" if little else "big")

    def string():
        n = size()
        return take(n)

    def function():
        string()                        # source
        line = integer()
        integer()                       # last line
        nups = take(1)[0]
        take(3)                         # parameters, vararg, stack size
        take(integer() * instr)         # code
        for _ in range(integer()):      # constants
            t = take(1)[0]
            if t == 1:
                take(1)
            elif t == 3:
                take(num_size)
            elif t == 4:
                string()
        out.append((line, nups))
        for _ in range(integer()):      # functions inside
            function()
        take(integer() * int_size)      # line info
        for _ in range(integer()):      # local names
            string()
            integer()
            integer()
        for _ in range(integer()):      # upvalue names
            string()
    function()
    return out
