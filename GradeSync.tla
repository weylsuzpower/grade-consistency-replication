---------------------------- MODULE GradeSync ----------------------------
(***************************************************************************)
(* Campus-owned grade publication with a central replica.                  *)
(* Three mechanisms can be switched on or off independently:               *)
(*   Authority : a model score is only a proposal (never official).        *)
(*   Idem      : a re-delivered copy of (a, r) is recognized, not re-run.  *)
(*   Order     : the gateway applies revisions contiguously (cursor).      *)
(* All three TRUE = candidate protocol (Rule B).                           *)
(* All three FALSE = arrival-order comparator (Rule A).                    *)
(* One answer a is modeled; the network may reorder, duplicate and (a      *)
(* bounded number of times) drop messages.                                 *)
(***************************************************************************)
EXTENDS Naturals, Sequences, FiniteSets

CONSTANTS Authority, Idem, Order,   \* mechanism switches (BOOLEAN)
          Cmds,                     \* sequence of teacher commands [c, b, g, after]
          Score,                    \* the provisional model score
          MaxDrops                  \* bound on lost messages

Sites == {"campus", "central"}
NoCmd == 0
MaxRev == Len(Cmds)

VARIABLES
  head,      \* campus head revision
  journal,   \* campus journal: sequence of [g, c]
  receipts,  \* commands with a durable outcome at campus
  off,       \* official record per site: <<revision, grade>>
  exposed,   \* history: highest approved revision each site has exposed
  cursor,    \* central cursor (highest contiguous copied revision)
  copies,    \* revisions copied at central
  pubs,      \* publication effects per revision (origin + duplicates)
  net,       \* in-flight campus->central copies (a set: re-delivery possible)
  scoreSent, \* scoring result released by the worker
  drops      \* messages lost so far

vars == <<head, journal, receipts, off, exposed, cursor, copies, pubs,
          net, scoreSent, drops>>

Max(x, y) == IF x > y THEN x ELSE y

Init ==
  /\ head = 0 /\ journal = << >> /\ receipts = {}
  /\ off = [s \in Sites |-> <<0, Score>>]   \* revision 0 = awaiting approval
  /\ exposed = [s \in Sites |-> 0]
  /\ cursor = 0 /\ copies = {}
  /\ pubs = [r \in 1..MaxRev |-> 0]
  /\ net = {} /\ scoreSent = FALSE /\ drops = 0

SetOff(s, r, g) ==
  /\ off' = [off EXCEPT ![s] = <<r, g>>]
  /\ exposed' = IF r > 0 THEN [exposed EXCEPT ![s] = Max(@, r)] ELSE exposed

(* A teacher command reaches the campus (first delivery or a retry).       *)
(* Command k is issued only after the command it depends on has an outcome.*)
TeacherCmd(k) ==
  LET cmd == Cmds[k] IN
  /\ IF cmd.after = 0 THEN TRUE ELSE Cmds[cmd.after].c \in receipts
  /\ IF cmd.c \in receipts
       THEN UNCHANGED vars                         \* retry: stored outcome
       ELSE /\ receipts' = receipts \cup {cmd.c}
            /\ IF cmd.b = head
                 THEN /\ head' = head + 1
                      /\ journal' = Append(journal, [g |-> cmd.g, c |-> cmd.c])
                      /\ SetOff("campus", head + 1, cmd.g)
                      /\ pubs' = [pubs EXCEPT ![head + 1] = 1]  \* origin entry
                 ELSE UNCHANGED <<head, journal, off, exposed, pubs>> \* STALE
            /\ UNCHANGED <<cursor, copies, net, scoreSent, drops>>

(* The scoring worker releases its result (possibly very late).           *)
ReleaseScore ==
  /\ ~scoreSent /\ scoreSent' = TRUE
  /\ UNCHANGED <<head, journal, receipts, off, exposed, cursor, copies, pubs, net, drops>>

(* A score callback (first or repeated) is applied at site s.             *)
ScoreArrives(s) ==
  /\ scoreSent
  /\ IF Authority
       THEN UNCHANGED vars                         \* stored as a proposal only
       ELSE /\ SetOff(s, 0, Score)                 \* arrival order: overwrite
            /\ UNCHANGED <<head, journal, receipts, cursor, copies, pubs, net, scoreSent, drops>>

(* Synchronization agent: sends any committed journal entry (covers the    *)
(* cursor-driven replay, retries after a lost reply, and restarts).       *)
AgentSend(r) ==
  /\ r \in 1..head
  /\ net' = net \cup {[r |-> r, g |-> journal[r].g, c |-> journal[r].c]}
  /\ UNCHANGED <<head, journal, receipts, off, exposed, cursor, copies, pubs, scoreSent, drops>>

(* Gateway applies a copy. The message stays in flight (may be redelivered)*)
(* unless consume = TRUE.                                                  *)
GatewayApply(m, consume) ==
  /\ m \in net
  /\ net' = IF consume THEN net \ {m} ELSE net
  /\ \/ /\ Order /\ m.r > cursor + 1                \* NEED(cursor+1): no change
        /\ UNCHANGED <<off, exposed, cursor, copies, pubs>>
     \/ /\ m.r \notin copies /\ (~Order \/ m.r = cursor + 1)
        /\ copies' = copies \cup {m.r}             \* first copy, linked to origin
        /\ cursor' = IF Order THEN m.r ELSE Max(cursor, m.r)
        /\ SetOff("central", m.r, m.g)
        /\ UNCHANGED pubs
     \/ /\ m.r \in copies
        /\ IF Idem
             THEN UNCHANGED <<off, exposed, cursor, copies, pubs>>   \* ACK
             ELSE /\ pubs' = [pubs EXCEPT ![m.r] = IF @ < 2 THEN @ + 1 ELSE 2] \* new publication (capped)
                  /\ SetOff("central", m.r, m.g)
                  /\ UNCHANGED <<cursor, copies>>
  /\ UNCHANGED <<head, journal, receipts, scoreSent, drops>>

Drop(m) ==
  /\ m \in net /\ drops < MaxDrops
  /\ net' = net \ {m} /\ drops' = drops + 1
  /\ UNCHANGED <<head, journal, receipts, off, exposed, cursor, copies, pubs, scoreSent>>

Next ==
  \/ \E k \in 1..Len(Cmds) : TeacherCmd(k)
  \/ ReleaseScore
  \/ \E s \in Sites : ScoreArrives(s)
  \/ \E r \in 1..MaxRev : AgentSend(r)
  \/ \E m \in net : GatewayApply(m, TRUE) \/ GatewayApply(m, FALSE) \/ Drop(m)

(* Fairness: the agent keeps replaying the next missing revision and the  *)
(* network eventually delivers it; teachers eventually get their outcome.  *)
Fairness ==
  /\ \A k \in 1..Len(Cmds) : WF_vars(TeacherCmd(k))
  /\ WF_vars(ReleaseScore)
  /\ \A r \in 1..MaxRev : WF_vars(AgentSend(r) /\ r = cursor + 1 /\ [r |-> r, g |-> journal[r].g, c |-> journal[r].c] \notin net)
  /\ \A r \in 1..MaxRev : SF_vars(\E m \in net : m.r = r /\ GatewayApply(m, TRUE))

Spec == Init /\ [][Next]_vars /\ Fairness

---------------------------------------------------------------------------
TypeOK ==
  /\ head \in 0..MaxRev /\ cursor \in 0..MaxRev /\ copies \subseteq 1..MaxRev
  /\ drops \in 0..MaxDrops

(* Approval preservation: once a site has exposed approved revision r, its  *)
(* official record is always an authorized decision no older than r.       *)
ApprovalPreservation ==
  \A s \in Sites :
    exposed[s] > 0 =>
      /\ off[s][1] >= exposed[s]
      /\ off[s][1] \in 1..head
      /\ off[s][2] = journal[off[s][1]].g

(* Publication uniqueness: at most one logical publication per (a, r).     *)
PublicationUniqueness == \A r \in 1..MaxRev : pubs[r] <= 1

(* Central holds a contiguous prefix of the campus journal.                *)
CentralPrefix == copies = 1..cursor /\ cursor <= head

(* Conditional convergence: both sites end on the final authorized pair.   *)
Agreed == off["campus"] = off["central"] /\ off["campus"][1] = head /\ head > 0
Convergence == <>[]Agreed
=============================================================================
