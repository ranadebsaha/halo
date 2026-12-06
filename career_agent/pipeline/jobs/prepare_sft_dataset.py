"""Build Halo's local DatasetDict from reviewed JSONL train and test files."""

from __future__ import annotations

import argparse
from pathlib import Path

from datasets import DatasetDict, load_dataset


def prepare_dataset(train: Path, test: Path, output: Path, expected_train: int, expected_test: int) -> None:
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite prepared dataset: {output}")
    for path in (train, test):
        if not path.is_file():
            raise FileNotFoundError(f"Required JSONL split is missing: {path}")

    dataset = load_dataset("json", data_files={"train": str(train), "test": str(test)})
    if not isinstance(dataset, DatasetDict):
        raise TypeError("JSONL preparation did not produce a DatasetDict")
    counts = {split: len(dataset[split]) for split in ("train", "test")}
    expected = {"train": expected_train, "test": expected_test}
    if counts != expected:
        raise ValueError(f"Prepared split counts are {counts}; expected {expected}")

    dataset.save_to_disk(str(output))
    print(f"prepared Halo DatasetDict at {output}: {counts['train']} train, {counts['test']} test")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", type=Path, required=True)
    parser.add_argument("--test", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--expected-train", type=int, required=True)
    parser.add_argument("--expected-test", type=int, required=True)
    args = parser.parse_args()
    prepare_dataset(args.train, args.test, args.output, args.expected_train, args.expected_test)


if __name__ == "__main__":
    main()
