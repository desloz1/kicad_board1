import io
t = io.open("led_board.kicad_sch", encoding="utf-8").read()
d = 0
q = False
i = 0
line = 1
while i < len(t):
    c = t[i]
    if q:
        if c == "\\":
            i += 2
            continue
        if c == '"':
            q = False
    elif c == '"':
        q = True
    elif c == "(":
        d += 1
    elif c == ")":
        d -= 1
        if d < 0:
            print("extra close at line", line)
            break
    if c == "\n":
        line += 1
    i += 1
print("depth", d, "lines", line)
for n, ln in enumerate(t.split("\n"), 1):
    if ln.strip().startswith("(symbol") or ln.strip().startswith("(lib_id") or ln.strip().startswith("(pin "):
        print(n, ln.strip()[:60])
