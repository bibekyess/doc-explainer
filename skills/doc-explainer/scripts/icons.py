#!/usr/bin/env python3
"""Search the Tabler icon names: python3 icons.py money"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import assets as A
q = sys.argv[1] if len(sys.argv) > 1 else ""
names = A.list_icons(q)
print(f"{len(names)} icons" + (f" matching '{q}'" if q else ""))
print("  ".join(names[:300]))
if q and not names:
    near = A.suggest_icons(q)
    if near:
        print("closest: " + "  ".join(near))
