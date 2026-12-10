# Stage 10: Security and governance

Keep the agent from being tricked, leaking data or doing too much.

A topic with a lesson has a link beside it.

## Protect

| Topic | Lesson |
|---|---|
| Prompt Injection Protection | — |
| API Key Management | — |
| User Authentication | — |
| RBAC | — |

## Control

| Topic | Lesson |
|---|---|
| Least-Privilege Tools | — |
| Output Filtering | — |
| Sandboxing | — |
| Red Team Testing | — |
| Data Privacy | — |

## A project to build

**Break and then lock down a tool-using assistant.** Build a small assistant that reads email-like text files and can call a file tool and a web-fetch tool. Plant instructions inside one of the files and see whether the assistant follows them, then write ten more attack cases and keep them as a repeatable test run. Fix what fails by giving each tool the smallest permission, running the tool code in a container, scanning outputs for secrets and personal data, and keeping keys in environment variables only. Finish with a one-page list of which risks from the OWASP LLM list you covered and which remain open.

[Back to all stages](../../README.md)
