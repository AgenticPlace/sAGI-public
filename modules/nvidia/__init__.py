"""NVIDIA module: detect the GPU, the CUDA Toolkit and NVIDIA's `tileiras` compiler.

mistral.rs's optional cuTile acceleration needs `tileiras`, NVIDIA's closed-source
Tile IR compiler, which ships with CUDA Toolkit 13.x and cannot be vendored. The open
side, cuTile Rust, is vendored in full under `modules/nvidia/cutile-rs/` (Apache-2.0,
from minaiml/cutile-rs, a pinned fork of NVlabs/cutile-rs; see its FORK.json).

    python -m modules.nvidia          # human-readable status
    python -m modules.nvidia --json   # the same as JSON
"""
from modules.nvidia.detect import status, CUTILE_MIN_RUST, CUDA_RECOMMENDED  # noqa: F401
