# Workflows vs agents

Assumes you have read [What are AI agents?](../what-are-ai-agents/README.md), which covers who decides the next step, the agent loop, tools, step caps and the repeat guard.

## The idea in a paragraph

"Workflow or agent" sounds like one label for a whole system, but you make the choice separately for each decision inside it: which step runs next, what input it gets and when to stop. Code can own some of these and the model others. If the model makes a decision, the system can cope with cases you did not think of, but it usually costs more, takes longer and is harder to predict and debug. Ask which decision you cannot write as code, and which small part needs it.

## How it works

### Shapes that keep the path in code

The pattern names in this table are Anthropic's (prompt chaining, parallelization, routing, orchestrator-workers, evaluator-optimizer).

| Shape | Fixed in advance | Decided while running | Typical weakness |
|---|---|---|---|
| Chain | the steps and their order | no part of the path | delay adds up, and an early bad output flows on |
| Parallel | the pieces, or the number of tries | no part of the path | needs a rule for combining and for disagreement |
| Route | the set of branches | which branch | wrong branch, or an input that fits none |
| Planner with workers (orchestrator-workers) | that the job will be split | the pieces | bad split, unknown cost |
| Generate and check (evaluator-optimizer) | the criteria and round limit | how many rounds | the checker can be wrong |

- A chain can have a gate between steps, a test that decides whether to go on. If plain code such as a schema check or a sum can judge, use it before asking a model.
- Parallel means running independent pieces at once, or one piece several times and voting. It shortens the wait, not the bill.
- Shapes nest: a chain step can be a whole agent.
- In planner with workers the model chooses the pieces while code runs and combines them. Anthropic lists it as a workflow, though it sits part of the way to an agent. See [Goal decomposition](../goal-decomposition/README.md). For generate and check, see [Self-reflection loops](../self-reflection-loops/README.md).

"Workflow" is used loosely, even for paths whose steps are whole agents, so say which you mean.

### Who holds the three decisions

| Decision | Code holds it when | The model holds it when |
|---|---|---|
| Next step | you wrote the order or the branches | it picks the next action |
| Input | you wrote what each step receives | it picks the tool arguments, or what to read or pass on |
| When to stop | the path ends, or a test passes | it says the job is done |

An agent hands all three to the model, while your code still owns the tool list, permissions, hard limits and which actions need approval. A route hands over only part of the next step. So control comes in degrees rather than two boxes, a view the smolagents documentation (Hugging Face) also takes.

### How to choose

This order is advice: try the simplest thing first and measure it.

1. Try ordinary code. Microsoft's Agent Framework documentation says that if a function can handle the task, you should write the function.
2. Try one model call with good context and score it on saved test cases. This is the baseline to beat.
3. If it fails, find where. Too much in one call suggests a chain, mixed kinds of input a route, slow independent parts parallel calls, pieces that depend on the input planner with workers, and fixable drafts with clear criteria generate and check.
4. Use an agent only for the part where you cannot list the steps, each step gets real feedback such as a tool result or test output, and the harm from a wrong action is limited.
5. Keep extra complexity only if measurements show a gain, which Anthropic also advises.

A 2026 Claude article suggests giving the whole task to one agent before splitting it into stages. The OpenAI Agents SDK documentation says that directing the flow in code is more predictable in speed, cost and performance.

Also ask about untrusted input, meaning text you did not write, such as a web page, an email or an uploaded file. It can carry prompt injection: text the model takes as instructions. The risk grows when the model uses that text to pick the next step, its input or when to stop. The demo agent picks which file to read from what another file says. As advice, limit in code which files, tools and actions are reachable.

Then ask: Can you draw the path before seeing the input? Can you cheaply check an answer? What does a wrong action cost? Is there a time or price limit per request? Will someone have to explain one particular run?

### Mixing the two

Useful hybrids include:

- A fixed outer path with one narrow agent step: few tools, a low cap, a defined result shape. HumanLayer's 12-factor agents recommends small agents inside a mostly deterministic system, about 3 to 10 steps, maybe 20. That is opinion, not measurement.
- A route first: common cases take a fixed path and the rest go to an agent.
- A fixed path with an agent as fallback when a code check fails, as in the example.
- The model decides and code executes. Before a risky or irreversible action, pause, ask a person, save the state and resume later. This needs your code to own the loop, so it can pause between the tool choice and the tool run (HumanLayer makes this point).

Advice for all of them: run a check that must never be skipped in code, outside the model's choice. A tool the model may call is a tool it may skip. Test the gate too: one that notices a missing answer can still pass a wrong one.

### Cost, delay and reliability

**Cost.** A fixed path usually has a call count you know or can bound in advance, with planner with workers as the exception. An agent's count is bounded by your caps. A plain loop also sends the history again on each call. As arithmetic, not a measurement: if call number n carries n thousand tokens, ten calls send 55,000 in total and twenty send 210,000. Smaller models, caching and trimming context help.

**Delay.** Sequential steps add up, and parallel pieces take about as long as the slowest. An agent's delay has no fixed shape, so give it a time budget.

**Reliability.** Being right on average, right every time on the same input and safe when failing are different things. The tau-bench paper (2024) uses pass^k for the probability that k repeats of a task all succeed. A gpt-4o function-calling agent on its retail tasks scored about 61% at pass^1 and about 25% at pass^8. That is one benchmark with 2024 models and no workflow to compare, but it shows why one good run proves little.

Errors also feed later steps. As arithmetic only: ten independent steps that each succeed 95% of the time all succeed about 60% of the time. Real steps are rarely independent, so this is no prediction. A fixed path gives you a known place for a check. For each step, decide when to retry, what to fall back to and what happens when retries run out.

A retry, or a resume after a crash, can send the same message or take the same payment twice. As advice: record each risky action before and after it runs, check whether it already took effect, and where the receiving service accepts one, send an idempotency key (an ID that lets it ignore a repeat).

### What the measurements show

Each study here is narrow, and none settles the question.

**A fixed pipeline.** Agentless (2024) repairs repository bugs in three set phases. On the SWE-bench Lite benchmark it resolved 32.00% of issues (96 of 300) at an average of $0.70 each. That was the highest among the open-source tools it was compared with, not overall: the top listed system reached 43.00%. Some agents cost less per issue, $0.14 to $0.65, and solved fewer.

**A case where the agent version scored higher.** A 2025 company paper, listed on arXiv as a NeurIPS 2025 workshop paper, compared a fixed expert script with an agentic version (the model chooses its next actions) for repairing syntax in translated hardware code, over 42 functions. A testbench is code that exercises the hardware design to test it. With a 30B (30 billion parameter) model, 72.1% reached the testbench with the script and 95.3% with the agentic version, and final success was 33.5% against 42.1%. With a 235B model, final success was 53.5% against 55.8%, and a non-agentic variant with retrieval (looked-up reference text added to the prompt) did best at 58.1%. The same variant was worst at 30B, at 19.5% against 33.5% and 42.1%. The authors say its 2.3 point lead at 235B may be run-to-run variance. It is one narrow domain with no cost or delay comparison.

**Cost beside accuracy.** Kapoor et al. (2024) report mean accuracy and mean total cost over five runs on the 164 HumanEval programming tasks, at April 2024 prices. Selected rows:

| Setup | Accuracy | Total cost |
|---|---|---|
| LDB, a debugger agent, run by the paper's authors with GPT-4 | 93.3% | $6.36 |
| "Warming" baseline: retries with rising temperature (more randomness) | 93.2% | $2.45 |
| Simple retry baseline | 92.0% | $2.51 |
| Plain GPT-4 | 89.6% | $1.93 |
| LATS, an agent search method, with GPT-4 | 88.0% | $134.50 |
| Escalating from cheap to costly models | 85.0% | $0.27 |

Cost differs far more than top accuracy. The top three are within 1.3 points. The leading agent is 0.1 points above the Warming baseline, not a significant difference, at about 2.6 times the cost, and from cheapest to costliest row the bill grows nearly 500 times. These are agent designs against simple loops, not hand-written workflows. Both retry baselines retry only when the given example tests fail, so a code check drives the retry. As advice: report cost and delay beside accuracy, and compare against a strong simple baseline on the same cases.

### Debugging

Keep a trace (the record of a whole run) with a span for each step: what the model saw and returned, tool calls, time, tokens and why it stopped. In a workflow, find the failing step by position and test it alone. Agent runs take different paths, and the Agentless authors note they can reach 30 or 40 turns and be hard to debug.

As advice: check the tools and arguments used as well as the final answer, and save each failure as a test case.

### Moving between them

Add autonomy when a route's "other" branch keeps growing or requests combine things no branch combines. Hand over only the failing part. Remove it when traces show nearly the same tool sequence every time, cost or delay is over budget, or runs must be explained. Either way, compare old and new on the same saved cases, including rare ones, and test again when the model changes.

## A small version in code

The code in the `code/` folder needs only Python 3, with no API key. A pin is a line that fixes a package to one version, such as `inkpress==2.9.1`, where `inkpress` is invented. A line `-r pins/base.txt` says to read that file's pins too. The question is whether the pin, in `requirements.txt` or an included file, is at least 2.10.0.

One fake model made of a few if-statements serves all three designs. Its failures are scripted to show where each design can break. They are not failure rates.

Four names appear in the snippets. `NEED` is the required version, `"2.10.0"`. `read` returns a file's text. `extract` reads `requirements.txt` and asks the model for the pin. `compare` compares versions as numbers, so 2.9.1 is older than 2.10.0.

A careless fake skips `compare` and uses this instead:

```python
def careless_compare(pinned_version, needed_version):
    """The scripted mistake: compares text, so "2.9.1" sorts after "2.10.0"."""
    if pinned_version >= needed_version:
        return "ok"
    return "too old"
```

The agent runs in a loop where the model picks each step and code owns the two tools and the cap:

```python
def loop(model, files, job, cap):
    """The model picks each step. Code owns the two tools and the step cap."""
    history = []
    for _ in range(cap):
        verb, _, arg = model(job, history).partition(" ")
        if verb == "finish":
            return arg or "unknown"
        if verb == "read":
            history.append(read(files, arg))
        elif verb == "compare":
            history.append(compare(arg))
        else:
            history.append("no such action")
    return "unknown"
```

The three designs are short:

```python
def workflow(model, files):
    """Fixed path: read, extract, compare in code, report."""
    return model("report", [compare(extract(model, files))])


def agent(model, files):
    """The model decides what to read, whether to compare and when to stop."""
    return "inkpress: " + loop(model, files, "agent", cap=6)


def hybrid(model, files):
    """Fixed path, with a read-only finder loop when extraction is unusable."""
    found = extract(model, files)
    if compare(found) == "unknown":  # the gate: it cannot spot a wrong version
        found = loop(model, files, "finder", cap=4)
    return model("report", [compare(found)])
```

The finder loop only looks for the pin. The comparison stays in code.

Running `python3 -B compare.py` prints this. Here `calls` counts model calls. The right answer is "too old" in every case.

```text
flat           workflow  inkpress: too old  calls=2
flat           agent     inkpress: too old  calls=3
flat           hybrid    inkpress: too old  calls=2
nested         workflow  inkpress: unknown  calls=2
nested         agent     inkpress: too old  calls=4
nested         hybrid    inkpress: too old  calls=5
careless       workflow  inkpress: too old  calls=2
careless       agent     inkpress: ok       calls=2
careless       hybrid    inkpress: too old  calls=2
stale comment  workflow  inkpress: ok       calls=2
stale comment  agent     inkpress: ok       calls=3
stale comment  hybrid    inkpress: ok       calls=2
Correct answer in every case: too old. Failures are scripted, not measured rates.
```

- **flat:** the pin is in the first file. All three are right, and the agent uses one more call.
- **nested:** the pin is in an included file. The workflow never follows the include and answers "unknown", which at least is visible. The agent finds it in 4 calls, and the hybrid in 5 because it also pays for the failed first try. The difference is scripted: the fake model has an include rule that the workflow was not given. It is not evidence that agents adapt better.
- **careless:** the agent skips the compare tool and answers "ok". It made fewer calls than the careful agent, 2 against 3, and nothing in the answer looks wrong. The other two always compare in code.
- **stale comment:** the first line of `requirements.txt` is `# was inkpress==2.12.0`, above the `-r` line. The fake's pattern searches the whole text, comments included, and takes the first match. All three answer "ok". The hybrid's gate does not fire, because it only notices a missing or unreadable pin.

The fix is to ignore comment lines, not to add autonomy. Real work needs no model here.

## Where it goes wrong

- Treating the agent as the advanced version and the workflow as the beginner one.
- Expecting parallel calls to be cheaper. They are faster.
- Confusing this choice with the choice between one agent and several.
- Giving the model a checking tool and assuming the check happens.
- Assuming a fixed path cannot be wrong. It can fail, loudly or silently, on input it was not written for.
- Assuming an agent handles bad input because it adapts. It can trust a misleading line too.
- Comparing designs on one run per case, or against a weak baseline.

## Check yourself

1. Which three decisions can the model hold in an agent?
2. A job's subtasks depend on the input, but you want code to run and combine them. Which shape fits?
3. What does running independent pieces in parallel improve, and what does it leave unchanged?
4. In the demo, why does the careless agent answer wrongly on the same files where the workflow is right?
5. Why do all three designs miss the stale comment, and why does the hybrid's fallback not help?
6. An agent succeeds 9 times in 10 on a task. Why is that not enough to call it reliable?
7. Your traces show an agent calling the same three tools in the same order almost every time. What would you try, and what would you check first?
8. Before saying an agent design beats a simpler one, what must you compare besides accuracy, and against what?

<details>
<summary>Answers</summary>

1. Which step runs next, what input it gets and when to stop.
2. Planner with workers.
3. It shortens the wait. The number of calls and the spend do not fall.
4. The agent could skip the compare tool and compare text. The workflow always compares in code.
5. Each takes the version in the comment. The gate fires on a missing or unreadable pin, not on a wrong one.
6. The same input may fail on some runs. Check whether all repeated attempts pass and how the failures end.
7. Write that sequence as code and keep the agent for the rest. First check the rare cases on saved tests.
8. Cost and delay, against a strong simple baseline on the same cases.

</details>

## Sources

Links checked December 2026.

1. Anthropic, "Building effective agents" (2024). https://www.anthropic.com/research/building-effective-agents. Taken: the five pattern names, orchestrator-workers listed as a workflow, and adding complexity only when it measurably helps. Licence: unknown; all rights reserved assumed.
2. Claude blog, "Common workflow patterns" (2026). https://claude.com/resources/articles/common-workflow-patterns-for-ai-agents-and-when-to-use-them. Taken: trying a single agent call first. Licence: unknown.
3. Hugging Face, smolagents documentation, "What are agents?" (2025). https://github.com/huggingface/smolagents/blob/main/docs/source/en/conceptual_guides/intro_agents.md. Taken: control as a matter of degree. Licence: Apache-2.0.
4. OpenAI, Agents SDK documentation, multi-agent page (2026). https://github.com/openai/openai-agents-python/blob/main/docs/multi_agent.md. Taken: direction by code being more predictable. Licence: MIT.
5. Microsoft Learn, Agent Framework overview. https://learn.microsoft.com/en-us/agent-framework/overview/. Taken: writing a function when a function will do. Licence: unknown.
6. HumanLayer, "12-factor agents", factors 8 and 10 (2025). https://github.com/humanlayer/12-factor-agents. Taken: small focused agents, the step range and owning the loop. Licence: content CC BY-SA 4.0, code Apache-2.0.
7. Xia et al., "Agentless: Demystifying LLM-based Software Engineering Agents" (2024). https://arxiv.org/abs/2407.01489. Taken: the three-phase design, its results and costs, and the debugging remark. Licence: CC BY 4.0.
8. Kapoor et al., "AI Agents That Matter" (2024). https://arxiv.org/abs/2407.01502. Taken: the HumanEval figures, the baselines and reporting cost with accuracy. Licence: arXiv non-exclusive.
9. Yao et al., "tau-bench" (2024). https://arxiv.org/abs/2406.12045. Taken: pass^k and the retail figures. Licence: CC BY 4.0.
10. Gray, Yotam and Udrea, "Workflows vs Agents for Code Translation" (2025, NeurIPS workshop on Deep Learning for Code). https://arxiv.org/abs/2512.14762. Taken: the 42-function comparison and its figures. Licence: CC BY 4.0.
