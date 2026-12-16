# What are AI agents?

Assumes you write some Python and have called an LLM API once.

## The idea in a paragraph

Ask one question about any system built around a language model: who decides the next step? If nobody does, because the system makes one call and returns the answer, it is a plain call. If your code decides, because you wrote the order of steps in advance, it is a workflow. If the model decides, by choosing what to do next based on what it just saw, it is an agent.

A tool is code you expose so the model can request that it runs. The context is everything the model is shown on one turn: the task, its earlier actions and their results. An observation is the result of one action, added back into the context.

One task runs through this lesson. A customer asks for a refund on order 1042, a kettle bought for 64.00 and delivered 9 days ago. The invented policy: full refund within 21 days of delivery, half within 45. Three versions of the job:

1. Plain call. One prompt holds the message and the policy. The model writes a reply but cannot check the real order, so it may promise an amount it cannot verify.
2. Workflow. Your code looks up the order, computes the refund with a function, and writes the reply itself. No model is involved.
3. Agent. The model gets two tools, one to look up orders and one to compute refunds, plus the goal. It picks a tool, sees the result, and repeats until it decides it is done.

## How it works

### The loop

An agent is a loop with four moves.

1. The model reads the context.
2. It writes a final answer or a tool request.
3. Ordinary code runs the tool.
4. The result joins the context as an observation, and the loop repeats.

The model only writes text. Your program runs the tool, and a request for a tool that is not on the list cannot run: the code returns an error and the loop carries on. Finishing is also the model's choice, an action named `finish` that carries the answer. The loop ends on that action or on a stop rule such as a step cap.

ReAct is an approach to mixing thoughts and actions in one stream of model output (a thought is the model's written reasoning, an action is a tool request). A thought only adds to the context. An action touches the outside and brings back an observation.

Most model APIs return tool requests as structured fields (a tool name plus arguments), not as free text. The arguments may arrive as a JSON string, so your code still has to decode them.

### The parts

- Model. Makes each decision.
- Tools. Functions you wrote. What the agent can do is the list of tools you hand it, and nothing more.
- Memory. At minimum, the running context. The context window, the most text the model can read on one turn, is the main limit, and an outside store the agent can search is the usual fix. Memory is not learning: remembering is only text kept in the context or in an outside store, while learning would mean the model's own behaviour changes across runs.
- Planning. Splitting a goal into steps.

### Who decides, in the refund task

In the plain call, nobody does: one prompt in, one reply out. In the fixed workflow, your code chooses every step, and no model call is needed. In the agent, the model chooses the tool, the arguments and when to stop. The three versions differ in who makes each choice, and real systems mix them.

A model call per item inside code-controlled steps is still a workflow. A script that asks a model to summarise each email is one example. It becomes an agent only when the model chooses which tool to use or when to stop.

The word "workflow" is sometimes used for the business process an agent carries out. This lesson uses it more narrowly: a pipeline whose path is fixed in code.

## A small version in code

The code is in the `code/` folder. It uses only the standard library and needs no API key. A scripted fake model replays prepared decisions, so runs repeat exactly. It shows the loop, not any real model's quality.

There are three functions, one for each version of the refund task:

- `plain_call(model)` sends one prompt and returns the model's text.
- `fixed_workflow(order_id=1042)` takes no model. It looks up the order, calls `compute_refund(price, days_since_delivery)` and builds the reply itself.
- `agent_loop(model, max_steps=6, verbose=True)` lets the model choose. It returns a dict with `answer`, `stop` and `steps`.

`lookup_order` returns a record with `item`, `amount_paid` and `delivered_on` (a day count). Here is the loop body as the file has it:

```python
    messages = [{"role": "user", "content": TASK}]
    previous = None
    for step in range(1, max_steps + 1):
        move = model.next(messages)  # think: {"thought", "action", "args"}
        messages.append({"role": "assistant", "content": json.dumps(move)})
        if verbose:
            print(f"  step {step} think: {move['thought']}")
        if move["action"] == "finish":
            return {"answer": move["args"]["answer"], "stop": "finished", "steps": step}
        key = (move["action"], json.dumps(move["args"], sort_keys=True))
        if key == previous:  # same action, same arguments, twice in a row
            return {"answer": None, "stop": "repeat_guard", "steps": step}
        previous = key
        result = act(move["action"], move["args"])  # act
        if verbose:
            print(f"  step {step} act: {move['action']}({move['args']}) -> {result}")
        messages.append({"role": "tool", "content": json.dumps(result)})  # observe
    return {"answer": None, "stop": "step_cap", "steps": max_steps}
```

Two guards end a run with no answer. The step cap sets a ceiling on length (`step_cap`). Without it, a loop can run without end, and every extra step adds cost and grows the context. The repeat guard fires when the model asks for the same action with the same arguments twice in a row (`repeat_guard`). A second identical call returns the same result, so it adds nothing. The guard fires on the second identical request, so the run ends at step 2 in the demo. It compares only with the step just before, so a pattern such as A, B, A does not trigger it, and the step cap catches that case.

The `unittest` tests check that each guard fires. Running `python3 agent_loop.py` prints this:

```text
Task: Customer asks for a refund on order 1042. 
(the model here is a scripted fake)

Agent run:
  step 1 think: I need the order first.
  step 1 act: lookup_order({'order_id': 1042}) -> {'item': 'kettle', 'amount_paid': 64.0, 'delivered_on': 9}
  step 2 think: Now I can work out the refund.
  step 2 act: compute_refund({'price': 64.0, 'days_since_delivery': 9}) -> 64.0
  step 3 think: I have the amount.

Side by side
  plain_call     : I cannot see order 1042, so I cannot say.
  fixed_workflow : Refund 64.00 for kettle (order 1042).
  agent_loop     : Refund 64.00 for order 1042. (3 steps)

Failure 1: model repeats the same action
  step 1 think: Let me look again.
  step 1 act: lookup_order({'order_id': 1042}) -> {'item': 'kettle', 'amount_paid': 64.0, 'delivered_on': 9}
  step 2 think: Let me look again.
  result: {'answer': None, 'stop': 'repeat_guard', 'steps': 2}

Failure 2: model never finishes (a new order id each time)
  step 1 think: Check another.
  step 1 act: lookup_order({'order_id': 2000}) -> error: no order 2000
  step 2 think: Check another.
  step 2 act: lookup_order({'order_id': 2001}) -> error: no order 2001
  step 3 think: Check another.
  step 3 act: lookup_order({'order_id': 2002}) -> error: no order 2002
  step 4 think: Check another.
  step 4 act: lookup_order({'order_id': 2003}) -> error: no order 2003
  result: {'answer': None, 'stop': 'step_cap', 'steps': 4}
```

In the first failure the repeat guard stops the run at step 2. In the second the cap stops it at step 4.

## Where it goes wrong

- Loops. Models can repeat earlier actions without breaking out, which is why the demo has two guards.
- One bad observation can derail the rest. Empty or unhelpful tool results often contribute to failures in agent runs.
- Errors and cost add up. Errors can compound as the context grows and drifts. An agent can trade speed and cost for better results when the task needs adaptive decisions.
- Fragile parsing and weak planning. Agent code often breaks on badly formatted model text, and models tend to struggle with adjusting plans over long tasks.
- Badly designed tools. Unclear or overlapping tools confuse the model.
- Risky actions. Guardrails are checks that block or flag unsafe inputs and actions. Best practice is to include a human check for critical decisions. Irreversible actions such as payments typically require manual approval.

### When not to use an agent

If you can write down the steps and they repeat, write the workflow. The refund task is three known steps, so a workflow runs it cheaply and the same way each time. A workflow is typically easier to rerun and to debug than an agent. An agent adds cost, delay and variation to a job with no decision in it.

An agent makes sense when the path cannot be listed in advance: unknown step counts, exceptions needing judgement, or long unstructured input, such as split shipments and disputed charges.

## Check yourself

1. A script asks a model to summarise each email and posts the summaries to a channel. Agent or workflow? What would make it an agent?
2. After each tool call in the loop, what is added to the model's context, and what ends the loop?
3. Name two things that can go wrong in a loop that has no step cap.
4. Of the three refund versions, which lets the model choose tools and when to stop, and which uses no model at all?
5. Which guard ends a repeated identical lookup, and after how many steps?
6. Give a task where a fixed workflow beats an agent, and why.
7. Why can an agent do only what its tool list allows?
8. Why is "the chatbot remembers my name" not the same as "the chatbot learns"?

<details>
<summary>Answers</summary>

1. Workflow: your code fixes the path. It becomes an agent only if the model chooses tools and when to stop.
2. The tool result, as an observation. A final answer or a stop rule ends it.
3. It can run forever, repeat a call, or spend money with no progress.
4. The agent chooses tools and when to stop. The fixed workflow uses no model.
5. The repeat guard, which fires on the same action with the same arguments twice in a row. In the demo it stops the run at step 2.
6. The refund task: the steps are known and repeat, so a workflow is cheaper, steadier and easier to test.
7. A model only writes text. A tool is the only way its decisions change anything, so the tools you hand over set the limit.
8. Remembering is storing text in the context or an outside store. Learning would mean the model itself changed.

</details>

