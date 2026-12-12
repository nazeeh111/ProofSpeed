import ProofSpeed
import ProofSpeed.Source
import ProofSpeed.Tree
open Lean ProofSpeed

unsafe def main (args : List String) : IO Unit := do
  initSearchPath (← findSysroot)
  let result ← match args with
    | ["version"] => pure <| Json.mkObj [("lean", toJson Lean.versionString), ("lean_commit", toJson Lean.githash)]
    | "source" :: file :: mod :: opts => sourceProfile file mod opts
    | "source-definitions" :: file :: mod :: opts => sourceProfile file mod opts true
    | ["profile", file] => replayModule file true
    | ["profile-definitions", file] => replayModule file true true
    | ["replay", file] => replayModule file false
    | "tree" :: home :: root :: names => Tree.replay home root.toName names
    | "index" :: home :: root :: names => Tree.replay home root.toName names true
    | "inventory" :: old :: new :: names => inventory old new names
    | ["compare", old, new] => do compareModules (← readInput old) (← readInput new)
    | _ => throw (IO.userError "usage: proofspeedProbe profile|replay MODULE.olean | compare OLD.olean NEW.olean | tree LIB_DIR ROOT")
  IO.println result.compress
