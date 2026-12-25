# triplaBotLite

Please see [ML Engineer Assignment.md](<ML Engineer Assignment.md>) for the assignment instructions. This README covers how to build and run the service.

A self-hosted service that answers hotel guest questions from the hotel's FAQs. `POST /ask` finds the matching FAQ and has a local LLM (Ollama) write the reply. (The Python package, Docker image and container are named `faq_retrieval`.)

## Prerequisites

- [Docker](https://docs.docker.com/get-docker/)
- [Task](https://taskfile.dev)

## Build and run

Run these from the project root.

**1. Create your config**

```bash
cp .env.template .env
```

The defaults work as they are. `PORT` sets the host port, and `OLLAMA_MODEL` sets the LLM.

**2. Build the image**

```bash
task build
```

This downloads Ollama and the LLM into `./vendor` (once), bakes them into a base image, then builds the service image. The service image downloads the embedding model and builds the FAQ database from `hotel_source/` inside it. The first build is slow and large (about 13 GB).

**3. Run the container**

```bash
task up
```

The service starts on `http://localhost:8000` (or your `PORT`). `task up` also runs `task build`, so steps 2 and 3 can be combined. Wait a few seconds for Ollama to start.

To stop it:

```bash
task down
```

## Example request

With the task command (uses `HOTEL_ID` and `MESSAGE` from `.env`, or override them inline):

```bash
task query
HOTEL_ID=3001 MESSAGE='Is there a pool?' task query
```

Or with curl:

```bash
curl -X POST http://localhost:8000/ask \
  -H 'Content-Type: application/json' \
  -d '{"hotel_id": 3002, "message": "チェックアウトは何時ですか？"}'
```

Response:

```json
{"answer": "チェックアウトは10:00です。", "matched_question": "チェックアウトの時間は何時ですか？"}
```

The exact wording of `answer` comes from the LLM. If no FAQ matches, `answer` is a canned apology and `matched_question` is `null`. An unknown `hotel_id` returns `404`, and an unreachable LLM returns `503`.

## Other commands

```bash
task test   # run the tests in Docker
task logs   # tail the container logs
```
