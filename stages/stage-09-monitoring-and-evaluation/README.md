# Stage 9: Monitoring and evaluation

Measure whether the agent works, then watch it in production.

Each topic below gets a lesson. A lesson is linked here once it is written and approved.

## Evaluate

| Topic | Lesson |
|---|---|
| Eval Datasets & Metrics | Planned |
| Trajectory Evals | Planned |
| LLM-as-Judge | Planned |
| Error Analysis | Planned |
| Human-in-the-Loop Feedback | Planned |

## Observe

| Topic | Lesson |
|---|---|
| Logging / Tracing | Planned |
| LangSmith | Planned |
| Langfuse | Planned |
| OpenTelemetry | Planned |
| Cost & Latency Tracking | Planned |

## A project to build

**Trace, label and gate a small agent.** Take a small agent with two or three tools and log every run to Langfuse or Phoenix, with token cost and latency on each trace. Run it on thirty varied questions, read the traces, and write down in plain words what went wrong in each failed run. Group those notes into four or five failure types and turn the most common type into a test set of ten cases with a judge or a code check. Add a script that fails if the pass rate drops or the average cost per run rises above a limit you set.

[Back to all stages](../../README.md)
