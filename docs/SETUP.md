# Setup on the Studio

- **Lean:** `brew install elan-init`. The workspace is the Mathlib submodule of the Goedel-Prover-V2 repository
  (commit 2f65ba7f1a9144b20c8e7358513548e317d26de1, toolchain `leanprover/lean4:v4.9.0-rc1`), cloned to
  `/Volumes/Data/lean-forks/vendor/Goedel-Prover-V2/`. Build cache: `lake exe cache get` in `mathlib4/`.
- **Problems:** `dataset/minif2f.jsonl` (244) and `dataset/MOBench.jsonl` (360) from the same repository.
- **Models:** Hugging Face cache under `HF_HOME=/Volumes/Models/huggingface`: `Goedel-LM/Goedel-Prover-V2-8B`
  (bf16) and `Goedel-LM/Goedel-Prover-V2-32B` (converted to 8-bit MLX).
- **Python:** `uv sync`; Entropy Trail is used as a library from `../entropytrail`.
