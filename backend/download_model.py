"""Download the embedding model files with plain urllib.

Run once: python download_model.py
Puts the files in backend/models/bge-small-en-v1.5/. The folder
is gitignored and never committed; Render runs this at build
time so the model is baked into the deployed image, and the app
loads it from disk at startup with no download delay.

Uses urllib (not huggingface_hub) because it follows the CDN
redirects and honours proxy env vars reliably.
"""

import os
import sys
import urllib.request

REPO = "Qdrant/bge-small-en-v1.5-onnx-Q"
FILES = [
    "model_optimized.onnx",
    "tokenizer.json",
    "tokenizer_config.json",
    "vocab.txt",
    "special_tokens_map.json",
    "config.json",
]

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(HERE, "models", "bge-small-en-v1.5")


def main():
    os.makedirs(TARGET, exist_ok=True)
    ok = True
    for name in FILES:
        url = f"https://huggingface.co/{REPO}/resolve/main/{name}"
        dest = os.path.join(TARGET, name)
        if os.path.exists(dest) and os.path.getsize(dest) > 1000:
            print(f"skip {name} (already on disk)")
            continue
        print(f"downloading {name} ...", flush=True)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "raglens/1.0"})
            with urllib.request.urlopen(req, timeout=180) as resp, open(dest, "wb") as f:
                while True:
                    block = resp.read(1 << 20)
                    if not block:
                        break
                    f.write(block)
            print(f"saved {name} ({os.path.getsize(dest)} bytes)")
        except Exception as e:
            print(f"FAILED {name}: {e}", file=sys.stderr)
            if os.path.exists(dest):
                os.remove(dest)
            ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
