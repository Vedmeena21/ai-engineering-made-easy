# Stage 8: Deployment

Serve, package and ship an agent.

## Serve

| Topic | Watch | Read | Build |
|---|---|---|---|
| API Deployment | [How To Build an API with Python (LLM Integration, FastAPI, Ollama & More)](https://www.youtube.com/watch?v=cy6EAp4iNN4) · Tech With Tim · 170k views · 21:17 | [Deploying ML Models as API using FastAPI](https://www.geeksforgeeks.org/machine-learning/deploying-ml-models-as-api-using-fastapi/) · GeeksforGeeks | [Full Stack FastAPI Template](https://github.com/fastapi/full-stack-fastapi-template) |
| Serverless (Cloud Run) | [FastAPI on Cloud Run](https://www.youtube.com/watch?v=79e1vm-mTs4) · Google Cloud Tech · 9k views · 10:57 | [What is Cloud Run](https://docs.cloud.google.com/run/docs/overview/what-is-cloud-run) · Google Cloud Docs | [Cloud Run samples](https://github.com/GoogleCloudPlatform/cloud-run-samples) |
| FastAPI / Streamlit / Gradio | [Building an LLM Application with Gradio](https://www.youtube.com/watch?v=ABNxNFPqIGQ) · Hugging Face · 12k views · 25:14 | [Deploy an AI Model using Streamlit Library](https://www.geeksforgeeks.org/machine-learning/deploy-a-machine-learning-model-using-streamlit-library/) · GeeksforGeeks | [Streamlit LLM examples](https://github.com/streamlit/llm-examples) |
| Agent Hosting (Modal, Replit) | [How to run code on a GPU in less than 10 lines of code](https://www.youtube.com/watch?v=MLvC7W_b6SA) · Modal · 7k views · 4:31 | [Modal Docs: Introduction](https://modal.com/docs/guide) · Modal | [Modal examples](https://github.com/modal-labs/modal-examples) |

## Package & Ship

| Topic | Watch | Read | Build |
|---|---|---|---|
| Docker | [Docker Explained for Absolute Beginners [2026]](https://www.youtube.com/watch?v=ZZ10b63xnQc) · KodeKloud · 60k views · 47:09 | [What is Docker?](https://www.geeksforgeeks.org/devops/introduction-to-docker/) · GeeksforGeeks | [Getting started with Docker: todo app](https://github.com/docker/getting-started-todo-app) |
| Kubernetes | [Kubernetes Crash Course for Absolute Beginners [NEW]](https://www.youtube.com/watch?v=s_o8dwzRlu4) · TechWorld with Nana · 4.0M views · 1:12:04 | [Introduction to Kubernetes (K8s)](https://www.geeksforgeeks.org/devops/introduction-to-kubernetes-k8s/) · GeeksforGeeks | [Kubernetes examples](https://github.com/kubernetes/examples) |
| CI / CD | [GitHub Actions Tutorial - Deploy Node.js Application with CI CD and GitHub Actions](https://www.youtube.com/watch?v=y7S2oSjJ8PA) · Piyush Garg · 223k views · 33:25 | [Introduction to CI/CD](https://www.geeksforgeeks.org/devops/what-is-ci-cd/) · GeeksforGeeks | [GitHub Actions starter workflows](https://github.com/actions/starter-workflows) |

## After the basics

Free next steps, one level deeper than the tables above.

- [vLLM documentation](https://docs.vllm.ai/en/latest/) · vLLM project. Serving open models with batching on your own GPU or in the cloud; the step after Ollama.
- [Run Gemma with Ollama on Cloud Run GPUs](https://docs.cloud.google.com/run/docs/tutorials/gpu-gemma-with-ollama) · Google Cloud. An official tutorial that serves an open model from a container.
- [FastAPI deployment guide](https://fastapi.tiangolo.com/deployment/) · FastAPI Docs. What changes between uvicorn on a laptop and a real server.
- [Deployments (Kubernetes)](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) · Kubernetes Docs. Rolling updates, replicas and rollback for a containerised app.

## A project to build

**One agent endpoint, three ways to run it.** Wrap a small question-answering agent in a FastAPI route that takes a question and returns an answer. Put it in a Docker image, then run it first on your own machine, then on a Cloud Run service. Add a Gradio page that calls the same route so a friend can try it in a browser. Add a GitHub Actions file that builds the image on every push and records how long the first request takes in each place.

[Back to all stages](../../README.md)
