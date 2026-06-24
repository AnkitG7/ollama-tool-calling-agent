import os
import sys
import time
import json
from typing import Any
import ollama
from dotenv import load_dotenv
from tools import TOOL_DEFINITIONS, TOOL_FUNCTIONS

# Force stdout/stderr to use UTF-8 on Windows to prevent UnicodeEncodeError
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

# Load environment variables
load_dotenv()

# Load and validate settings
OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "qwen2.5-coder:3b")


def run_agent(query: str) -> None:
    """
    Orchestrates the LLM chat loop, detects tool execution requests, runs them,
    and returns the final model response. Prints structured logs throughout.
    """
    print("\n" + "=" * 50)
    print(f"[LOG] User Query: {json.dumps(query)}")

    # Initialize messages list
    messages: list[dict[str, Any]] = [{"role": "user", "content": query}]

    start_time = time.time()

    # Step 1: Initial call to Ollama with tool definitions
    try:
        response = ollama.chat(
            model=OLLAMA_MODEL, messages=messages, tools=TOOL_DEFINITIONS
        )
    except ollama.ResponseError as re:
        duration = time.time() - start_time
        print(f"[ERROR] Ollama model error: {re}")
        if "not found" in str(re).lower():
            print(
                f"Suggestion: Please run 'ollama pull {OLLAMA_MODEL}' in your terminal first."
            )
        print(f"[LOG] Response Generation Time: {duration:.2f} seconds")
        print("=" * 50)
        return
    except Exception as e:
        duration = time.time() - start_time
        print(f"[ERROR] Ollama connection failure: {e}")
        print("Suggestion: Ensure Ollama is running locally ('ollama serve').")
        print(f"[LOG] Response Generation Time: {duration:.2f} seconds")
        print("=" * 50)
        return

    # Check response contents
    message = response.get("message", {})
    tool_calls = message.get("tool_calls", [])

    if tool_calls:
        # LLM requested one or more tool calls.
        # 1. Append the model's assistant message (which contains the tool call request)
        messages.append(message)

        # 2. Process each tool call request
        for tool_call in tool_calls:
            function_info = tool_call.get("function", {})
            tool_name = function_info.get("name")
            arguments = function_info.get("arguments", {})

            # Clean and parse arguments if returned as a string
            if isinstance(arguments, str):
                try:
                    arguments = json.loads(arguments)
                except json.JSONDecodeError:
                    pass

            print(f"[LOG] Tool Selected: {json.dumps(tool_name)}")
            print(f"[LOG] Tool Arguments: {json.dumps(arguments)}")

            # Execute tool if registered, handle unknown tools or runtime failures
            if tool_name in TOOL_FUNCTIONS:
                try:
                    tool_result = TOOL_FUNCTIONS[tool_name](**arguments)
                except Exception as ex:
                    tool_result = f"Error during tool execution: {ex}"
            else:
                tool_result = f"Error: Unknown tool name '{tool_name}'."
                print(f"[ERROR] {tool_result}")

            print(f"[LOG] Tool Result: {json.dumps(tool_result)}")

            # 3. Append the execution result back with role='tool'
            messages.append({"role": "tool", "content": tool_result, "name": tool_name})

        # Step 2: Call Ollama again with the tool output so it can formulate the final answer
        try:
            final_response = ollama.chat(model=OLLAMA_MODEL, messages=messages)
            final_content = final_response.get("message", {}).get("content", "")
            duration = time.time() - start_time
            print(f"[LOG] Response Generation Time: {duration:.2f} seconds")
            print("=" * 50)
            print(f"\nAgent: {final_content}\n")
        except Exception as e:
            print(f"[ERROR] Ollama connection failure on final generation: {e}")
            print("=" * 50)
    else:
        # No tools needed; print output directly
        print("[LOG] Tool Selected: None")
        print("[LOG] Tool Arguments: {}")
        print("[LOG] Tool Result: N/A")

        final_content = message.get("content", "")
        duration = time.time() - start_time
        print(f"[LOG] Response Generation Time: {duration:.2f} seconds")
        print("=" * 50)
        print(f"\nAgent: {final_content}\n")


def main() -> None:
    print("==================================================")
    print("   Ollama Modular Tool-Calling Agent CLI Started")
    print(f"   Model: {OLLAMA_MODEL}")
    print("   Type 'exit' or 'quit' to close.")
    print("==================================================")

    while True:
        try:
            user_input = input("You: ").strip()
            if not user_input:
                continue
            if user_input.lower() in ("exit", "quit"):
                print("Goodbye!")
                break
            run_agent(user_input)
        except KeyboardInterrupt:
            print("\nGoodbye!")
            sys.exit(0)


if __name__ == "__main__":
    main()
