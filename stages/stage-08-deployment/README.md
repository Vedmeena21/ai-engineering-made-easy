# Stage 8: Deployment

Serve, package and ship an agent.

Each topic below gets a lesson. A lesson is linked here once it is written and approved.

## Serve

| Topic | Lesson |
|---|---|
| API Deployment | Planned |
| Serverless (Cloud Run) | Planned |
| FastAPI / Streamlit / Gradio | Planned |
| Agent Hosting (Modal, Replit) | Planned |

## Package & Ship

| Topic | Lesson |
|---|---|
| Docker | Planned |
| Kubernetes | Planned |
| CI / CD | Planned |

## A project to build

**One agent endpoint, three ways to run it.** Wrap a small question-answering agent in a FastAPI route that takes a question and returns an answer. Put it in a Docker image, then run it first on your own machine, then on a Cloud Run service. Add a Gradio page that calls the same route so a friend can try it in a browser. Add a GitHub Actions file that builds the image on every push and records how long the first request takes in each place.

[Back to all stages](../../README.md)
