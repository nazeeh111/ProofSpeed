import Lean

/-! Run Lean's own frontend with asynchronous elaboration disabled. The editable
region is the term in a parsed simple declaration value. No source regex decides
where a proof ends. -/
open Lean Lean.Elab

namespace ProofSpeed

private partial def values (s : Syntax) : Array (Nat × Nat) := Id.run do
  if s.getKind == "Lean.Parser.Command.declValSimple".toName then
    if let some lo := s[1].getPos? then
      if let some hi := s[1].getTailPos? then
        return #[(lo.byteIdx, hi.byteIdx)]
    return #[]
  let mut out := #[]
  for a in s.getArgs do out := out ++ values a
  return out

/-- Find concrete tactic nodes in the parsed proof, excluding trivia. -/
private partial def tactics (s : Syntax) : Array Json := Id.run do
  let args : Array Syntax := s.getArgs
  if let some (Syntax.atom _ word) := args[0]? then
    if ["omega", "linarith", "nlinarith", "ring", "grind", "simp", "simp_all",
        "aesop", "norm_num", "decide", "positivity", "rw"].contains word then
      if let some a := s.getPos? then
        if let some b := s.getTailPos? then
          return #[Json.mkObj [("tactic", toJson word), ("start", toJson a.byteIdx),
            ("end", toJson b.byteIdx)]]
  let mut out := #[]
  for a in s.getArgs do out := out ++ tactics a
  return out

private def locations (env : Environment) (ctx : Parser.InputContext)
    (cmds : Array Syntax) : CoreM (Array Json) := do
  let names := env.constants.foldStage2 (fun acc n c => if c.isTheorem then acc.push n else acc) #[]
  let mut ranges := #[]
  for cmd in cmds do
    let some lo := cmd.getPos? | continue
    let some hi := cmd.getTailPos? | continue
    let #[(a,b)] := values cmd | continue
    ranges := ranges.push (lo.byteIdx, hi.byteIdx, a, b, tactics cmd)
  let mut entries := #[]
  for n in names do
    let some r ← findDeclarationRanges? n | continue
    let selection := r.selectionRange.pos
    let atName := (ctx.fileMap.ofPosition selection).byteIdx
    for (start, stop, a, b, sites) in ranges do
      if start ≤ atName && atName < a && a < b && b ≤ stop then
        entries := entries.push <| Json.mkObj [
          ("name", toJson n.toString), ("line", toJson selection.line),
          ("column", toJson selection.column), ("start", toJson start),
          ("end", toJson stop), ("body_start", toJson a), ("body_end", toJson b),
          ("tactics", .arr sites)]
        break
  return entries

/-- Locations for explanation only. These never enter the set of editable spans. -/
private def definitionLocations (env : Environment) : CoreM (Array Json) := do
  let names := env.constants.foldStage2 (fun acc n c => match c with
    | .defnInfo v => if v.safety == .safe then acc.push n else acc
    | _ => acc) #[]
  let mut entries := #[]
  for n in names do
    let some r ← findDeclarationRanges? n | continue
    let pos := r.selectionRange.pos
    entries := entries.push <| Json.mkObj [("name", toJson n.toString),
      ("line", toJson pos.line), ("column", toJson pos.column)]
  return entries

private def frontendOptions (args : List String) : IO Options := do
  let mut opts : Options := {}
  for arg in args do
    let [key, val] := arg.splitOn "=" | throw (IO.userError s!"bad Lean option {arg}")
    if val == "true" || val == "false" then
      opts := opts.setBool key.toName (val == "true")
    else if let some num := val.toNat? then
      opts := opts.set key.toName num
    else throw (IO.userError s!"expected boolean or natural number option {arg}")
  return opts.setBool "Elab.async".toName false

unsafe def sourceProfile (file mod : String) (args : List String) (definitions := false) : IO Json := do
  let input ← IO.FS.readFile file
  if input.contains '\r' then throw (IO.userError "use LF newlines for byte-accurate edits")
  let opts ← frontendOptions args
  let ctx := Parser.mkInputContext input file
  Lean.enableInitializersExecution
  let t0 ← IO.monoNanosNow
  let (header, parserState, msgs) ← Parser.parseHeader ctx
  let t1 ← IO.monoNanosNow
  let (env, messages) ← processHeader header opts msgs ctx (mainModule := mod.toName)
  let t2 ← IO.monoNanosNow
  let state ← IO.processCommands ctx parserState (Command.mkState env messages opts)
  let env := state.commandState.env
  let _ := env.checked.get
  let t3 ← IO.monoNanosNow
  if state.commandState.messages.hasErrors then
    for msg in state.commandState.messages.toList do
      if msg.severity == .error then IO.eprintln (← msg.toString)
    throw (IO.userError "frontend rejected source")
  let (spans, _) ← (locations env ctx state.commands).toIO
    {fileName := file, fileMap := ctx.fileMap, options := opts} {env}
  let mut extra := []
  if definitions then
    let (defs, _) ← (definitionLocations env).toIO
      {fileName := file, fileMap := ctx.fileMap, options := opts} {env}
    extra := [("definition_locations", Json.arr defs)]
  return Json.mkObj <| extra ++ [
    ("header_ns", toJson (t1-t0)), ("load_ns", toJson (t2-t1)),
    ("elaboration_ns", toJson (t3-t2)), ("spans", .arr spans)]

end ProofSpeed
