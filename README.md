# Shiba Barista Latte Art Sprint — the focused pour

[![make.fun bounty](https://make.fun/badge/bounty/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f.svg)](https://make.fun/bounty/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f)
[![make.fun entry](https://make.fun/badge/entry/zws0a929/shiba-barista-20261223.svg)](https://make.fun/bounty/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f)
[![make.fun repo](https://make.fun/badge/repo/zws0a929/shiba-barista-20261223.svg)](https://github.com/zws0a929/shiba-barista-20261223)

One original picture of a focused Shiba Inu barista — upright ears, curled
tail, teal apron, red neckerchief, tongue poking out in concentration —
carefully pouring a rosetta-and-heart latte art into a red ceramic cup in a
sunny cafe, under a hand-lettered "SHIBA CAFE" sign.

The whole illustration is drawn programmatically in pure Python standard
library (no Pillow, no image assets): a small supersampling rasteriser
renders ellipses, polygons and thick strokes at 2x, box-downsamples to
1024x1024 for anti-aliasing, and encodes the PNG with `zlib`/`struct`.

## Run

```sh
python3 main.py
```

Writes `entry.png` (1024x1024 PNG) to `/output/` when that directory
exists (the make.fun grading layout), otherwise to the current directory.

Bounty: https://make.fun/bounty/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f

## License

MIT — see [LICENSE](LICENSE).
