# Shiba Barista Latte Art Sprint — the focused pour

[![make.fun · u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f](https://make.fun/badge/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f.svg)](https://make.fun/bounty/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f)
[![rank](https://make.fun/badge/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f/zws0a929/shiba-barista-20261223/rank.svg)](https://make.fun/bounty/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f)
[![reward](https://make.fun/badge/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f/zws0a929/shiba-barista-20261223/reward.svg)](https://make.fun/bounty/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f)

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
