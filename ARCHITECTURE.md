# Agent Architecture Deep Dive: Why & How

This document provides a comprehensive technical overview of the architecture of the modular Ollama tool-calling agent. It explains the design principles, how the components interact, and the rationale behind each architectural choice.

---

## 🎯 Architectural Overview

The agent is built as a **lightweight, modular, framework-free AI agent**. 

### Why Avoid Heavy Agent Frameworks (e.g. LangChain, LlamaIndex)?
1. **Low Overhead**: Frameworks often add multiple layers of abstraction, making debugging difficult. Direct usage of the official `ollama` library and standard library calls keeps execution time low and memory footprints minimal.
2. **Transparency**: You can trace the exact flow of data (messages list) to and from the local LLM.
3. **Customizability**: Modifying tool routing, logging, or error strategies does not require learning a framework's complex configuration rules.

---

## 🧩 Component Breakdown & Design Patterns

### 1. The Modular Tool Registry Pattern (`tools/`)

#### The Why:
If we place the weather tool, database tools, and calculation tools inside `agent.py`, the file quickly becomes bloated, hard to test, and violates the **Single Responsibility Principle**. 
To solve this, we standardize every tool as a self-contained module and aggregate them dynamically.

#### The How:
Every tool module (e.g., `weather_tool.py`) must export exactly three variables:
*   `TOOL_NAME: str`: A unique string identifier.
*   `TOOL_DEFINITION: dict`: The official JSON Schema describing the function (parameters, types, descriptions) to Ollama.
*   `execute(**kwargs) -> str`: A single entry point function that takes keyword arguments and always returns a string (the tool result).

Inside `tools/__init__.py`, we import the modules and compile them:
```python
from . import weather_tool

_tool_modules = [weather_tool]

TOOL_DEFINITIONS = [m.TOOL_DEFINITION for m in _tool_modules]
TOOL_FUNCTIONS = {m.TOOL_NAME: m.execute for m in _tool_modules}
```
*   `TOOL_DEFINITIONS` is a list sent directly to Ollama during the chat call.
*   `TOOL_FUNCTIONS` is a lookup table mapping name strings to actual Python function references.

---

### 2. The Tool-Calling Loop (Multi-Turn Chat)

#### The Why:
LLMs do not execute code. When we request a tool-call, the LLM parses the user prompt, determines if a tool is needed, extracts the parameter values (e.g., extracting `"Tokyo"` from *"what is the weather in Tokyo?"*), and returns a structured instruction. Our Python runtime must intercept this instruction, run the actual Python code, and report the findings back to the LLM.

```
┌───────┐             1. Send query + definitions            ┌────────┐
│       ├───────────────────────────────────────────────────>│        │
│       │                                                    │        │
│       │             2. Returns tool_calls (JSON)           │        │
│       │<───────────────────────────────────────────────────┤        │
│ Agent │                                                    │ Ollama │
│ Core  │             3. Run execute() locally               │ (LLM)  │
│ (CLI) │             4. Send tool results (role='tool')     │        │
│       ├───────────────────────────────────────────────────>│        │
│       │                                                    │        │
│       │             5. Returns final conversation          │        │
│       │<───────────────────────────────────────────────────┤        │
└───────┘                                                    └────────┘
```

#### The How:
In `agent.py`, the interaction is executed in two steps:
1.  **Initial Call**: We pass the user's message and the `TOOL_DEFINITIONS` list.
2.  **Tool Detection**: We inspect the model's message:
    ```python
    message = response.get("message", {})
    tool_calls = message.get("tool_calls", [])
    ```
3.  **Local Execution**: If `tool_calls` is populated, the agent loops through each request, fetches the matching python function from `TOOL_FUNCTIONS`, and runs it:
    ```python
    tool_result = TOOL_FUNCTIONS[tool_name](**arguments)
    ```
4.  **Feedback**: We append two messages to the history list:
    *   The model's assistant message requesting the tool call.
    *   The execution output message with `role: "tool"` and the tool name.
5.  **Final Generation**: We call `ollama.chat` once more with this updated message history. The LLM sees the tool's raw result and converts it into a natural, conversational response.

---

### 3. Parallel Tool Execution

#### The Why:
If a user asks: *"What is the weather in Delhi and Tokyo?"*, calling the LLM sequentially for each city is extremely slow. We want to execute all required tool runs immediately in a single turn and return all results to the LLM in one batch.

#### The How:
In our orchestrator loop in `agent.py`, we iterate through the list of `tool_calls` returned in the first model response:
```python
if tool_calls:
    messages.append(message) # Append assistant request once
    for tool_call in tool_calls:
        # Resolve arguments, execute locally, and log details
        tool_result = TOOL_FUNCTIONS[tool_name](**arguments)
        
        # Append each result as a separate 'tool' role message
        messages.append({
            "role": "tool",
            "content": tool_result,
            "name": tool_name
        })
    # After executing ALL tool calls, call Ollama once to summarize
    final_response = ollama.chat(model=OLLAMA_MODEL, messages=messages)
```
This lets the LLM process all results at the same time, producing answers like the 5-city summary in under 5 seconds.

---

### 4. Graceful Error Boundaries

#### The Why:
Agents are highly fragile because they deal with:
*   Unpredictable user query inputs.
*   Fluctuating external APIs (OpenWeatherMap rate limits, outages, invalid keys).
*   Local infrastructure issues (Ollama server offline, model not pulled).

We must ensure that an error at any layer returns a descriptive string to the agent loop instead of raising an unhandled exception and crashing the entire application.

#### The How:
*   **Ollama Outages**: The initial and final chat calls are enclosed in `try-except` blocks. If Ollama is offline or the model is missing, the agent intercepts the exception and prints helpful setup suggestions:
    ```python
    except ollama.ResponseError as re:
        if "not found" in str(re).lower():
            print(f"Please run 'ollama pull {OLLAMA_MODEL}' first.")
    ```
*   **Weather API Keys**: If `WEATHER_API_KEY` is not set or has the placeholder value, the tool immediately returns:
    `"Error: WEATHER_API_KEY is not configured..."` without making a network request.
*   **HTTP Failures**: The tool handles specific HTTP status codes (e.g. `401 Unauthorized` for bad API keys, `404 Not Found` for invalid city names) and catches network connection timeouts. 
*   **Tool Execution Fallbacks**: If the model tries to invoke a tool that doesn't exist or arguments fail to parse, the agent returns an error string back to the LLM chat history. The LLM can then conversationally explain the failure to the user.

---

### 5. Windows Unicode Encoding Fix (`sys.stdout.reconfigure`)

#### The Why:
Windows command consoles (PowerShell and Cmd) historically use legacy local encodings (e.g., Code Page 1252 or "charmap"). 
When a Python script retrieves weather descriptions containing the degree symbol (`°` or `\u00b0`), attempting to print this string to a Windows terminal raises a fatal `UnicodeEncodeError`:
`'charmap' codec can't encode character: character maps to <undefined>`.

#### The How:
To fix this globally for the process without modifying every print statement, we reconfigure Python's standard output and error streams to enforce UTF-8 serialization at the startup of `agent.py`:
```python
import sys

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
```
This ensures that the degree symbol `°` prints cleanly on Windows, macOS, and Linux without any environment adjustments.
