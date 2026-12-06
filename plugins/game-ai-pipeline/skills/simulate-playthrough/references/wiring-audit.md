# Wiring audit — is this system actually connected?

A system is wired when there is an unbroken path from *something the player does* to *player
state that changes and persists*. Games accumulate breaks in that chain: a feature gets built
front-to-back, the last link is left as a stub, and the data files still describe a complete
system. From the content JSON it looks finished. Only the code says otherwise.

Audit the systems your conclusion rests on. You don't need to audit the whole game.

## The four links

Follow the value forward. Each link is a separate place it can die.

**1. Does the trigger fire?**
Find the emit site, not just the subscriber. A handler subscribed to an event that nothing
raises is dead code that reads as live. Search for the invocation, not the enum member — the
enum member will appear in the handler, the switch, and the content file, all without anyone
ever raising it.

**2. Does the handler do work?**
Open it. `TODO`, `NotImplementedException`, a bare log line, or an empty method body means the
feature is decorative. Stubs are especially common in outcome/effect dispatchers where most
cases are real and one or two are not.

**3. Does the effect apply to state?**
This is where the expensive failures hide. Computing a value, formatting it, and rendering it
into a label are three things that all happen without changing anything. Find the mutation:
the write to the entity, the currency grant, the stat update. If the only thing downstream of
the computation is a UI binding, the system displays but does not do.

**4. Does it persist?**
An in-memory mutation that never reaches the server or save file resets on reload. Check for
the save/sync call and confirm it isn't commented out — and if it is, check whether some
*other* call happens to include the same fields, which is easy to miss and makes the difference
between "resets every session" and "works fine".

## Fast checks

Enumerate every mutation site for the resource you care about and see what's actually there:

```
grep -rn "AddCurrency\|EarnCurrency\|GrantReward" <client-src>
```

A short list is informative. If a system you believe pays out doesn't appear in it, you have
your finding.

Then, for a specific suspect value, trace it forward:

```
grep -rn "GetIncome\|shopIncome" <src>
```

If every hit is a computation or a display binding and none is a grant, the system is
display-only.

For events: compare emit sites against subscribers.

```
grep -rn "Invoke(QuestEvent\." <src>     # who raises
grep -rn "QuestEvent.DailyLogin" <src>  # who listens / references
```

Members that appear only in the second list never fire.

## Reporting what you find

Distinguish these, because they need different people:

- **Not wired** — the path is broken. An engineering bug. Say which link broke and cite it.
- **Wired but unreachable** — the code works, but nothing routes the player to it. A design or
  content gap.
- **Wired but trivially exploitable** — e.g. the client dictates the amount. Worth flagging even
  when nobody asked about security, because it means the balance numbers are advisory.

State the consequence in player terms. "There is no recurring income, so the player's balance
only falls" lands with a designer. "`GetIncome()` has no caller that grants" does not, on its
own — include it as the citation, not as the finding.

## Don't over-apply this

The point is to protect the conclusion, not to audit the codebase. If a system doesn't affect
the question you were asked, note it in passing or leave it out. A report where every finding
is load-bearing is worth more than an exhaustive list the designer has to triage.
