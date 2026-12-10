"""A complete AI agent harness in about 100 lines. No library to install.

The model thinks, this program acts. It sends the conversation and a list of
tools to a local model (LM Studio), runs the tools the model asks for, sends
the results back, and repeats until the model answers without asking for a tool.

Usage:  python mini_harness.py "the task" [--dir FOLDER] [--model NAME] [--auto]
"""
import argparse, json, subprocess, sys, time, urllib.request
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("task")
parser.add_argument("--dir", default=".")  # the only folder the file tools can touch
parser.add_argument("--model", default="google/gemma-4-12b-qat")
parser.add_argument("--url", default="http://localhost:1234/v1/chat/completions")
parser.add_argument("--auto", action="store_true")  # no confirmation: only inside a VM
parser.add_argument("--max-turns", type=int, default=40)
args = parser.parse_args()
ROOT = Path(args.dir).resolve()
sys.stdout.reconfigure(errors="replace", line_buffering=True)


def inside(path):
    full = (ROOT / path).resolve()
    if full != ROOT and ROOT not in full.parents:
        raise ValueError("this path is outside the working folder")
    return full


def read_file(path):
    return inside(path).read_text(encoding="utf-8", errors="replace")


def write_file(path, content):
    inside(path).parent.mkdir(parents=True, exist_ok=True)
    inside(path).write_text(content, encoding="utf-8")
    return f"wrote {len(content)} characters to {path}"


def edit_file(path, old, new):
    text = read_file(path)
    if text.count(old) != 1:
        return f"error: 'old' must appear exactly once in the file (found {text.count(old)} times)"
    return write_file(path, text.replace(old, new))


def run_command(command):
    if not args.auto and input(f"\n  Run this command?  {command}  [y/N] ").lower() != "y":
        return "the user refused this command"
    job = subprocess.Popen(command, shell=True, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, text=True, errors="replace")
    try:
        output = job.communicate(timeout=120)[0]
    except subprocess.TimeoutExpired:  # a stuck command: stop it and everything it started
        if sys.platform == "win32":
            subprocess.run(f"taskkill /F /T /PID {job.pid}", capture_output=True)
        job.kill()
        return "error: the command was stopped after 120 seconds"
    return output[-4000:] or f"(no output, exit code {job.returncode})"


def describe(function, description, **parameters):
    return {"type": "function", "function": {
        "name": function.__name__, "description": description,
        "parameters": {"type": "object", "required": list(parameters), "properties": {
            name: {"type": "string", "description": text} for name, text in parameters.items()}}}}


FUNCTIONS = {f.__name__: f for f in (read_file, write_file, edit_file, run_command)}
TOOLS = [
    describe(read_file, "Read a text file.", path="path relative to the working folder"),
    describe(write_file, "Create or replace a text file.", path="path relative to the working folder",
             content="the full content of the file"),
    describe(edit_file, "Replace one passage of a text file.", path="path relative to the working folder",
             old="the exact text to replace (must appear once)", new="the new text"),
    describe(run_command, "Run a shell command in the working folder and get its output.",
             command="the command line"),
]
SYSTEM = (f"You are an agent working on a {sys.platform} computer, in the folder {ROOT}. "
          "Use the tools to do the task yourself, step by step, and check your work. "
          "When the task is done, answer with a short summary and no tool call.")


def ask_model(messages):
    body = json.dumps({"model": args.model, "messages": messages, "tools": TOOLS,
                       "max_tokens": 4096}).encode()  # a cap: a local model sometimes never stops writing
    request = urllib.request.Request(args.url, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=900) as answer:
        return json.load(answer)


messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": args.task}]
stats = {"turns": 0, "first_prompt_tokens": None, "tokens": 0, "finished": False}
start = time.time()
while stats["turns"] < args.max_turns and not stats["finished"]:
    reply = ask_model(messages)
    stats["turns"] += 1
    usage = reply.get("usage", {})
    stats["first_prompt_tokens"] = stats["first_prompt_tokens"] or usage.get("prompt_tokens")
    stats["tokens"] += usage.get("total_tokens", 0)
    message = reply["choices"][0]["message"]
    messages.append(message)
    if not message.get("tool_calls"):  # no tool asked: the model says it is done
        print("\n" + (message.get("content") or ""))
        stats["finished"] = True
    for call in message.get("tool_calls") or []:
        name = call["function"]["name"]
        try:
            result = str(FUNCTIONS[name](**json.loads(call["function"]["arguments"])))
        except Exception as error:  # the error goes back to the model, which can try again
            result = f"error: {error}"
        print(f"[{stats['turns']}] {name} -> {result[:150]!r}")
        messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})
stats["seconds"] = round(time.time() - start, 1)
print("STATS " + json.dumps(stats))
