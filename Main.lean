import ProofSpeed
import ProofSpeed.Source
open Lean ProofSpeed

unsafe def main (args : List String) : IO Unit := do
  initSearchPath (← findSysroot)
  let result ← match args with
    | ["version"] => pure <| Json.mkObj [("lean", toJson Lean.versionString), ("lean_commit", toJson Lean.githash)]
    | "source" :: file :: mod :: opts => sourceProfile file mod opts
    | ["profile", file] => replayModule file true
    | ["replay", file] => replayModule file false
    | ["compare", old, new] => do compareModules (← readInput old) (← readInput new)
    | _ => throw (IO.userError "usage: proofspeedProbe profile|replay MODULE.olean | compare OLD.olean NEW.olean")
  IO.println result.compress
