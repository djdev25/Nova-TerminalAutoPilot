# Nova — Brain & Orchestration (Member 1)

Welcome to the central orchestration repository for **Nova**. As Member 1 (AI & Agent Orchestration Lead), you have built the brain of the agentic CLI runner and established the interfaces/APIs that tie the entire team's deliverables together.

## System Architecture & Integration Flow

The orchestrator sits at the center, integrating:
- **Member 1 (Brain)**: Goal Decomposer (`goal_agent.py`), Command Generator (`command_generator.py`), and Core Planner (`planner.py`).
- **Member 2 (Execution)**: Autonomous Command Runner (`executor.py`), Validator (`validator.py`), and Healing Agent (`recovery.py`).
- **Member 3 (Intelligence & Safety)**: Command Security Scanner (`safety.py`), System Health Inspector (`inspector.py`), Process Monitor (`monitor.py`), and Log Parser (`log_analyzer.py`).
- **Member 4 (Frontend)**: Real-time React + Tailwind UI Dashboard connected via Web REST + Server-Sent Events (SSE) APIs.

---

## File Directory Structure

All deliverables of Member 1 (Brain and Orchestration) are saved here, alongside clean skeletons for Member 2 & 3:

```text
Project/
├── .env.template          # Environment setup template
├── requirements.txt       # Project Python dependencies
├── llm_client.py          # Unified client helper (Gemini & OpenAI support)
├── goal_agent.py          # Member 1: Goal Understanding Agent
├── command_generator.py   # Member 1: Command Translation Agent
├── planner.py             # Member 1: Execution Planner (integrates all member files)
├── orchestrator.py        # Member 1: CLI Console & Flask API Server (for Member 4)
├── verify_agent.py        # Member 1: Test suite (uses unittest and mock LLM calls)
│
├── executor.py            # Member 2 Skeleton: Command execution
├── validator.py           # Member 2 Skeleton: Validation checks
├── recovery.py            # Member 2 Skeleton: Autonomous self-healing actions
│
├── safety.py              # Member 3 Skeleton: Safe classification audit
├── inspector.py           # Member 3 Skeleton: System diagnostics (CPU/RAM/Node checks)
├── monitor.py             # Member 3 Skeleton: Process footprint monitor
└── log_analyzer.py        # Member 3 Skeleton: Regex error stream parser
```

---

## Getting Started

### 1. Install Dependencies
Ensure you have Python 3.8+ installed. Run:
```bash
pip install -r requirements.txt
```

### 2. Configure Environment Variables
Copy `.env.template` to a new file named `.env`:
```bash
copy .env.template .env
```
Open `.env` and fill in your API credentials:
- **Gemini (Recommended)**: Set `GEMINI_API_KEY` (Gemini 1.5 Flash model is selected by default).
- **OpenAI**: Set `OPENAI_API_KEY` and set `DEFAULT_PROVIDER=openai`.

---

## Running Nova

To run **Nova: AI-powered Terminal Auto Pilot** directly in your terminal, execute:
```bash
python orchestrator.py
```
1. You will be prompted to toggle **Dry-Run** mode (where commands are planned but not executed).
2. Enter your goal, e.g. `Setup Flask environment`.
3. The planner will run task-by-task, showing a live dashboard panel tracking agent states directly in your terminal, auditing command safety, and executing commands safely.

---

## Running Verification Tests
To run the mock-based suite verifying the Brain, Planner, and Schema structures without making real API calls:
```bash
python verify_agent.py
```
All tests should complete with `OK`.
