# Stage 1: Programming and prompting

The code and the prompts every later stage builds on.

Each topic below gets a lesson. A lesson is linked here once it is written and approved.

## Programming Languages

| Topic | Lesson |
|---|---|
| Python | Planned |
| TypeScript | Planned |
| SQL | Planned |
| Shell / Bash | Planned |

## Scripting & Automation

| Topic | Lesson |
|---|---|
| API Requests (HTTP / JSON) | Planned |
| File Handling | Planned |
| Async Programming | Planned |

## Prompting Concepts

| Topic | Lesson |
|---|---|
| Prompt Engineering | Planned |
| Context Engineering | Planned |
| Structured Output | Planned |
| System Prompt Design | Planned |
| Self-Critique & Retry Loops | Planned |

## A project to build

**Receipt reader with a retry loop.** Write a Python script that reads a folder of plain-text receipts and sends each one to an LLM API with a short system prompt. The model must answer with JSON for store, date and total, which the script checks against a schema. If the check fails, the script sends the error back and tries again up to three times, then logs the file as failed. Valid rows go into a SQLite table, and a small SQL query and a Bash one-liner give the monthly totals.

[Back to all stages](../../README.md)
