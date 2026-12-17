"""Request-scoped offline inference with separate process and generation receipts."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

MODEL_DIR = Path.home() / "AI-Workspace/Models/LocalAI"
MODES = {
    # llama.cpp chooses the GGUF chat template when the model provides one.
    "auto": ["--single-turn"],
    "completion": ["--no-conversation"],
    "chat": ["--conversation", "--single-turn"],
}


def discover():
    data = {
        "entrypoint": "--local-ai JSON", "role": "advisory_only", "backend": "llama.cpp CPU",
        "executable_found": bool(shutil.which("llama-completion")), "model_present": False,
        "integrity": "checked_at_inference", "modes": list(MODES), "default_mode": "auto",
    }
    try:
        model = json.loads((MODEL_DIR / "model-source.json").read_text())["file"]
        data.update(model=Path(model).name, model_present=(MODEL_DIR / model).is_file())
    except (OSError, KeyError, TypeError, ValueError):
        data["metadata_available"] = False
    return data


def generated_text(output):
    return re.sub(r"(?:\s*(?:\[end of text\]|\[eos\]|<\|(?:endoftext|im_end|eot_id)\|>|</s>))+\s*$",
                  "", output, flags=re.I).strip()


def generation_receipt(raw, prompt):
    # A token budget can stop between the bytes of a UTF-8 character.
    try:
        output = raw.decode("utf-8")
        valid = True
    except UnicodeDecodeError:
        output = raw.decode("utf-8", errors="replace")
        valid = False
    text = generated_text(output)
    status = "PASS"
    if not valid:
        status = "PARTIAL"
    elif not text:
        status = "NO_OUTPUT"
    elif text == prompt.strip():
        status = "PROMPT_ECHO"
    return dict(status=status, text=text, valid_utf8=valid, text_generated=bool(text),
                process_succeeded=True, outcome_verified=False, advisory_only=True)


def generate(prompt, tokens=64, threads=4, context=512, timeout=60, mode="auto"):
    if not isinstance(prompt, str) or not prompt:
        raise ValueError("Prompt required")
    for name, value in [('tokens', tokens), ('threads', threads), ('context', context), ('timeout', timeout)]:
        if type(value) is not int or value <= 0:
            raise ValueError("Positive integer required for " + name)
    if tokens >= context:
        raise ValueError("Output token budget must fit context")
    if mode not in MODES:
        raise ValueError("Unknown inference mode")
    meta = json.loads((MODEL_DIR / "model-source.json").read_text())
    model = MODEL_DIR / meta['file']
    digest = hashlib.sha256()
    with model.open('rb') as file:
        for block in iter(lambda: file.read(1048576), b''):
            digest.update(block)
    if digest.hexdigest() != meta['sha256']:
        raise RuntimeError("Model integrity mismatch")
    start = time.monotonic()
    with tempfile.TemporaryDirectory(prefix='poco-local-ai-') as folder:
        path = Path(folder) / 'prompt.txt'
        path.write_text(prompt, encoding='utf-8')
        result = subprocess.run(
            ['llama-completion', '-m', str(model), '-t', str(threads), '-ngl', '0', '-c', str(context),
             '-n', str(tokens), '--temp', '0', *MODES[mode], '--simple-io', '--no-display-prompt',
             '--color', 'off', '-f', str(path)],
            stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout,
        )
    if result.returncode:
        raise RuntimeError("Local inference failed")
    perf = re.search(rb'(?m)^.*?I\s+eval time =\s*([0-9.]+) ms /\s*(\d+) runs.*?([0-9.]+) tokens per second', result.stderr)
    return dict(generation_receipt(result.stdout, prompt), mode=mode, backend='llama.cpp_cpu',
                model=meta['file'], elapsed_ms=round((time.monotonic()-start)*1000),
                generation_tps=float(perf.group(3)) if perf else None)


def main():
    print(json.dumps(generate(**json.loads(sys.argv[1])), ensure_ascii=False))


if __name__ == '__main__':
    main()
