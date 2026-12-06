<div align="center">

# Orion

**A C++23 distributed dataflow task and build engine with Raft-replicated control, Merkle action caching, streaming CAS, and adaptive speculative execution.**

[![C++23](https://img.shields.io/badge/C%2B%2B23-Clang%20%7C%20GCC-B83B28?style=flat-square)](Makefile)
[![Transport](https://img.shields.io/badge/RPC-gRPC%20%2B%20Protobuf-0071E3?style=flat-square)](src/distributed/proto/orion.proto)
[![Consensus](https://img.shields.io/badge/Control%20Plane-3--Replica%20Raft-1E7F43?style=flat-square)](src/distributed/cluster/raft_consensus.h)
[![Storage](https://img.shields.io/badge/Cache-Merkle%20Action%20%2B%20CAS-C87D1B?style=flat-square)](src/distributed/cluster/cas_store.h)
[![Observability](https://img.shields.io/badge/Deploy-K8s%20%2B%20OTLP%20%2B%20Prom-6D3AC7?style=flat-square)](k8s/observability-stack.yaml)

<br />

<img src="docs/assets/hero.jpg" alt="Isometric hardware diorama of Orion: client workstation, 3-replica Raft consensus head triad, glass content-addressed storage vault, and four sandboxed worker compute blades" width="880" />

*Isometric architecture of Orion: client Makefile DAG uplift, 3-replica Raft control plane + glass CAS vault, and isolated worker compute blades.*

</div>

---

## Why Orion?

Compiling large C/C++ graphs on a single machine leaves cluster cores idle, while naive single-process thread pools hit OS kernel contention—in Orion's own single-process `std::system()` benchmark (`tests/benchmark_test.cpp`), macOS parent-process locking degrades 8-thread parallel compilation to **0.95×** (slower than sequential). Moving execution across independent worker processes over gRPC removes that bottleneck, scaling a 64-module wide DAG to **3.94×** on 4 nodes and compiling **Redis 7.x Core (114 tasks)** in **1.92 s** on 6 nodes (**5.6× speedup**, **93% efficiency**).

Distribution alone is brittle if dropped completion RPCs deadlock downstream stages, stragglers drag out tail latency, or stale headers break remote builds. Orion pairs a network-agnostic C++23 core (`src/core/`) with a hardened distributed control plane (`src/distributed/`) built around immutable SHA-256 content addressing, batched Raft replication, adaptive speculation with cancellation, and zero-dependency Prometheus + OpenTelemetry instrumentation.

| Capability | How Orion Does It | What You Get |
| :--- | :--- | :--- |
| **Dataflow Scheduling** | `ClusterScheduler` uses **Plan-then-Dispatch**: scans `pending_` under `mu_`, picks nodes via `NodeRegistry` O(1) round-robin, drops `mu_`, and fans out `ExecuteTask` RPCs in parallel (`std::async`). | Lock-free RPC concurrency across wide build stages without head-of-line scheduling stalls. |
| **Raft HA Control Plane** | 3-replica `RaftConsensus` group (`RequestVote`, `AppendEntries`) with group-commit batching (`kMaxBatchSize = 128`, `kMaxBatchWait = 10 ms`), leader redirects, and `--standalone` bypass. | Linearized task log across head replicas with automatic `WhoIsLeader` failover and zero-overhead local mode. |
| **Merkle Cache & CAS** | `ActionCache::compute_action_hash` hashes `orion/v7 \| fn \| args \| sorted(dep::hash) \| platform`; `CasStore` streams 64 KB chunks via `CasService` and runs a 10 s 3-pass TTL/LRU/Blob-GC sweep. | Instant cache short-circuiting (`0 ms` worker execution on hit) and missing-header-free builds via Global Context Uplift. |
| **Speculation & Integrity** | `LatencyTracker` (100-sample sliding window) flags stragglers past `max(2× median, 1000 ms)` (5 s cold default), clones on a distinct node, locks `canonical_hashes_`, and fires `CancelTask` to the loser. | Tail-latency mitigation plus SHA-256 poisonous-worker detection (`orion_integrity_mismatches_total`). |
| **Hardened Fault Recovery** | 2 s heartbeats / 10 s TTL eviction (`on_node_evicted`), `__ORION_TASK_FAILED__` fast sentinel, 120 s hard/dep timeouts, and 3-attempt jittered exponential backoff (`100 ms` base, `30 s` cap) into `dead_letter_`. | Silent node crashes and dropped RPCs (10× `ReportObjectCreated` retries) recover automatically or cascade-fail fast. |
| **Built-In Observability** | Zero-dep BSD-socket `HttpServer` (`:9090` `/metrics`, `/cluster`, `/healthz`), 16 atomic Prometheus counters, JSON logs with thread-local `trace_id`, and `OtlpExporter` (`:4318`) -> Tempo, Loki, Prometheus, Grafana. | Live cluster state, per-task DAG trace lineage, and pre-provisioned `Orion Cluster Dashboard (v2)` in Kubernetes. |

---

## Architecture in Motion

<table>
  <tr>
    <td width="50%" valign="top">
      <b>1. Plan-then-Dispatch DAG Execution & Global Context Uplift</b><br />
      <img src="docs/diagrams/animated/01-dag-plan-dispatch.gif" alt="Animated flow of Global Context Uplift to CAS, lock-free parallel ExecuteTask fan-out across three worker sandboxes, dependency unlock of link_app, and final binary fetch" width="100%" />
    </td>
    <td width="50%" valign="top">
      <b>2. Merkle Action Cache (Miss vs Instant Short-Circuit Hit)</b><br />
      <img src="docs/diagrams/animated/02-merkle-action-cache.gif" alt="Animated comparison of Build 1 cache miss compiling in a worker sandbox and linking CAS action hash versus Build 2 cache hit refreshing LRU and skipping Raft and workers" width="100%" />
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <b>3. Adaptive Speculation, CancelTask & SHA-256 Integrity Guard</b><br />
      <img src="docs/diagrams/animated/03-speculative-integrity.gif" alt="Animated straggler detection in LatencyTracker launching a speculative clone on node-2, locking canonical SHA-256 hash, cancelling node-1, and rejecting a mismatched digest" width="100%" />
    </td>
    <td width="50%" valign="top">
      <b>4. Raft Batched Quorum Commit & Dead-Node Reclamation</b><br />
      <img src="docs/diagrams/animated/04-raft-failover-reclaim.gif" alt="Animated 3-replica Raft batched AppendEntries quorum commit, worker crash exceeding 10s heartbeat TTL, eviction callback reclaiming in-flight task with jittered backoff, and recovery on node-2" width="100%" />
    </td>
  </tr>
</table>

---

## System Architecture

<img src="docs/diagrams/01-system-architecture.svg" alt="Orion end-to-end distributed architecture showing orion_client, 3-replica Raft ClusterHead with ClusterScheduler and CasStore, sandboxed Worker Fleet, and OTLP observability plane" width="100%" />

<details>
<summary><b>Browse all Architecture Diagrams (SVG + Editable Excalidraw)</b></summary>

<br />

| # | Diagram | Vector SVG | Editable Excalidraw |
| :---: | :--- | :---: | :---: |
| 01 | **End-to-End Distributed Build & Execution Architecture** | [SVG](docs/diagrams/01-system-architecture.svg) | [Excalidraw](docs/diagrams/01-system-architecture.excalidraw) |
| 02 | **Three-Tier Layered Runtime & Pluggable Transport Boundary** | [SVG](docs/diagrams/02-layered-core-runtime.svg) | [Excalidraw](docs/diagrams/02-layered-core-runtime.excalidraw) |
| 03 | **Merkle Action Cache, Global Context Uplift & Streaming CAS** | [SVG](docs/diagrams/03-merkle-cas-pipeline.svg) | [Excalidraw](docs/diagrams/03-merkle-cas-pipeline.excalidraw) |
| 04 | **Raft Consensus, Batched Log Replication & Leader Failover** | [SVG](docs/diagrams/04-raft-ha-control-plane.svg) | [Excalidraw](docs/diagrams/04-raft-ha-control-plane.excalidraw) |
| 05 | **Hardened Scheduler: Speculation, Integrity Guard & Fault Reclamation** | [SVG](docs/diagrams/05-resilience-speculation-engine.svg) | [Excalidraw](docs/diagrams/05-resilience-speculation-engine.excalidraw) |
| 06 | **Kubernetes Cluster Topology & OpenTelemetry Observability Stack** | [SVG](docs/diagrams/06-observability-k8s-topology.svg) | [Excalidraw](docs/diagrams/06-observability-k8s-topology.excalidraw) |

<br />

#### 02 · Three-Tier Layered Runtime & Transport Boundary
<img src="docs/diagrams/02-layered-core-runtime.svg" alt="Orion three-tier architecture from core dataflow engine to local runtime and pluggable InProcess vs gRPC NodeClient" width="100%" />

#### 03 · Merkle Action Cache, Global Context Uplift & Streaming CAS
<img src="docs/diagrams/03-merkle-cas-pipeline.svg" alt="Orion Merkle action hashing pipeline, cache hit vs miss path, 64KB CAS streaming, and 3-pass TTL/LRU/GC sweep" width="100%" />

#### 04 · Raft Consensus, Batched Log Replication & Leader Failover
<img src="docs/diagrams/04-raft-ha-control-plane.svg" alt="Orion 3-replica Raft consensus control plane with group-commit batching and leader redirection" width="100%" />

#### 05 · Hardened Scheduler: Speculation, Integrity Guard & Fault Reclamation
<img src="docs/diagrams/05-resilience-speculation-engine.svg" alt="Orion ClusterScheduler Plan-then-Dispatch, adaptive speculation, CancelTask, SHA-256 verification, and 4-path fault reclamation into retry/DLQ" width="100%" />

#### 06 · Kubernetes Cluster Topology & OpenTelemetry Observability Stack
<img src="docs/diagrams/06-observability-k8s-topology.svg" alt="Orion Kubernetes 3-head StatefulSet, 6-worker Deployment, RWX PVC, and OTLP Collector feeding Tempo, Loki, Prometheus, and Grafana" width="100%" />

</details>

---

## Quick Start

Requires **C++23** (`clang++` default or `CXX=g++`), POSIX `pthreads`, and **gRPC / Protobuf** (`pkg-config grpc++ protobuf`).

### 1. Local Single-Process Build Smoke Test
```bash
make build_test && ./build_test
```

### 2. Multi-Node gRPC Cluster & Makefile Build Client
```bash
# Build control plane, worker daemon, and distributed Makefile client
make head node orion_client

# Terminal 1 — Start Cluster Head (gRPC :50050, HTTP observability :9090; add --standalone to bypass Raft)
./head 50050 9090 head-0 127.0.0.1:50050

# Terminals 2..3 — Start isolated worker nodes (connects to head :50050, serves NodeService on :6001/:6002)
./node 50050 6001 node-1
./node 50050 6002 node-2

# Terminal 4 — Uplift project context to CAS & execute Makefile DAG across the cluster
./orion_client --head 127.0.0.1:50050 --dir /path/to/c_project

# Inspect live cluster JSON state, Prometheus counters, or health probe
curl -s http://127.0.0.1:9090/cluster
curl -s http://127.0.0.1:9090/metrics
curl -s http://127.0.0.1:9090/healthz
```

### 3. Docker & Kubernetes (3-Replica Raft HA + 6 Workers + OTel/Grafana)
```bash
docker build -t orion-build:latest .
kubectl apply -f k8s/storage.yaml -f k8s/head-deployment.yaml -f k8s/node-deployment.yaml
kubectl apply -f k8s/observability-stack.yaml
```

### CLI & Runtime Configuration
| Binary | Arguments / Flags | Environment Variables |
| :--- | :--- | :--- |
| `./head` | `[port] [metrics_port] [node_id] [reachable_addr] [peer_id:host:port ...] [--standalone]` (defaults: `50050`, `9090`, `head-50050`) | `OTEL_COLLECTOR_HOST` (default: `otel-collector`, port `4318`) |
| `./node` | `[head_port] [node_port] [node_id]` (defaults: `50050`, `6001`, `node-1`) | `HEAD_HOST`, `POD_IP`, `ORION_SANDBOX_DIR` (default: `storage/sandboxes/`), `OTEL_COLLECTOR_HOST` |
| `./orion_client` | `[target] [--head host:port] [--dir path] [--retries N] [--timeout sec]` (defaults: `127.0.0.1:50050`, `.`, `15`, `20`) | — |

---

## Codebase Map

```text
Orion/
├── src/
│   ├── head_main.cpp                   # ClusterHead + RaftService + CasService gRPC server & :9090 HTTP server
│   ├── node_main.cpp                   # Worker daemon hosting NodeService, WorkerPool sandboxes & OTLP metrics
│   ├── client_main.cpp                 # orion_client CLI: Makefile DAG parser, Merkle hashing & Global Context Uplift
│   ├── main.cpp                        # In-process multi-node dependency-chaining demo
│   ├── core/                           # Network-agnostic dataflow engine: Task, ObjectRef, ObjectStore, Worker, Scheduler
│   ├── local/                          # Single-process Runtime façade (runtime.{h,cpp})
│   ├── build_engine/                   # Templated C++ BuildTarget & Builder<SchedulerType> compile/link DAG helper
│   └── distributed/
│       ├── proto/orion.proto           # Protobuf definitions for ClusterHead, CasService, RaftService, NodeService
│       ├── generated/                  # Generated Protobuf & gRPC C++ stubs
│       ├── node_runtime.{h,cpp}        # Worker registration, 2s heartbeats, leader redirects & 10x completion retries
│       ├── node_service_impl.h         # ExecuteTask, CancelTask & GetObject gRPC handlers
│       ├── worker_pool.h               # Isolated per-worker sandbox thread pool (clean wipe per task)
│       ├── cluster/                    # ClusterScheduler, RaftConsensus, NodeRegistry, ActionCache, CasStore, LatencyTracker
│       ├── functions/                  # FunctionRegistry, builtin_functions (shell_execute, add, identity), SHA-256 util
│       ├── rpc/                        # NodeClient interface, GrpcNodeClient, InProcessNodeClient, CasClient
│       └── observability/              # Zero-dep HttpServer, atomic Metrics, JSON Logger, Tracer & OtlpExporter
├── benchmarks/                         # compiler_wide_dag, universal_cmake_orchestrator, test_project_dag, simple_task_test
├── tests/                              # build_test, build_cluster_test, build_complex_test, benchmark_test
├── k8s/                                # 3-head StatefulSet, 6-worker Deployment, RWX PVC & OTel/Tempo/Loki/Prom/Grafana
├── docs/                               # Architecture hero visual, 6 SVG + Excalidraw diagrams & 4 animated GIFs
├── scripts/generate_visuals.py         # Self-contained generator for all diagrams and supersampled GIFs
├── Makefile                            # Release, Debug, ASan (*_asan) & TSan (*_tsan) build targets
└── Dockerfile                          # Multi-stage Ubuntu 24.04 container image (head, node, orion_client)
```

---

## Documentation, Visuals & Verification

- **Performance & Reliability Benchmarks**: [BENCHMARK.md](BENCHMARK.md) — covers Wide DAG (`3.94×` speedup), Deep Staircase DAG (`1.75×` critical-path bound), Redis 7.x Core (`5.6×` on 6 nodes), and the Phase 4.5/4.6 hardening pass.
- **Editable Visual Architecture Suite**: [docs/diagrams/](docs/diagrams/) — regenerate all 6 SVG/Excalidraw diagrams and 4 animated GIFs offline with `python3 scripts/generate_visuals.py` ([scripts/generate_visuals.py](scripts/generate_visuals.py)).
- **Cluster & Benchmark Scripts**: `./run.sh` (4-node wide DAG benchmark) and `./run_universal_demo.sh` (after `./generate_heavy_project.sh` to run the 33-task deep/wide CMake DAG).
- **Sanitizer & Integration Verification**:
  ```bash
  make build_test build_cluster_test build_complex_test && ./build_test && ./build_cluster_test && ./build_complex_test
  make head_asan node_asan orion_client_asan   # AddressSanitizer builds
  make head_tsan node_tsan orion_client_tsan   # ThreadSanitizer builds
  ```
- **License**: [MIT](LICENSE) — Samarth Mahendra
