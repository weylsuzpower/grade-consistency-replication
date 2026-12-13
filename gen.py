import itertools, sys
cmds3 = '<<[c |-> 1, b |-> 0, g |-> 74, after |-> 0], [c |-> 2, b |-> 1, g |-> 74, after |-> 1], [c |-> 3, b |-> 2, g |-> 80, after |-> 2]>>'
cmds4 = cmds3[:-2] + ', [c |-> 4, b |-> 1, g |-> 90, after |-> 1]>>'
for name, cmds in [("w3", cmds3), ("w4", cmds4)]:
  for A,I,O in itertools.product([True,False],repeat=3):
    tag = f"{name}_{'A' if A else 'a'}{'I' if I else 'i'}{'O' if O else 'o'}"
    b = lambda x: "TRUE" if x else "FALSE"
    open(f"MC_{tag}.tla","w").write(f"""---- MODULE MC_{tag} ----
EXTENDS GradeSync
MCCmds == {cmds}
====
""")
    open(f"MC_{tag}.cfg","w").write(f"""CONSTANTS
  Authority = {b(A)}
  Idem = {b(I)}
  Order = {b(O)}
  Score = 51
  MaxDrops = 2
  Cmds <- MCCmds
SPECIFICATION Spec
INVARIANTS TypeOK ApprovalPreservation PublicationUniqueness
PROPERTIES Convergence
""")
