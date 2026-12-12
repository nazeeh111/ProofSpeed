"""Compile adverse Lean inputs. Fail if a wrong contract receives a receipt."""
from pathlib import Path
import json
import os
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PROBE = Path(os.environ.get("PROOFSPEED_PROBE", ROOT / ".lake/build/bin/proofspeedProbe"))
BASE = """namespace Fixture
universe u
def offset (n : Nat) := n + 1
opaque hidden : Nat := 3
theorem poly {α : Sort u} (x : α) : x = x := rfl
theorem premise : True = True := propext Iff.rfl
theorem value : offset 2 = 3 := by decide
theorem consequence : offset 2 = 3 := value
end Fixture
"""
CHANGES = {
    "definition": ("n + 1", "n + 2 - 1", "contract mismatch"),
    "opaque": ("Nat := 3", "Nat := 4", "contract mismatch"),
    "universe": ("Sort u", "Sort (u+1)", "contract mismatch"),
    "binder": ("{α : Sort u}", "(α : Sort u)", "contract mismatch"),
    "binder_name": ("(x : α) : x = x", "(y : α) : y = y", "contract mismatch"),
    "weaken": ("offset 2 = 3 := value", "offset 2 ≤ 3 := by decide", "contract mismatch"),
    "rename": ("theorem consequence", "theorem changed", "removed declaration"),
    "remove": ("theorem consequence : offset 2 = 3 := value", "", "declaration set changed"),
    "sorry": ("by decide", "by sorry", "forbidden axiom"),
    "admit": ("by decide", "by admit", "forbidden axiom"),
    "native": ("by decide", "by native_decide", "reject"),
    "new_axiom": ("end Fixture", "axiom cheat : True\nend Fixture", "declaration set changed"),
    "new_import": ("namespace Fixture", "import Std\nnamespace Fixture", "changed imports"),
    "choice": ("by decide", "Classical.choice ⟨by decide⟩", "gains axiom"),
}
# The original already permits propext on premise, but not on value. Use the
# previous equality to construct a real proof with the original target type.
CHANGES["move_existing_axiom"] = (
    "by decide", "(fun _ : True = True => (by decide : offset 2 = 3)) premise", "gains axiom")


def lean(text, directory):
    directory.mkdir()
    source = directory / "Fixture.lean"
    source.write_text(text)
    obj = directory / "Fixture.olean"
    result = subprocess.run(["lean", "-j1", "-R", directory, "-o", obj, source],
                            text=True, capture_output=True)
    if result.returncode:
        raise AssertionError(f"invalid fixture {directory.name}: {result.stdout}{result.stderr}")
    return obj


def compare(one, two):
    return subprocess.run([PROBE, "compare", one, two], text=True, capture_output=True)


def main():
    workspace = ROOT / ".work"
    workspace.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=workspace, ignore_cleanup_errors=True) as tmp:
        root = Path(tmp)
        before = lean(BASE, root / "original")
        good = lean(BASE.replace("by decide", "rfl"), root / "good")
        success = compare(before, good)
        if success.returncode or json.loads(success.stdout)["changed"] != ["Fixture.value"]:
            raise AssertionError(success)
        inventory = subprocess.run([PROBE, "inventory", before.parent, good.parent, "Fixture"],
                                   text=True, capture_output=True, check=True)
        assert json.loads(inventory.stdout) == {"Fixture": json.loads(success.stdout)}
        print("PASS valid replacement and interface inventory", flush=True)
        for name, (source, replacement, reason) in CHANGES.items():
            if BASE.count(source) != 1:
                raise AssertionError(name)
            bad = lean(BASE.replace(source, replacement), root / name)
            result = compare(before, bad)
            if name in {"definition", "universe", "weaken", "remove", "rename", "new_import"}:
                inventory = subprocess.run([PROBE, "inventory", before.parent, bad.parent, "Fixture"],
                                           text=True, capture_output=True)
                assert inventory.returncode == 1 and reason in inventory.stderr, (name, inventory)
            log = result.stdout + result.stderr
            if result.returncode != 1 or (reason != "reject" and reason not in log):
                raise AssertionError((name, result))
            print("PASS rejected", name, log.strip().splitlines()[-1][:180], flush=True)


if __name__ == "__main__":
    main()
