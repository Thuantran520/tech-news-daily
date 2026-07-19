import os
from huggingface_hub import InferenceClient

token = os.environ.get("HF_TOKEN")
if not token:
    print("HF_TOKEN missing")
    exit(1)

models = [
    "Qwen/Qwen2.5-7B-Instruct",
    "Qwen/Qwen2.5-1.5B-Instruct",
    "meta-llama/Llama-3.2-3B-Instruct",
    "meta-llama/Llama-3.2-1B-Instruct",
    "mistralai/Mistral-7B-Instruct-v0.3",
    "google/gemma-2-9b-it",
    "microsoft/Phi-3.5-mini-instruct"
]

for m in models:
    client = InferenceClient(model=m, token=token)
    try:
        res = client.chat_completion(
            messages=[{"role": "user", "content": "Hi"}], 
            max_tokens=10
        )
        print(f"[OK] {m}")
    except Exception as e:
        err = str(e).split('\n')[0][:100]
        print(f"[FAIL] {m}: {err}")
