# Vendored source

| path | upstream | commit | licence |
|---|---|---|---|
| `cutile-rs/` | [minaiml/cutile-rs](https://github.com/minaiml/cutile-rs), a fork of [NVlabs/cutile-rs](https://github.com/NVlabs/cutile-rs) | fork `83f4b2e8` (upstream `e04245bd`, see `cutile-rs/FORK.json`) | Apache-2.0 (`cutile-rs/LICENSE`) |
| `cutile-rs/cuda-tile-rs/cuda-tile/` | [NVIDIA/cuda-tile](https://github.com/NVIDIA/cuda-tile) (CUDA Tile IR), a git submodule upstream, inlined here | `0859212a` | Apache-2.0 with LLVM Exceptions (`LICENSE.txt`) |

Copied unmodified, without the `.git` directories. Files the sAGI root `.gitignore` would hide (`data/`,
`.cargo/`) were added on purpose so the tree is complete. Not vendored: `tileiras`, NVIDIA's closed-source Tile IR
compiler, which installs with CUDA Toolkit 13.x. To refresh: re-copy both trees at new commits and update this table.
