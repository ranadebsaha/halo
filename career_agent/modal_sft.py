"""Run the private career-agent baseline evaluation and SFT on Modal's Halo 1.3.0 image.

This launcher is intentionally inert until invoked with ``modal run``. It needs an
existing Modal ``huggingface-secret`` containing an HF_TOKEN with read access to
the private dataset. Do not use it if Modal asks for a payment method.
"""

import subprocess
from pathlib import Path

import modal

APP_NAME = "career-agent-halo"
DATASET_REPOSITORY = "ranadebsaha/career-opportunity-agent-data"
DATASET_REVISION = "fb500bf1a926b6ebd1c75317af58ca9fcc152556"
DATASET_DIRECTORY = "/mnt/halo/dataset"
VOLUME_DIRECTORY = "/mnt/halo"

app = modal.App(APP_NAME)
image = (
    modal.Image.from_registry("public.ecr.aws/whitecircle/halo:blackwell-1.3.0")
    .entrypoint([])
    .run_commands("pip install --upgrade 'typing_extensions>=4.14' 'aiohttp>=3.12' 'whitehalo==1.3.0'")
    .add_local_file("career_agent/eval_agent.py", "/workspace/career_agent/eval_agent.py", copy=True)
    .add_local_file(
        "career_agent/configs/sft_gemma4.yaml",
        "/workspace/career_agent/configs/sft_gemma4.yaml",
        copy=True,
    )
    .env(
        {
            "PYTHONPATH": "/workspace",
            "HALO_IN_CONTAINER": "1",
            "CUDA_DEVICE_MAX_CONNECTIONS": "1",
            "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
            "HF_HOME": "/mnt/halo/hf",
            "HF_DATASETS_CACHE": "/mnt/halo/hf/datasets",
            "TMPDIR": "/mnt/halo/tmp",
            "HALO_DATA_ROOT": VOLUME_DIRECTORY,
        }
    )
)
volume = modal.Volume.from_name("career-agent-halo-runs", create_if_missing=True, version=2)


def prepare_storage() -> None:
    for name in ("hf", "hf/datasets", "tmp", "dataset", "reports", "checkpoints"):
        (Path(VOLUME_DIRECTORY) / name).mkdir(parents=True, exist_ok=True)


def download_dataset() -> None:
    subprocess.run(
        [
            "python",
            "-c",
            (
                "from huggingface_hub import snapshot_download; snapshot_download("
                f"repo_id='{DATASET_REPOSITORY}', repo_type='dataset', revision='{DATASET_REVISION}', "
                f"allow_patterns=['train.jsonl', 'eval.jsonl'], local_dir='{DATASET_DIRECTORY}')"
            ),
        ],
        check=True,
    )


@app.function(
    image=image,
    gpu="B200",
    volumes={VOLUME_DIRECTORY: volume},
    secrets=[modal.Secret.from_name("huggingface-secret")],
    timeout=4 * 3600,
)
def baseline() -> None:
    prepare_storage()
    download_dataset()
    subprocess.run(
        [
            "python",
            "/workspace/career_agent/eval_agent.py",
            "--backend",
            "local",
            "--model",
            "google/gemma-4-26B-A4B",
            "--eval-file",
            f"{DATASET_DIRECTORY}/eval.jsonl",
            "--output-dir",
            f"{VOLUME_DIRECTORY}/reports/gemma4-base",
            "--seeds",
            "42",
            "43",
            "44",
        ],
        check=True,
    )
    volume.commit()


@app.function(
    image=image,
    gpu="B200",
    volumes={VOLUME_DIRECTORY: volume},
    secrets=[modal.Secret.from_name("huggingface-secret")],
    timeout=8 * 3600,
)
def train() -> None:
    prepare_storage()
    subprocess.run(
        [
            "whitehalo",
            "launch",
            "sft",
            "/workspace/career_agent/configs/sft_gemma4.yaml",
            "-n",
            "1",
            "--",
            f"--output_dir={VOLUME_DIRECTORY}/checkpoints/career-agent-gemma4-lora",
            "--report_to=none",
        ],
        check=True,
    )
    volume.commit()

