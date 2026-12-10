# Stage 2: Basics of AI agents

What an agent is, how it plans, and how agents talk to tools and to each other.

## Core Ideas

| Topic | Watch | Read | Build |
|---|---|---|---|
| What are AI Agents? | [AI Agents, Clearly Explained](https://www.youtube.com/watch?v=FwOTs4UxQS4) · Jeff Su · 5.9M views · 10:09 | [Agents in Artificial Intelligence](https://www.geeksforgeeks.org/artificial-intelligence/agents-artificial-intelligence/) · GeeksforGeeks | [ai-agents-for-beginners](https://github.com/microsoft/ai-agents-for-beginners) |
| Workflows vs Agents | [Building more effective AI agents](https://www.youtube.com/watch?v=uhJJgc-0iTQ) · Anthropic · 109k views · 18:58 | [Building effective agents](https://www.anthropic.com/research/building-effective-agents) · Anthropic Engineering | [claude-cookbooks: patterns/agents](https://github.com/anthropics/claude-cookbooks/tree/main/patterns/agents) |
| Autonomous vs Semi-Autonomous Agents | [4 Types of AI Agent Loops: From Human-Led to Autonomous](https://www.youtube.com/watch?v=4LINhsEZEDI) · IBM Technology · 91k views · 9:08 | [Human-in-the-loop](https://docs.langchain.com/oss/python/langgraph/interrupts) · LangGraph Docs | [OpenAI Agents SDK: human-in-the-loop example](https://github.com/openai/openai-agents-python/blob/main/examples/agent_patterns/human_in_the_loop.py) |
| Agent Architectures (ReAct, Plan-and-Execute) | [AI Agent Design Patterns: ReAct, CodeAct & More \| Stanford CS329Z Lecture 6](https://www.youtube.com/watch?v=JC_pLC5EX_w) · Stanford Online · 61k views · 1:16:51 | [ReAct Prompting](https://www.promptingguide.ai/techniques/react) · Prompt Engineering Guide | [smolagents](https://github.com/huggingface/smolagents) |

## Planning & Teamwork

| Topic | Watch | Read | Build |
|---|---|---|---|
| Goal Decomposition | [What Is the AI Agent Planning Design Pattern?](https://www.youtube.com/watch?v=kPfJ2BrBCMY) · Microsoft Developer · 16k views · 5:29 | [LLM Powered Autonomous Agents (Planning section)](https://lilianweng.github.io/posts/2023-06-23-agent/) · Lilian Weng | [babyagi](https://github.com/yoheinakajima/babyagi) |
| Task Planning Algorithms | [CMU AI Agents 2026: 5. Planning, Task Decomposition, and Multi-Agent Coordination](https://www.youtube.com/watch?v=S8v-dR4s29M) · Graham Neubig · 14k views · 1:15:14 | [Plan-and-Execute Agents](https://www.langchain.com/blog/planning-agents) · LangChain Blog | [gpt-researcher](https://github.com/assafelovic/gpt-researcher) |
| Multi-Agent Collaboration | [Multi Agent Systems Explained: How AI Agents & LLMs Work Together](https://www.youtube.com/watch?v=sWH0T4Zez6I) · IBM Technology · 126k views · 7:57 | [How we built our multi-agent research system](https://www.anthropic.com/research/multi-agent-research-system) · Anthropic Engineering | [crewAI](https://github.com/crewAIInc/crewAI) |
| Self-Reflection Loops | [Reflection Agents](https://www.youtube.com/watch?v=v5ymBTXNqtk) · LangChain · 40k views · 21:11 | [Workflows and agents](https://docs.langchain.com/oss/python/langgraph/workflows-agents) · LangChain Docs | [evaluator_optimizer notebook (Anthropic Cookbook)](https://github.com/anthropics/claude-cookbooks/blob/main/patterns/agents/evaluator_optimizer.ipynb) |

## Protocols

| Topic | Watch | Read | Build |
|---|---|---|---|
| MCP | [MCP Servers Explained & Built](https://www.youtube.com/watch?v=He8tUwLzLnU) · Tech With Tim · 157k views · 30:14 | [What is the Model Context Protocol (MCP)?](https://modelcontextprotocol.io/docs/getting-started/intro) · modelcontextprotocol.io | [mcp-for-beginners](https://github.com/microsoft/mcp-for-beginners) |
| A2A | [Introduction to Agent2Agent (A2A) Protocol](https://www.youtube.com/watch?v=Fbr_Solax1w) · Google Cloud Tech · 102k views · 8:00 | [Agent2Agent (A2A) Protocol](https://a2a-protocol.org/latest/) · a2a-protocol.org | [a2a-samples](https://github.com/a2aproject/a2a-samples) |
| Agent Skills | [Claude Agent Skills Explained](https://www.youtube.com/watch?v=fOxC44g8vig) · Anthropic · 266k views · 3:15 | [Agent Skills](https://agentskills.io) · agentskills.io | [skills](https://github.com/anthropics/skills) |

## After the basics

Free next steps, one level deeper than the tables above.

- [AI Agents Course](https://huggingface.co/learn/agents-course/unit0/introduction) · Hugging Face. Free units that go from agent basics to three frameworks and observability.

## A project to build

**Study planner with a confirm step.** Build an agent that takes a goal such as passing an exam in two weeks and first writes a numbered plan. It then works through the plan in a think, act, observe loop with two tools: one that lists note files and one that searches them. After each step it compares its draft with the plan and revises once if something is missing. Before writing the final schedule to disk it asks you to confirm, and one of the two tools can also be exposed through a small MCP server.

[Back to all stages](../../README.md)
