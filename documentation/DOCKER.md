# Container deployment
From the project root with Docker Desktop running in Linux container mode:

    docker build -t smarttourindia .
    docker run --rm --name smarttourindia -p 8000:8000 smarttourindia

Stop any local Uvicorn instance using port 8000 first. Open http://127.0.0.1:8000/ and test generation. Check /api/v1/health. Stop with Ctrl+C. In another terminal use `docker stats smarttourindia` to observe memory and CPU.

The image uses Python 3.13, a non-root user, one Uvicorn worker and one CP-SAT search worker. Local Python runs retain four solver workers by default. PORT is configurable for hosting. Production admission control remains enabled. Runtime dependencies exclude test and plotting tools, but OR-Tools can install numerical dependencies transitively. Versions are not fully locked. No claim is made that the image fits any specific hosting quota until measured. The reduced search parallelism may change solution quality and runtime under time limits; existing experimental results are not cloud benchmarks.
