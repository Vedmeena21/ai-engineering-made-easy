# Stage 9: Monitoring and evaluation

Measure whether the agent works, then watch it in production.

## Evaluate

| Topic | Watch | Read | Build |
|---|---|---|---|
| Eval Datasets & Metrics | [How to Systematically Setup LLM Evals (Metrics, Unit Tests, LLM-as-a-Judge)](https://www.youtube.com/watch?v=a3SMraZWNNs) · Dave Ebbelaar · 145k views · 55:02 | [Your AI Product Needs Evals](https://hamel.dev/blog/posts/evals/) · Hamel Husain | [DeepEval](https://github.com/confident-ai/deepeval) |
| Trajectory Evals | [How to evaluate agent trajectories with AgentEvals](https://www.youtube.com/watch?v=FCKjETgr54U) · LangChain · 8.8k views · 11:53 | [Trajectory evaluations (LangSmith docs)](https://docs.langchain.com/langsmith/trajectory-evals) · LangChain | [AgentEvals](https://github.com/langchain-ai/agentevals) |
| LLM-as-Judge | [LLM as a Judge: Scaling AI Evaluation Strategies](https://www.youtube.com/watch?v=trfUBIDeI1Y) · IBM Technology · 69k views · 6:09 | [Using LLM-as-a-Judge For Evaluation: A Complete Guide](https://hamel.dev/blog/posts/llm-judge/) · Hamel Husain | [OpenEvals](https://github.com/langchain-ai/openevals) |
| Error Analysis | [Error Analysis: The Highest ROI Technique In AI Engineering](https://www.youtube.com/watch?v=e2i6JbU2R-s) · Hamel Husain · 10k views · 12:08 | [A Field Guide to Rapidly Improving AI Products](https://hamel.dev/blog/posts/field-guide/) · Hamel Husain | [Error analysis for LLM applications (Langfuse cookbook)](https://github.com/langfuse/langfuse-docs/blob/main/cookbook/error-analysis-llm-applications.ipynb) |
| Human-in-the-Loop Feedback | [What is Human In The Loop with AI? How HITL Shapes AI Systems](https://www.youtube.com/watch?v=9iS-YYLIXiw) · IBM Technology · 54k views · 10:44 | [Interrupts (human-in-the-loop) - LangGraph docs](https://docs.langchain.com/oss/python/langgraph/interrupts) · LangChain | — |

## Observe

| Topic | Watch | Read | Build |
|---|---|---|---|
| Logging / Tracing | [Langfuse Intro - Observability & Tracing Deep Dive](https://www.youtube.com/watch?v=pTneXS_m1rk) · Langfuse · 25k views · 11:13 | [LLM Observability & Application Tracing](https://langfuse.com/docs/observability/overview) · Langfuse | [Langfuse examples](https://github.com/langfuse/langfuse-examples) |
| LangSmith | [LangSmith explained in 5 minutes](https://www.youtube.com/watch?v=KPcEhLoh-Wc) · LangChain · 218k views · 5:33 | [LangSmith Observability quickstart](https://docs.langchain.com/langsmith/observability-quickstart) · LangChain | [langsmith-python](https://github.com/langchain-ai/langsmith-python) |
| Langfuse | [10 min Walkthrough of Langfuse - Open Source LLM Observability, Evaluation, and Prompt Management](https://www.youtube.com/watch?v=2E8iTvGo9Hs) · Langfuse · 74k views · 10:10 | [Langfuse documentation](https://langfuse.com/docs) · Langfuse | [Langfuse](https://github.com/langfuse/langfuse) |
| OpenTelemetry | [What is OTel? \| OTel for Beginners - The JavaScript Journey](https://www.youtube.com/watch?v=iEEIabOha8U) · OpenTelemetry · 94k views · 9:11 | [Observability primer](https://opentelemetry.io/docs/concepts/observability-primer/) · OpenTelemetry | [OpenLLMetry](https://github.com/traceloop/openllmetry) |
| Cost & Latency Tracking | — | [Token and cost tracking](https://langfuse.com/docs/observability/features/token-and-cost-tracking) · Langfuse | [LiteLLM](https://github.com/BerriAI/litellm) |

## After the basics

Free next steps, one level deeper than the tables above.

- [Inspect](https://inspect.aisi.org.uk/) · UK AI Security Institute. An eval framework with datasets, solvers and scorers, including agent evals.
- [promptfoo introduction](https://www.promptfoo.dev/docs/intro/) · promptfoo. A config-file test runner for prompts and models, useful for regression checks in CI.
- [Develop tests](https://platform.claude.com/docs/en/test-and-evaluate/develop-tests) · Anthropic. Defining success criteria and grading methods: code, human or LLM.

## A project to build

**Trace, label and gate a small agent.** Take a small agent with two or three tools and log every run to Langfuse or Phoenix, with token cost and latency on each trace. Run it on thirty varied questions, read the traces, and write down in plain words what went wrong in each failed run. Group those notes into four or five failure types and turn the most common type into a test set of ten cases with a judge or a code check. Add a script that fails if the pass rate drops or the average cost per run rises above a limit you set.

[Back to all stages](../../README.md)
