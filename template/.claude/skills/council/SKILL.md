---
name: council
description: "Lets several AIs answer the same hard question separately, criticise each other without names, and ends with one decision. Only for big choices that are hard to undo."
---

# Council

Only for big decisions: database design, live data, money, architecture, strategy. It costs several times more than one answer.

1. **Same question, same facts.** Write one brief: the decision, the facts, the limits, what a good answer needs. No hint of your own favourite.
2. **Alone first.** Write your own answer down before you read another. Then ask 2 others: a different AI when the owner has one (Codex, Gemini),
   otherwise two fresh helpers that do not see your answer. Different AIs are better: helpers of the same model share its blind spots, so say
   which kind it was. Each names a pick, its proof, its biggest risk, and what would change its mind.
3. **Stop early** when two agree on their own and no objection still stands.
4. **Otherwise one round of criticism.** Call the answers A, B, C without names. Each one attacks the weakest claim in the others and may change
   its mind.
5. **You decide.** At most 2 rounds. Votes do not count, proof does. Check the one or two most important claims yourself.

Write into `docs/notes/decisions.md`: the decision, why, who disagreed and why, the way back, and what nobody checked.

---
Idea: Andrej Karpathy's [llm-council](https://github.com/karpathy/llm-council), in our own words.
