# Stage 5: Agent frameworks and harness

The frameworks to build with, and the harness that keeps an agent on track.

Each topic below gets a lesson. A lesson is linked here once it is written and approved.

## Frameworks

| Topic | Lesson |
|---|---|
| LangChain | Planned |
| LangGraph | Planned |
| CrewAI | Planned |
| LlamaIndex | Planned |
| Google ADK | Planned |
| OpenAI Agents SDK | Planned |
| Claude Agent SDK | Planned |
| Pydantic AI | Planned |
| Mastra | Planned |

## Automation

| Topic | Lesson |
|---|---|
| n8n | Planned |
| Event-Based Triggers | Planned |

## Harness

| Topic | Lesson |
|---|---|
| Agent Loop | Planned |
| Context & State Management | Planned |
| Tool Permissions & Sandbox | Planned |
| Hooks & Guardrails | Planned |
| Subagents | Planned |
| Instruction Files (AGENTS.md) | Planned |
| Checkpoints & Retries | Planned |

## A project to build

**Support triage agent with a guarded loop.** Build a small agent that reads a folder of sample support tickets and files each one as bug, billing or question, using one framework of your choice. Write the loop so each step is saved as a checkpoint and a failed tool call is retried twice before it is logged. Add a hook or permission check that blocks any tool call outside the tickets folder, and put the rules the agent must follow in an AGENTS.md file. Finish by splitting the work into a main agent and one subagent that only drafts replies.

[Back to all stages](../../README.md)
