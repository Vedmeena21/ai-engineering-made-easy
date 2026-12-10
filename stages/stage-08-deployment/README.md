# Stage 8: Deployment

Serve, package and ship an agent.

A topic with a lesson has a link beside it.

## Serve

| Topic | Lesson |
|---|---|
| API Deployment | — |
| Serverless (Cloud Run) | — |
| FastAPI / Streamlit / Gradio | — |
| Agent Hosting (Modal, Replit) | — |

## Package & Ship

| Topic | Lesson |
|---|---|
| Docker | — |
| Kubernetes | — |
| CI / CD | — |

## A project to build

**One agent endpoint, three ways to run it.** Wrap a small question-answering agent in a FastAPI route that takes a question and returns an answer. Put it in a Docker image, then run it first on your own machine, then on a Cloud Run service. Add a Gradio page that calls the same route so a friend can try it in a browser. Add a GitHub Actions file that builds the image on every push and records how long the first request takes in each place.

[Back to all stages](../../README.md)
