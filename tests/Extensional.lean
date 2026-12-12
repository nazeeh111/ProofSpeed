/- A definitional equality that can also be checked one field at a time. -/
namespace Extensional

structure Record where
  size : Nat

theorem Record.ext {x y : Record} (h : x.size = y.size) : x = y := by
  cases x
  cases y
  exact congrArg Record.mk h

def enumerate (n : Nat) : Record := ⟨(List.range n).length⟩
def compact (n : Nat) : Record := ⟨n⟩

@[simp] theorem enumerate_size (n : Nat) : (enumerate n).size = n := List.length_range
@[simp] theorem compact_size (n : Nat) : (compact n).size = n := rfl

set_option maxRecDepth 24000
set_option maxHeartbeats 2000000

theorem record_size : enumerate 2048 = compact 2048 := rfl
end Extensional
