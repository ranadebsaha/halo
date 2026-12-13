#!/usr/bin/env bash
# Credential/method diagnostic for explicit bucket upload from inside a
# job. Prints only names, paths and signatures — never secret values.
echo "=== env keys (names only) ==="
env | cut -d= -f1 | sort | grep -iE 'hf|hugging|token|aws|bucket' || echo "none matched"
echo "=== token-ish files ==="
for p in "$HOME/.cache/huggingface/token" "$HOME/.huggingface/token" /root/.cache/huggingface/token /tmp/hf_token "$HF_TOKEN_PATH"; do
  [ -n "$p" ] && { [ -f "$p" ] && echo "EXISTS: $p ($(stat -c%s "$p") bytes)" || echo "absent: $p"; }
done
ls -la "$HOME/.cache/huggingface" 2>/dev/null || echo "no ~/.cache/huggingface"
ls /mnt 2>/dev/null; ls / 2>/dev/null | head -30
python3 - <<'EOF'
import inspect
from huggingface_hub import HfApi
api = HfApi()
for name in ("batch_bucket_files", "_batch_bucket_files", "upload_bucket_files", "sync_bucket", "download_bucket_files", "bucket_info", "get_bucket_file_metadata"):
    fn = getattr(api, name, None)
    if fn is None:
        print(name, "MISSING")
        continue
    try:
        print(name, inspect.signature(fn))
    except Exception as e:
        print(name, "signature error", e)
import huggingface_hub
print("hub version:", huggingface_hub.__version__)
EOF
echo "=== DIAG DONE ==="
