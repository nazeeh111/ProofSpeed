import ProofSpeed

/-! Read the direct constants in proof values. The comparator and kernels
    check these objects separately. No dependency is inferred from syntax. -/

open Lean ProofSpeed

def main (args : List String) : IO Unit := do
  let file :: targets := args | throw (IO.userError "provide an object and target names")
  let input ← readInput file
  let mut found := []
  for ci in input.data.constants do
    let .thmInfo proof := ci | continue
    let deps := proof.value.getUsedConstantsAsSet
    let hits := targets.filter (fun name => deps.contains name.toName)
    found := (ci.name.toString, toJson hits) :: found
  IO.println (Json.mkObj found).compress
