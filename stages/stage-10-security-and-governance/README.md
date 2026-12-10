# Stage 10: Security and governance

Keep the agent from being tricked, leaking data or doing too much.

## Protect

| Topic | Watch | Read | Build |
|---|---|---|---|
| Prompt Injection Protection | [Ultimate Guide to Prompt Injection: Step by Step Tutorial](https://www.youtube.com/watch?v=oI4Ud6Jk3IM) · Aikido Security · 21k views · 18:50 | [LLM01: Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) · OWASP GenAI Security Project | [NeMo Guardrails](https://github.com/NVIDIA-NeMo/Guardrails) |
| API Key Management | [Secrets Management: Secure Credentials & Avoid Data Leaks](https://www.youtube.com/watch?v=BqekRTA6VCs) · IBM Technology · 19k views · 9:40 | [Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) · OWASP | [Gitleaks](https://github.com/gitleaks/gitleaks) |
| User Authentication | [7 Authentication Concepts Every Developer Should Know](https://www.youtube.com/watch?v=iX8g4LqF8p8) · Hayk Simonyan · 944k views · 21:09 | [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) · OWASP | [Full Stack FastAPI Template](https://github.com/fastapi/full-stack-fastapi-template) |
| RBAC | [Role-based access control (RBAC) vs. Attribute-based access control (ABAC)](https://www.youtube.com/watch?v=rvZ35YW4t5k) · IBM Technology · 189k views · 7:39 | [Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) · OWASP | [Casbin](https://github.com/apache/casbin) |

## Control

| Topic | Watch | Read | Build |
|---|---|---|---|
| Least-Privilege Tools | [Securing AI Agents with Zero Trust](https://www.youtube.com/watch?v=d8d9EZHU7fw) · IBM Technology · 230k views · 13:33 | [LLM06: Excessive Agency](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/) · OWASP GenAI Security Project | [mcp-scan](https://github.com/snyk/agent-scan) |
| Output Filtering | [Guardrails with LangChain: A Complete Crash Course for Building Safe AI Agents](https://www.youtube.com/watch?v=ruiLq0OzjkI) · Krish Naik · 81k views · 38:15 | [LLM05: Improper Output Handling](https://genai.owasp.org/llmrisk/llm052025-improper-output-handling/) · OWASP GenAI Security Project | [Guardrails AI](https://github.com/guardrails-ai/guardrails) |
| Sandboxing | [Running AI Agents in Secure Sandboxes with E2B & Docker MCP](https://www.youtube.com/watch?v=csT16BaTHwY) · Docker · 11k views · 25:27 | [Making Claude Code more secure and autonomous with sandboxing](https://www.anthropic.com/research/claude-code-sandboxing) · Anthropic Engineering | [E2B](https://github.com/e2b-dev/E2B) |
| Red Team Testing | [AI Red Teaming 101 - Full Course (Episodes 1-10)](https://www.youtube.com/watch?v=DwFVhFdD2fs) · Microsoft Developer · 52k views · 1:17:26 | [GenAI Red Teaming Guide](https://genai.owasp.org/resource/genai-red-teaming-guide/) · OWASP GenAI Security Project | [PyRIT](https://github.com/microsoft/PyRIT) |
| Data Privacy | [Build Private Agentic AI Flows with LLMs for Data Privacy](https://www.youtube.com/watch?v=-Tz_FWVYgnM) · IBM Technology · 29k views · 7:04 | [LLM02: Sensitive Information Disclosure](https://genai.owasp.org/llmrisk/llm022025-sensitive-information-disclosure/) · OWASP GenAI Security Project | [Presidio](https://github.com/data-privacy-stack/presidio) |

## After the basics

Free next steps, one level deeper than the tables above.

- [OWASP Top 10 for Agentic Applications for 2026](https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/) · OWASP GenAI Security Project. A risk list written for agents that use tools.
- [OWASP Top 10 for LLM Applications 2025](https://genai.owasp.org/llm-top-10/) · OWASP GenAI Security Project. The full list; the table above links only some entries.
- [The lethal trifecta for AI agents](https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/) · Simon Willison. A short rule: private data, untrusted content and outside communication together mean a leak risk.
- [garak](https://github.com/NVIDIA/garak) · NVIDIA. A probe-based scanner you run against a model; a next step after PyRIT.

## A project to build

**Break and then lock down a tool-using assistant.** Build a small assistant that reads email-like text files and can call a file tool and a web-fetch tool. Plant instructions inside one of the files and see whether the assistant follows them, then write ten more attack cases and keep them as a repeatable test run. Fix what fails by giving each tool the smallest permission, running the tool code in a container, scanning outputs for secrets and personal data, and keeping keys in environment variables only. Finish with a one-page list of which risks from the OWASP LLM list you covered and which remain open.

[Back to all stages](../../README.md)
