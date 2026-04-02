# AutoTestAI — Setup & Run Guide (Visual Studio Code)

## 1. Install dependencies
```
pip install -r requirements.txt
```

For GPU acceleration (optional, CUDA 12.1):
```
pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cu121
```

## 2. Set your model path in config/settings.py

Open `config/settings.py` and set the path to your GGUF model file:
```python
AI_CONFIG = {
    "model":      "Meta-LLaMA-3-8B-Instruct.Q4_0.gguf",
    "model_path": r"C:\Users\YourName\.lmstudio\models\lmstudio-community\Meta-Llama-3-8B-Instruct-GGUF\Meta-LLaMA-3-8B-Instruct.Q4_0.gguf",
    ...
}
```

If `model_path` is left empty, AutoTestAI will search these folders automatically:
- `~/.lmstudio/models/` (LM Studio default)
- `%LOCALAPPDATA%\nomic.ai\GPT4All\` (GPT4All default)
- `~/models/`
- `project_root/models/`

> ★ No LM Studio server needed — model loads directly in Python.

## 3. Run the pipeline
```
python main.py
```
Or with arguments:
```
python main.py --url https://example.com --env qa
python main.py --url https://example.com --env qa --skip-ai
python main.py --url https://example.com --env qa --crawl
python main.py --url https://example.com --env qa --skip-execution
```

## 4. Outputs
| File | Description |
|------|-------------|
| `phase1_scanner/output/ui_metadata.json` | Full DOM snapshot |
| `phase2_planner/input/compressed_dom.json` | What was sent to AI |
| `phase2_planner/output/ai_raw_response.txt` | Raw AI output (debug) |
| `phase2_planner/output/test_plan.json` | Merged AI + deterministic plan |
| `reports/INPUT_<page>.xlsx` | Test cases for review before execution |
| `reports/OUTPUT_<page>.xlsx` | Results after execution |

## ★ AI model behaviour
- Model loads **once** on first run and stays in memory
- If `--skip-ai` flag is used, model is never loaded
- If model file is not found, pipeline falls back to deterministic tests only

## VS Code launch config (.vscode/launch.json)
```json
{
  "version": "0.2.0",
  "configurations": [
    {
      "name": "AutoTestAI",
      "type": "python",
      "request": "launch",
      "program": "${workspaceFolder}/main.py",
      "args": ["--url", "https://example.com", "--env", "qa"],
      "console": "integratedTerminal"
    }
  ]
}
```
