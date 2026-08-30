# Local material archive

Cold source and investigation material was moved out of the active checkout on
2026-08-29. It is stored locally at:

```text
/mnt/shared/AI-tmp/pitfall-2600-genesis/
```

The archive README records provenance and exact restoration commands. It
contains the historical PC-branch SDL2 tree, remaster reference/intermediate
material, unrelated Mayan Adventure analysis found in this checkout, and the
assembled Atari reference ROM plus `vcs.h`.

The normal Mega Drive build does not require those paths. It still keeps
`third_party/pitfall.asm` locally because `tools/gen_assets.py` reads the
disassembly whenever assets are regenerated.
