# Stage 1: Programming and prompting

The code and the prompts every later stage builds on.

## Programming Languages

| Topic | Watch | Read | Build |
|---|---|---|---|
| Python | [Learn Python - Full Course for Beginners [Tutorial]](https://www.youtube.com/watch?v=rfscVS0vtbw) · freeCodeCamp.org · 49.7M views · 4:26:52 | [Python Programming Language Tutorial](https://www.geeksforgeeks.org/python/python-programming-language-tutorial/) · GeeksforGeeks | [learn-python](https://github.com/trekhleb/learn-python) |
| TypeScript | [Learn TypeScript – Full Tutorial](https://www.youtube.com/watch?v=30LWjhZzg50) · freeCodeCamp.org · 1.8M views · 4:46:25 | [TypeScript Tutorial](https://www.geeksforgeeks.org/typescript/typescript-tutorial/) · GeeksforGeeks | [type-challenges](https://github.com/type-challenges/type-challenges) |
| SQL | [SQL Course for Beginners [Full Course]](https://www.youtube.com/watch?v=7S_tz1z_5bA) · Programming with Mosh · 15.9M views · 3:10:19 | [SQL Tutorial](https://www.geeksforgeeks.org/sql/sql-tutorial/) · GeeksforGeeks | [SQL Murder Mystery (sql-mysteries)](https://github.com/NUKnightLab/sql-mysteries) |
| Shell / Bash | [Bash Scripting Tutorial for Beginners](https://www.youtube.com/watch?v=tK9Oc6AEnR4) · freeCodeCamp.org · 1.2M views · 47:57 | [Bash Scripting - Introduction to Bash and Bash Scripting](https://www.geeksforgeeks.org/linux-unix/bash-scripting-introduction-to-bash-and-bash-scripting/) · GeeksforGeeks | [introduction-to-bash-scripting](https://github.com/bobbyiliev/introduction-to-bash-scripting) |

## Scripting & Automation

| Topic | Watch | Read | Build |
|---|---|---|---|
| API Requests (HTTP / JSON) | [Python Requests Tutorial: Request Web Pages, Download Images, POST Data, Read JSON, and More](https://www.youtube.com/watch?v=tb8gHvYlCFs) · Corey Schafer · 1.2M views · 25:01 | [Python Requests Tutorial](https://www.geeksforgeeks.org/python/python-requests-tutorial/) · GeeksforGeeks | [public-apis (free APIs to practise against)](https://github.com/public-apis/public-apis) |
| File Handling | [Python File Handling - Visually Explained](https://www.youtube.com/watch?v=PXySDMxOPnI) · Visually Explained · 91k views · 14:15 | [File Handling in Python](https://www.geeksforgeeks.org/python/file-handling-python/) · GeeksforGeeks | [realpython/materials (code for Real Python tutorials)](https://github.com/realpython/materials) |
| Async Programming | [Asyncio in Python - Full Tutorial](https://www.youtube.com/watch?v=Qb9s3UiMSTA) · Tech With Tim · 411k views · 24:59 | [Asyncio in Python](https://www.geeksforgeeks.org/python/asyncio-in-python/) · GeeksforGeeks | [realpython/materials (code for Real Python tutorials)](https://github.com/realpython/materials) |

## Prompting Concepts

| Topic | Watch | Read | Build |
|---|---|---|---|
| Prompt Engineering | [Prompting 101 \| Code w/ Claude](https://www.youtube.com/watch?v=ysPbXH0LpIE) · Anthropic · 614k views · 24:53 | [Prompt engineering overview](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/overview) · Anthropic Docs | [prompt-eng-interactive-tutorial](https://github.com/anthropics/prompt-eng-interactive-tutorial) |
| Context Engineering | [Context Engineering for Agents](https://www.youtube.com/watch?v=4GiqzUHD5AA) · LangChain · 211k views · 22:06 | [Effective context engineering for AI agents](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents) · Anthropic Engineering | [Context-Engineering](https://github.com/jasontang-ai/Context-Engineering) |
| Structured Output | [OpenAI Structured Output - All You Need to Know](https://www.youtube.com/watch?v=fuMKrKlaku4) · Dave Ebbelaar · 66k views · 24:46 | [Structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) · Anthropic Docs | [instructor](https://github.com/567-labs/instructor) |
| System Prompt Design | [Prompting for Agents \| Code w/ Claude](https://www.youtube.com/watch?v=XSZP9GhhuAc) · Anthropic · 102k views · 29:27 | [System prompts](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices#give-claude-a-role) · Anthropic Docs | [Prompt-Engineering-Guide](https://github.com/dair-ai/Prompt-Engineering-Guide) |
| Self-Critique & Retry Loops | [Anthropic Workshop: Build Agents That Run for Hours](https://www.youtube.com/watch?v=mR-WAvEPRwE) · AI Engineer · 110k views · 1:15:40 | [Workflows and agents](https://docs.langchain.com/oss/python/langgraph/workflows-agents) · LangChain Docs | [evaluator_optimizer notebook (Anthropic Cookbook)](https://github.com/anthropics/claude-cookbooks/blob/main/patterns/agents/evaluator_optimizer.ipynb) |

## After the basics

Free next steps, one level deeper than the tables above.

- [CS50's Introduction to Programming with Python](https://cs50.harvard.edu/python/) · Harvard. A ten-week Python course with problem sets, for when one video is not enough.
- [The Missing Semester of Your CS Education](https://missing.csail.mit.edu/) · MIT. Shell, Git, debugging and the other daily tools around code.
- [Automate the Boring Stuff with Python](https://automatetheboringstuff.com/) · Al Sweigart. A free book of small scripts: files, CSV and JSON, web scraping.
- [Prompt engineering guide](https://developers.openai.com/api/docs/guides/prompt-engineering) · OpenAI. A second vendor's view on prompting, to read next to the Claude docs above.

## A project to build

**Receipt reader with a retry loop.** Write a Python script that reads a folder of plain-text receipts and sends each one to an LLM API with a short system prompt. The model must answer with JSON for store, date and total, which the script checks against a schema. If the check fails, the script sends the error back and tries again up to three times, then logs the file as failed. Valid rows go into a SQLite table, and a small SQL query and a Bash one-liner give the monthly totals.

[Back to all stages](../../README.md)
