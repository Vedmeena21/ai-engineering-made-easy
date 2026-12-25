# Stage 1: Programming and prompting

The code and the prompts every later stage builds on.

A topic with a lesson has a link beside it.

## Programming Languages

| Topic | Lesson |
|---|---|
| Python | [Python](lessons/python/README.md) |
| TypeScript | [TypeScript](lessons/typescript/README.md) |
| SQL | [SQL](lessons/sql/README.md) |
| Shell / Bash | [Shell and Bash](lessons/shell-bash/README.md) |

## Scripting & Automation

| Topic | Lesson |
|---|---|
| API Requests (HTTP / JSON) | [API Requests (HTTP / JSON)](lessons/api-requests/README.md) |
| File Handling | [File Handling](lessons/file-handling/README.md) |
| Async Programming | [Async Programming](lessons/async-programming/README.md) |

## Prompting Concepts

| Topic | Lesson |
|---|---|
| Prompt Engineering | [Prompt Engineering](lessons/prompt-engineering/README.md) |
| Context Engineering | [Context Engineering](lessons/context-engineering/README.md) |
| Structured Output | [Structured Output](lessons/structured-output/README.md) |
| System Prompt Design | [System Prompt Design](lessons/system-prompt-design/README.md) |
| Self-Critique & Retry Loops | [Self-Critique & Retry Loops](lessons/self-critique-retry/README.md) |

## A project to build

**Receipt reader with a retry loop.** Write a Python script that reads a folder of plain-text receipts and sends each one to an LLM API with a short system prompt. The model must answer with JSON for store, date and total, which the script checks against a schema. If the check fails, the script sends the error back and tries again up to three times, then logs the file as failed. Valid rows go into a SQLite table, and a small SQL query and a Bash one-liner give the monthly totals.

[Back to all stages](../../README.md)
