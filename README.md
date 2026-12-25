# AI Engineering made Easy

![AI Engineering made Easy: lessons on AI engineering](assets/banner.png)

Original lessons on AI engineering. Each one explains a single idea in plain words, shows it in small code that is run and tested (the TypeScript code is not covered by tests), and points out where it goes wrong. The text and the code are written fresh for this repo, not copied from any source studied along the way.

<!--stats-->40 lessons published. Last checked: December 2026.<!--/stats-->

![Start here: foundations, LLM APIs, AI agents, knowledge and RAG](assets/lessons.png)

## Read the lessons

**Programming and prompting:** [Prompt Engineering](stages/stage-01-programming-and-prompting/lessons/prompt-engineering/README.md) · [Context Engineering](stages/stage-01-programming-and-prompting/lessons/context-engineering/README.md) · [System Prompt Design](stages/stage-01-programming-and-prompting/lessons/system-prompt-design/README.md) · [Structured Output](stages/stage-01-programming-and-prompting/lessons/structured-output/README.md) · [Self-Critique & Retry Loops](stages/stage-01-programming-and-prompting/lessons/self-critique-retry/README.md)

**Programming languages:** [Python](stages/stage-01-programming-and-prompting/lessons/python/README.md), [TypeScript](stages/stage-01-programming-and-prompting/lessons/typescript/README.md), [Shell and Bash](stages/stage-01-programming-and-prompting/lessons/shell-bash/README.md), [SQL](stages/stage-01-programming-and-prompting/lessons/sql/README.md)

**Scripting and automation:** [API Requests](stages/stage-01-programming-and-prompting/lessons/api-requests/README.md) · [Async Programming](stages/stage-01-programming-and-prompting/lessons/async-programming/README.md) · [File Handling](stages/stage-01-programming-and-prompting/lessons/file-handling/README.md)

**Basics of AI agents:** [What are AI Agents?](stages/stage-02-basics-of-ai-agents/lessons/what-are-ai-agents/README.md) · [Workflows vs Agents](stages/stage-02-basics-of-ai-agents/lessons/workflows-vs-agents/README.md) · [Goal Decomposition](stages/stage-02-basics-of-ai-agents/lessons/goal-decomposition/README.md) · [Self-Reflection Loops](stages/stage-02-basics-of-ai-agents/lessons/self-reflection-loops/README.md) · [MCP](stages/stage-02-basics-of-ai-agents/lessons/mcp/README.md) · [A2A](stages/stage-02-basics-of-ai-agents/lessons/a2a/README.md)

**LLMs and APIs:** [Authentication](stages/stage-03-llms-and-apis/lessons/authentication/README.md) · [Rate Limiting](stages/stage-03-llms-and-apis/lessons/rate-limiting/README.md) · [Tool Calling](stages/stage-03-llms-and-apis/lessons/tool-calling/README.md) · [Structured Outputs](stages/stage-03-llms-and-apis/lessons/structured-outputs/README.md) · [Streaming](stages/stage-03-llms-and-apis/lessons/streaming/README.md) · [Prompt Caching](stages/stage-03-llms-and-apis/lessons/prompt-caching/README.md) · [Open Source Models](stages/stage-03-llms-and-apis/lessons/open-source-models/README.md) · [Reasoning Models](stages/stage-03-llms-and-apis/lessons/reasoning-models/README.md) · [Claude](stages/stage-03-llms-and-apis/lessons/claude/README.md) · [OpenAI (GPT)](stages/stage-03-llms-and-apis/lessons/openai-gpt/README.md) · [Gemini](stages/stage-03-llms-and-apis/lessons/gemini/README.md)

**Tool use and integration:** [Tool Design and Schemas](stages/stage-04-tool-use-and-integration/lessons/tool-design/README.md) · [Code Execution (Sandboxed)](stages/stage-04-tool-use-and-integration/lessons/code-execution/README.md)

**Knowledge and RAG:** [RAG](stages/stage-07-knowledge-and-rag/lessons/rag/README.md) · [Embedding Models](stages/stage-07-knowledge-and-rag/lessons/embedding-models/README.md) · [Document Loaders](stages/stage-07-knowledge-and-rag/lessons/document-loaders/README.md) · [Text Splitters](stages/stage-07-knowledge-and-rag/lessons/text-splitters-chunking/README.md) · [Query Refinement](stages/stage-07-knowledge-and-rag/lessons/query-refinement/README.md) · [Hybrid Search](stages/stage-07-knowledge-and-rag/lessons/hybrid-search/README.md) · [Reranking](stages/stage-07-knowledge-and-rag/lessons/reranking/README.md) · [Agentic RAG](stages/stage-07-knowledge-and-rag/lessons/agentic-rag/README.md) · [GraphRAG](stages/stage-07-knowledge-and-rag/lessons/graphrag/README.md)

Each stage page lists its topics, with a link beside every topic that has a lesson. Want a finished, runnable example instead of a lesson? See [projects/](projects/README.md).

## Start here

- New to AI engineering: begin with the Core column of the [roadmap](#roadmap) and leave the rest for later.
- Already write Python: start with AI agents, then jump to the area you need.
- Want to put something online: stages 8, 9 and 10 cover shipping, watching and securing it.
- Found a mistake or want a topic added: see [CONTRIBUTING.md](CONTRIBUTING.md).

## Pick by goal

A goal, and the groups to go through for it. Every link goes to a group in the stage pages.

| I want to | Go to |
|---|---|
| Build my first agent | [Core Ideas](stages/stage-02-basics-of-ai-agents/README.md#core-ideas) · [Models](stages/stage-03-llms-and-apis/README.md#models) · [Tools](stages/stage-04-tool-use-and-integration/README.md#tools) · [Frameworks](stages/stage-05-agent-frameworks-and-harness/README.md#frameworks) |
| Connect an agent to tools and services | [Protocols](stages/stage-02-basics-of-ai-agents/README.md#protocols) · [Tools](stages/stage-04-tool-use-and-integration/README.md#tools) · [Run & Browse](stages/stage-04-tool-use-and-integration/README.md#run--browse) · [API Skills](stages/stage-03-llms-and-apis/README.md#api-skills) |
| Let an agent answer from my own documents | [RAG Basics](stages/stage-07-knowledge-and-rag/README.md#rag-basics) · [Better Retrieval](stages/stage-07-knowledge-and-rag/README.md#better-retrieval) · [Vector Stores](stages/stage-06-memory-management/README.md#vector-stores) |
| Give an agent memory | [Memory Types](stages/stage-06-memory-management/README.md#memory-types) · [Vector Stores](stages/stage-06-memory-management/README.md#vector-stores) · [Harness](stages/stage-05-agent-frameworks-and-harness/README.md#harness) |
| Keep an agent on track | [Harness](stages/stage-05-agent-frameworks-and-harness/README.md#harness) · [Planning & Teamwork](stages/stage-02-basics-of-ai-agents/README.md#planning--teamwork) |
| Put an agent online | [Serve](stages/stage-08-deployment/README.md#serve) · [Package & Ship](stages/stage-08-deployment/README.md#package--ship) |
| Check that an agent works | [Evaluate](stages/stage-09-monitoring-and-evaluation/README.md#evaluate) · [Observe](stages/stage-09-monitoring-and-evaluation/README.md#observe) |
| Keep an agent safe | [Protect](stages/stage-10-security-and-governance/README.md#protect) · [Control](stages/stage-10-security-and-governance/README.md#control) · [Harness](stages/stage-05-agent-frameworks-and-harness/README.md#harness) |

## Roadmap

A reference for anyone starting out in AI engineering, not a syllabus to finish. It changes as new things appear and as lessons are added. A topic here is a plan until it has a lesson linked above.

- **Core:** learn these first.
- **Good to have:** pick them up when a project needs them.
- **Optional:** specific tools and narrower topics. Skipping them is fine.

| Area | Core | Good to have | Optional |
|---|---|---|---|
| [Programming and prompting](stages/stage-01-programming-and-prompting/README.md) | Python, SQL, Shell / Bash, API Requests, Async Programming, Prompt Engineering, Context Engineering, Structured Output, System Prompt Design | File Handling, Self-Critique & Retry Loops | TypeScript |
| [Basics of AI agents](stages/stage-02-basics-of-ai-agents/README.md) | What are AI Agents?, Workflows vs Agents, Agent Architectures (ReAct, Plan-and-Execute), MCP | Autonomous vs Semi-Autonomous, Goal Decomposition, Self-Reflection Loops, Agent Skills | Task Planning Algorithms, Multi-Agent Collaboration, A2A |
| [LLMs and APIs](stages/stage-03-llms-and-apis/README.md) | Authentication, Rate Limiting, Tool Calling, Structured Outputs, Streaming, one hosted model (GPT, Claude or Gemini) | Prompt Caching, Reasoning Models | The other hosted models, Open Source (Llama, DeepSeek, Qwen) |
| [Tool use and integration](stages/stage-04-tool-use-and-integration/README.md) | Tool Design & Schemas, External API Calling, Search & Retrieval | MCP Servers, Code Execution (Sandboxed), File Reader / Writer | Computer Use, Web Browsing |
| [Agent frameworks and harness](stages/stage-05-agent-frameworks-and-harness/README.md) | Agent Loop, Context & State Management, Tool Permissions & Sandbox, Hooks & Guardrails | Subagents, Instruction Files (AGENTS.md), Checkpoints & Retries, one framework | The other frameworks, n8n, Event-Based Triggers |
| [Memory management](stages/stage-06-memory-management/README.md) | Short-Term (Sessions & State), Context Compression | Long-Term, one vector store (Pinecone, Qdrant, Chroma or pgvector) | Episodic, the other vector stores |
| [Knowledge and RAG](stages/stage-07-knowledge-and-rag/README.md) | RAG, Embedding Models, Text Splitters (Chunking), Hybrid Search, Reranking | Document Loaders, Query Refinement, Agentic RAG | GraphRAG |
| [Deployment](stages/stage-08-deployment/README.md) | API Deployment, Docker, FastAPI / Streamlit / Gradio | CI / CD, Serverless (Cloud Run) | Kubernetes, Agent Hosting (Modal, Replit) |
| [Monitoring and evaluation](stages/stage-09-monitoring-and-evaluation/README.md) | Eval Datasets & Metrics, Error Analysis, Logging / Tracing, Cost & Latency Tracking | LLM-as-Judge, Trajectory Evals, Human-in-the-Loop Feedback | LangSmith, Langfuse, OpenTelemetry |
| [Security and governance](stages/stage-10-security-and-governance/README.md) | Prompt Injection Protection, API Key Management, Least-Privilege Tools, Sandboxing | Output Filtering, User Authentication, Data Privacy | RBAC, Red Team Testing |

## How lessons are written

A lesson starts with studying many sources on one topic: official documentation, papers, articles, lectures and videos. The understanding that comes out of them is written down first, organised by concept. The lesson is then written from that understanding alone, with new examples and new code that is run before the lesson is published. Nothing is copied from a source, and no lesson names or links to a source. Where a number is useful, the lesson measures it with its own code and reports what that run found. Each lesson is checked before it is published.

This is an independent project. It is not affiliated with any other course or repository, or with the companies and creators whose work is studied for the lessons.

## License

[MIT](LICENSE)
