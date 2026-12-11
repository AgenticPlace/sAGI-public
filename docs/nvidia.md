# NVIDIA: the cuTile path

mistral.rs (one of sAGI's local engines, see [local-engine.md](local-engine.md)) runs on NVIDIA GPUs with CUDA.
Its **optional cuTile acceleration** needs a separate tool, **`tileiras`**, NVIDIA's Tile IR compiler. `tileiras`
ships with the **CUDA Toolkit 13.x** and is closed source, so sAGI can't include it.

sAGI ships the open side, in `modules/nvidia/`:

| path | what |
|---|---|
| `modules/nvidia/cutile-rs/` | the full source of **cuTile Rust**, including its CUDA Tile IR submodule ([NVIDIA/cuda-tile](https://github.com/NVIDIA/cuda-tile), Apache-2.0 with LLVM Exceptions, inlined; see `modules/nvidia/VENDORED.md`), vendored from [minaiml/cutile-rs](https://github.com/minaiml/cutile-rs) (a pinned fork of [NVlabs/cutile-rs](https://github.com/NVlabs/cutile-rs), upstream commit `e04245bd`, see its `FORK.json`). Apache-2.0, under its own `LICENSE` |
| `modules/nvidia/detect.py` | finds the GPU (`nvidia-smi`), the CUDA Toolkit (`CUDA_TOOLKIT_PATH`, `CUDA_HOME`, then `/usr/local/cuda-13.3` … `/opt/cuda`, the same order cuTile Rust uses), the CUDA version (`nvcc`), `tileiras`, and Rust |

```bash
python -m modules.nvidia          # what's present and what's missing
python -m modules.nvidia --json
```

## What the cuTile path needs

| need | from |
|---|---|
| an NVIDIA GPU and driver | the GPU's compute capability decides the minimum CUDA (cutile-rs README, "Requirements") |
| CUDA Toolkit 13.x (13.3 recommended; FP4 packing and block-scaled MMA need 13.3) | https://developer.nvidia.com/cuda-downloads |
| `tileiras` | installed with the CUDA Toolkit 13.x |
| Rust stable 1.89+ | https://rustup.rs |

Then build and check cuTile Rust from the vendored tree:

```bash
cd modules/nvidia/cutile-rs
export CUDA_TOOLKIT_PATH=/usr/local/cuda-13.3
cargo run -p cutile-examples --example hello_world
```

The development machine has no NVIDIA GPU, so this release checks the detector, not a build. Don't edit the vendored
tree: refresh it from the fork and update `FORK.json`'s commit.
