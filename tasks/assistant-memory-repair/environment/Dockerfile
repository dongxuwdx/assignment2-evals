FROM python:3.12.16-slim-bookworm@sha256:e697c81897302a4c4333bade000d98038fbb21eb064f8ee1fd42d02ebcd9d337

# strace is used by the verifier to interrupt ingest at chosen system calls.
RUN apt-get update \
    && apt-get install -y --no-install-recommends strace=6.1-0.1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY app/ /app/
