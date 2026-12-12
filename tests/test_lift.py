import unittest

from proofspeed_cli.optimize import lifting


class Representatives(unittest.TestCase):
    link = {"injection": "Box.tag", "map": "Tag.shift_tag", "law": "Box.shift_id"}

    def test_source_preserves_free_names(self):
        for head, body in [
                ("lemma shift_id (c : Tag) : shift (𝟙 X) c = c := ", "by\n  obtain ⟨L⟩ := c\n  rfl"),
                ("lemma Tag.shift_id c : shift (𝟙 X) c = c := ", "c.out_eq ▸ rfl")]:
            rule, proof, reason = lifting(body, head, self.link)
            self.assertEqual(rule, "lift")
            self.assertEqual(proof.count("(_root_.Box.tag proofSpeedRep)"), 2)
            self.assertIn("shift (𝟙 X)", proof)
            self.assertIn("repeat rewrite [_root_.Tag.shift_tag]", proof)
            self.assertIn("rewrite [_root_.Box.shift_id]", proof)
            self.assertIn("Tag.shift_tag", reason)

    def test_unsupported_source(self):
        for lhs in ["c' = c'", "Ac = Ac", "p.c = p.c", "x ≤ c", "x = c; done", "x = c --", "x = c = x"]:
            self.assertIsNone(lifting("c.out_eq ▸ rfl", f"lemma t c : {lhs} := ", self.link))
        for body in ["by rfl", "by obtain ⟨x⟩ := y\n rfl", "c.out_eq ▸ rfl\n#check Nat"]:
            self.assertIsNone(lifting(body, "lemma t c : c = c := ", self.link))
