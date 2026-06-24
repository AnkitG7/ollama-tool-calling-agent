# Ollama Modular Tool-Calling Agent (V1)

A clean, framework-free, production-style AI agent built in Python that uses **local Ollama** for LLM orchestration and **OpenWeatherMap** for retrieving real-time weather details. 

This repository implements a lightweight **Modular Tool Registry** pattern, allowing developers to extend the agent's capabilities (e.g. adding database access, calculators, file search) by creating isolated tool modules without modifying the core agent logic.

---

## 📐 Architecture

The agent operates as a stateful orchestrator that passes a JSON Schema of registered tools to Ollama. The LLM returns a tool-calling intent, which Python catches, executes sequentially, and feeds back to Ollama to synthesize the final conversational response.

### Execution Flow
```mermaid
sequenceDiagram
    autonumber
    actor User
    participant Agent as Agent Core (agent.py)
    participant Registry as Tool Registry (tools/)
    participant LLM as Local Ollama LLM
    participant API as OpenWeatherMap API

    User->>Agent: "What is the weather in London?"
    Agent->>Registry: Load tool definitions & functions
    Registry-->>Agent: Definitions list & execute mappings
    Agent->>LLM: Send query + tool definitions
    LLM-->>Agent: Request Tool Call: "get_current_weather(location='London, UK')"
    
    rect rgb(240, 240, 240)
        note over Agent, API: Local execution step (Sequential)
        Agent->>Registry: Execute "get_current_weather"
        Registry->>API: HTTP Get (London, UK)
        API-->>Registry: Returns temperature & conditions
        Registry-->>Agent: String representation of weather
    end

    Agent->>LLM: Send full dialogue history + tool result
    LLM-->>Agent: Final conversational answer
    Agent->>User: "The current weather in London is..."
```

---

## ✨ Features
*   **Zero-Framework Overhead**: Avoids heavy agent frameworks (like LangChain or LlamaIndex) for transparency, speed, and low memory consumption.
*   **Modular Tool Registry**: Standardized tool modules that export a common interface (`TOOL_NAME`, `TOOL_DEFINITION`, `execute`).
*   **Multiple Tool Call Support**: Resolves multiple tool requests (e.g. comparing weather across 5 cities) in a single conversational turn using a multi-tool execution workflow.
*   **Robust Error Isolation**: Catch and format network timeouts, invalid location entries, missing API keys, and model connection failures.
*   **UTF-8 Windows Encoding Patch**: Automatically configures the console stream encoding to handle Unicode characters (like degree symbols `°C`) safely on Windows without crashing.

---

## ⚙️ Prerequisites & Setup

### 1. Ollama Config
Ensure [Ollama](https://ollama.com/) is installed and running locally. Pull a model that natively supports tool-calling (such as `gemma4:31b-cloud`, `gemma4:e2b-it-qat`, or `qwen2.5-coder:3b`):
```bash
ollama pull qwen2.5-coder:3b
```

### 2. Installation
Clone this repository, then set up the virtual environment:
```bash
# Create virtual environment
python -m venv .venv

# Activate virtual environment
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# Windows (Command Prompt):
.venv\Scripts\activate.bat
# Linux/macOS:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Environment Settings
Create a `.env` file in the root directory by copying the template:
```bash
cp .env.example .env
```
Edit the `.env` file with your details:
```env
WEATHER_API_KEY=your_openweathermap_api_key_here
OLLAMA_MODEL=qwen2.5-coder:3b
```

---

## 🚀 Running the Agent

Start the interactive CLI session:
```bash
python agent.py
```

### Example Logs

#### Scenario A: Direct Chat (No Tool Needed)
```text
==================================================
[LOG] User Query: "What is 2 + 2?"
[LOG] Tool Selected: None
[LOG] Tool Arguments: {}
[LOG] Tool Result: N/A
[LOG] Response Generation Time: 1.59 seconds
==================================================

Agent: 2 + 2 = 4
```

#### Scenario B: Multiple Tool Calls (Multi-City query)
```text
==================================================
[LOG] User Query: "what is temperature of mumbai and london"
[LOG] Tool Selected: "get_current_weather"
[LOG] Tool Arguments: {"location": "Mumbai, India"}
[LOG] Tool Result: "Current weather in Mumbai, IN:\n- Temperature: 28.02°C..."
[LOG] Tool Selected: "get_current_weather"
[LOG] Tool Arguments: {"location": "London, UK"}
[LOG] Tool Result: "Current weather in London, GB:\n- Temperature: 34.46°C..."
[LOG] Response Generation Time: 4.32 seconds
==================================================

Agent: The current temperature in Mumbai is 28.02°C, while London is experiencing a warm 34.46°C with clear skies.
```

---

## 🛠️ Adding a New Tool

To add a new tool (e.g. `calculator_tool`):
1.  **Create the file**: Add `tools/calculator_tool.py`.
2.  **Define exports**: Ensure the module exports:
    *   `TOOL_NAME: str`
    *   `TOOL_DEFINITION: dict` (JSON Schema)
    *   `execute(**kwargs) -> str`
3.  **Register it**: Open `tools/__init__.py`, import the module, and add it to the `_tool_modules` list:
    ```python
    from . import calculator_tool

    _tool_modules = [
        weather_tool,
        calculator_tool,  # Automatically registered!
    ]
    ```

---

## 🗺️ Roadmap (V2 Improvements)
*   **Dynamic Tool Discovery**: Auto-register tools using Python's `pkgutil/importlib` scanning.
*   **Conversation Memory**: Maintain multi-turn dialogue history across CLI prompt rounds.
*   **True Parallel Execution**: Use `asyncio` or `ThreadPoolExecutor` to run multiple tool requests concurrently instead of sequentially.
*   **Argument Validation**: Employ Pydantic models to validate LLM-extracted parameter schemas before running executions.
*   **Timeouts and Retries**: Implement connection retry policies (`tenacity`) and strict limits on execution threads.

---

## 📄 License
Distributed under the MIT License. See [LICENSE](file:///c:/FS/AI_LLM/LICENSE) for more information.
