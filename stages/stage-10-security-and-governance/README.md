# Stage 10: Security and governance

Keep the agent from being tricked, leaking data or doing too much.

Each topic below gets a lesson. A lesson is linked here once it is written and approved.

## Protect

| Topic | Lesson |
|---|---|
| Prompt Injection Protection | Planned |
| API Key Management | Planned |
| User Authentication | Planned |
| RBAC | Planned |

## Control

| Topic | Lesson |
|---|---|
| Least-Privilege Tools | Planned |
| Output Filtering | Planned |
| Sandboxing | Planned |
| Red Team Testing | Planned |
| Data Privacy | Planned |

## A project to build

**Break and then lock down a tool-using assistant.** Build a small assistant that reads email-like text files and can call a file tool and a web-fetch tool. Plant instructions inside one of the files and see whether the assistant follows them, then write ten more attack cases and keep them as a repeatable test run. Fix what fails by giving each tool the smallest permission, running the tool code in a container, scanning outputs for secrets and personal data, and keeping keys in environment variables only. Finish with a one-page list of which risks from the OWASP LLM list you covered and which remain open.

[Back to all stages](../../README.md)
