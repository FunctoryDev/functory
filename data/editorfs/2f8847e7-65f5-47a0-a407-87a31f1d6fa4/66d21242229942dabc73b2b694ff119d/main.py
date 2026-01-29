# New Python file

import sys, time
try:
    sys.stdout.reconfigure(line_buffering=True)
    sys.stderr.reconfigure(line_buffering=True)
except Exception:
    pass

def main(name: str = "world"):
    print("Hello", name, flush=True)
    for i in range(51):
        print(f"i = {i}", flush=True)
        time.sleep(0.1)
    return {"greeted": name}
