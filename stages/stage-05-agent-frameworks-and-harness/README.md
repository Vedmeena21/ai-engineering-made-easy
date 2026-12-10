# Stage 5: Agent frameworks and harness

The frameworks to build with, and the harness that keeps an agent on track.

A topic with a lesson has a link beside it.

## Frameworks

| Topic | Lesson |
|---|---|
| LangChain | — |
| LangGraph | — |
| CrewAI | — |
| LlamaIndex | — |
| Google ADK | — |
| OpenAI Agents SDK | — |
| Claude Agent SDK | — |
| Pydantic AI | — |
| Mastra | — |

## Automation

| Topic | Lesson |
|---|---|
| n8n | — |
| Event-Based Triggers | — |

## Harness

| Topic | Lesson |
|---|---|
| Agent Loop | — |
| Context & State Management | — |
| Tool Permissions & Sandbox | — |
| Hooks & Guardrails | — |
| Subagents | — |
| Instruction Files (AGENTS.md) | — |
| Checkpoints & Retries | — |

## A project to build

**Support triage agent with a guarded loop.** Build a small agent that reads a folder of sample support tickets and files each one as bug, billing or question, using one framework of your choice. Write the loop so each step is saved as a checkpoint and a failed tool call is retried twice before it is logged. Add a hook or permission check that blocks any tool call outside the tickets folder, and put the rules the agent must follow in an AGENTS.md file. Finish by splitting the work into a main agent and one subagent that only drafts replies.

[Back to all stages](../../README.md)
