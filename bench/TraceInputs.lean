import Lake.Build.Trace

/-! A portable replay checks Lake's own input hash on the relocated source,
    without trusting or opening absolute paths embedded by a different host. -/
def main (names : List String) : IO Unit := do
  let mut entries := []
  for path in names do
    let hash := Lake.Hash.ofText (← IO.FS.readFile path)
    entries := (path, Lean.toJson hash) :: entries
  IO.println (Lean.Json.mkObj entries).compress
