# Stage 9: Monitoring and evaluation

Measure whether the agent works, then watch it in production.

A topic with a lesson has a link beside it.

## Evaluate

| Topic | Lesson |
|---|---|
| Eval Datasets & Metrics | — |
| Trajectory Evals | — |
| LLM-as-Judge | — |
| Error Analysis | — |
| Human-in-the-Loop Feedback | — |

## Observe

| Topic | Lesson |
|---|---|
| Logging / Tracing | — |
| LangSmith | — |
| Langfuse | — |
| OpenTelemetry | — |
| Cost & Latency Tracking | — |

## A project to build

**Trace, label and gate a small agent.** Take a small agent with two or three tools and log every run to Langfuse or Phoenix, with token cost and latency on each trace. Run it on thirty varied questions, read the traces, and write down in plain words what went wrong in each failed run. Group those notes into four or five failure types and turn the most common type into a test set of ten cases with a judge or a code check. Add a script that fails if the pass rate drops or the average cost per run rises above a limit you set.

[Back to all stages](../../README.md)
