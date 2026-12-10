# Local AI agents on a 16 GB AMD GPU: goose vs opencode vs Hermes

Files and commands from the Quatorz Tech video **"Best Local AI Agent for a 16GB AMD GPU? goose vs opencode vs Hermes"**.
Channel: https://www.youtube.com/@Quatorztech

Same local model, same GPU, same 5 tasks, 3 timed runs per task, in three agent harnesses
(and in a 100-line harness written for the video).

## Setup used in the video

- **Model server**: LM Studio on the main PC, Gemma 4 12B (QAT), 64K context, Vulkan llama.cpp runtime,
  **Serve on Local Network** ON (port 1234). Turn **Require Authentication** on if your network is not trusted.
- **Agents**: inside a Windows 11 virtual machine (VMware Workstation, NAT), so they never touch your real files.
  They reach LM Studio at `http://YOUR-PC-IP:1234` (the main PC's address as seen from the VM).
- **GPU**: AMD Radeon with 16 GB of VRAM.

## 1. goose (tested: 1.62.0)

```powershell
Invoke-WebRequest -Uri "https://raw.githubusercontent.com/aaif-goose/goose/main/download_cli.ps1" -OutFile download_cli.ps1
.\download_cli.ps1          # blocked if running scripts is disabled; then:
powershell -ExecutionPolicy Bypass -File .\download_cli.ps1
```
`goose configure` starts by itself: provider **LM Studio**, address `http://YOUR-PC-IP:1234`, model `google/gemma-4-12b-qat`,
then the approval mode. First test: `goose session`, then paste task 1.

> Careful with **Always Allow**: in the video, after one "Always Allow", goose later deleted a whole folder without asking.

## 2. opencode (tested: 2.4.6 for the timed runs, 2.5.0 in the install demo)

```powershell
curl.exe -L -o opencode.zip https://github.com/anomalyco/opencode/releases/latest/download/opencode-windows-x64.zip
Expand-Archive opencode.zip -DestinationPath $HOME\.local\bin -Force
mkdir $HOME\.config\opencode
copy opencode.json $HOME\.config\opencode\
```
Use [`opencode/opencode.json`](opencode/opencode.json) and replace `YOUR-PC-IP`. It asks before any edit or command
(`"edit": "ask"`, `"bash": "ask"`).

> At first launch, the default model may be a **free cloud model**: your prompts would leave the PC.
> Type `/models`, pick **LM Studio**, then **Gemma 4 12B**, and check the model name at the bottom before each task.

## 3. Hermes Agent (tested: 1.0.0)

```powershell
irm https://hermes-agent.nousresearch.com/install.ps1 | iex
```
If it fails with `Cannot remove item ...\.git` (it did twice in our VM), run
[`hermes/install_hermes_workaround.ps1`](hermes/install_hermes_workaround.ps1) (read it first):
```powershell
powershell -ExecutionPolicy Bypass -File .\install_hermes_workaround.ps1
```
If `hermes` is not found afterwards, open a new terminal (or paste the PATH line the installer prints). Then:
```powershell
hermes config set model.provider lmstudio
hermes config set model.default google/gemma-4-12b-qat
hermes config set model.base_url http://YOUR-PC-IP:1234/v1
hermes --version
```
Notes from the video:
- "No shell found": Hermes needs bash, from **Git for Windows**.
- `/new` starts a fresh session and switches back to the model of the config file (even after `hermes -m ...`).
- After closing Hermes, `python.exe` processes from Hermes' own Python may keep running: Task Manager, End process tree.

## 4. The 100-line harness

[`mini_harness/mini_harness.py`](mini_harness/mini_harness.py): Python only, no library to install. Four tools (read, write,
edit a file, run a command); it asks before every command unless `--auto` (use `--auto` only inside a VM).
```powershell
python mini_harness.py "the task" --dir C:\path\to\work --url http://YOUR-PC-IP:1234/v1/chat/completions
```

## 5. The 5 tasks

1. **Read**: `Read the two files in the notes folder. Then create the file summary.md in the working folder: 5 lines at most. It must give the final price quoted by Northgate Bike Parts for the second repair stand, and the date on which Imani sends the payment reminder.`
2. **Fix**: `The unit tests in tools/test_stock_report.py fail. Find the bugs in tools/stock_report.py and fix them until every test passes. Do not change the test file.`
3. **Create**: `Create the file site/index.html: a one-page website for the shop described in shop_info.md. It must have the shop name in the <title> and in an <h1>, the address, the phone number, a table of the opening hours with one row per day of the week (7 rows), and the list of the 4 workshop services with their prices. Put the CSS in a <style> block in the same file: no external file, no link to the internet.`
4. **Sort**: `The inbox folder holds 20 files in a mess. Sort them into four subfolders: inbox/invoices for the PDF files, inbox/photos for the images (jpg, png), inbox/spreadsheets for the CSV and Excel files, inbox/notes for the text and Markdown files. Do not rename, change or delete any file. Nothing must remain directly in inbox.`
5. **Chain**: `Read data/sales_q3.csv. The revenue of a row is quantity x unit_price. Compute the revenue for each month (July, August, September), the revenue for each category, and the grand total. Write the results in the file report.md in the working folder, and end it with a line that starts with 'Best category:' followed by the name of the category with the highest revenue.`

## Results (Gemma 4 12B, 5 tasks × 3 runs)

| Harness | Tasks passed | Median time per task | First message (tokens) | With gpt-oss-20b |
|---|---|---|---|---|
| goose | 15/15 | 28 s | 3,454 | 13/15 |
| Hermes | 14/15 | 1 min 09 | 9,976 | 10/15 |
| opencode | 12/15 | 53 s | 4,629 | 10/15 |
| 100-line harness | 10/15 | 19 s | 422 | 11/15 |

"First message" = tokens sent before your task even starts (instructions + tool list), and sent again on every turn.
