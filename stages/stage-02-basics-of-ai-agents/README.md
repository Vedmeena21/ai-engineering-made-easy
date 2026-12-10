# Stage 2: Basics of AI agents

What an agent is, how it plans, and how agents talk to tools and to each other.

Each topic below gets a lesson. A lesson is linked here once it is written and approved.

## Core Ideas

| Topic | Lesson |
|---|---|
| What are AI Agents? | [Read the lesson](lessons/what-are-ai-agents/README.md) |
| Workflows vs Agents | Planned |
| Autonomous vs Semi-Autonomous Agents | Planned |
| Agent Architectures (ReAct, Plan-and-Execute) | Planned |

## Planning & Teamwork

| Topic | Lesson |
|---|---|
| Goal Decomposition | [Read the lesson](lessons/goal-decomposition/README.md) |
| Task Planning Algorithms | Planned |
| Multi-Agent Collaboration | Planned |
| Self-Reflection Loops | [Read the lesson](lessons/self-reflection-loops/README.md) |

## Protocols

| Topic | Lesson |
|---|---|
| MCP | [Read the lesson](lessons/mcp/README.md) |
| A2A | Planned |
| Agent Skills | Planned |

## A project to build

**Study planner with a confirm step.** Build an agent that takes a goal such as passing an exam in two weeks and first writes a numbered plan. It then works through the plan in a think, act, observe loop with two tools: one that lists note files and one that searches them. After each step it compares its draft with the plan and revises once if something is missing. Before writing the final schedule to disk it asks you to confirm, and one of the two tools can also be exposed through a small MCP server.

[Back to all stages](../../README.md)
