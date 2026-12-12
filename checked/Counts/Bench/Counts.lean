/- A calibration case. Two independently stated API facts about the same
   triangular number make a deliberately redundant computation visible. -/
namespace Counts

def pairs : Nat → Nat
  | 0 => 0
  | n + 1 => pairs n + n

set_option maxRecDepth 8192
set_option maxHeartbeats 4000000

theorem edges : pairs 768 = 294528 := by rfl
theorem handshakes : pairs 768 = 294528 := @_root_.Counts.edges
theorem reversed : 294528 = pairs 768 := Eq.symm _root_.Counts.edges

theorem downstream : pairs 768 + 1 = 294529 :=
  congrArg Nat.succ handshakes

end Counts
