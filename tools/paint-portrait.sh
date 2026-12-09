#!/bin/sh
# Watercolor-and-ink rendering of a portrait photo with ImageMagick 7: the splash's painted
# portrait of Warren Buffett (apps/web/static/img/buffett-2015-watercolor.webp), from the
# public-domain photo described in docs/data-terms.md, cropped square from its top.
#
# Usage: sh tools/paint-portrait.sh <square photo> <out.png> <scratch dir>
#   then: magick out.png -resize 224x224 -unsharp 0x0.6 p.png
#         cwebp -q 78 -metadata none p.png -o apps/web/static/img/buffett-2015-watercolor.webp
# The sitter mask (head and shoulders) is drawn for that photo's framing.
set -e
IN=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
OUT=$(cd "$(dirname "$2")" && pwd)/$(basename "$2")
W=$3
S=1000
cd "$W"
noise() { # seed blur -> soft cloudy field, 0..1
  magick -size ${S}x${S} -seed $1 plasma:fractal -colorspace gray -blur 0x$2 -auto-level -alpha off "$3"
}
magick "$IN" -resize ${S}x${S}^ -gravity north -extent ${S}x${S} -blur 0x2 -alpha off base.png
# Ink: colour-dodge sketch of the grey image, kept to the stronger lines.
magick base.png -colorspace gray gray.png
magick gray.png -negate -blur 0x5 neg.png
magick gray.png neg.png -compose ColorDodge -composite -level 60%,97% \
  -statistic median 5x5 -morphology Close Disk:1.5 -blur 0x0.8 -alpha off ink.png
# Washes: painterly regions, high key, warmer and softer colour.
magick base.png -kuwahara 12 -level -40%,90% -modulate 112,175,100 \
  -fill '#f2c9a0' -colorize 10% -alpha off wash.png
# The suit: dark areas low in the picture become a flat blue wash, its pinstripes dropped.
magick base.png -blur 0x4 -fx "clamp((u.b - u.r) * 8 + 0.6)" -colorspace gray unsat.png
magick gray.png -negate -level 50%,75% \( -size ${S}x${S} gradient:black-white -level 70%,84% \) \
  -compose Multiply -composite unsat.png -compose Multiply -composite -blur 0x8 -alpha off suitm.png
magick base.png -blur 0x9 -colorspace gray -level -60%,100% -fill '#7d9cc2' -tint 100 \
  -modulate 108,105,100 -alpha off suit.png
magick wash.png suit.png suitm.png -compose Over -composite wash2.png && mv wash2.png wash.png
noise 7 18 blotch0.png;  magick blotch0.png +level 80%,100% blotch.png
noise 3 1 grain0.png;    magick grain0.png +level 90%,100% grain.png
# Pigment pools at the edges of each wash: darken where the colour changes.
magick wash.png -colorspace gray -morphology EdgeOut Disk:2 -blur 0x1.5 -level 0%,35% -negate \
  +level 72%,100% -alpha off pool.png
# Highlights go to paper white.
magick wash.png -channel RGB -level 0%,93% +channel washw.png
magick washw.png blotch.png -compose Multiply -composite grain.png -compose Multiply -composite \
  pool.png -compose Multiply -composite washt.png
# Sitter mask: head and shoulders, with a ragged bled edge.
magick -size ${S}x${S} xc:black -fill white \
  -draw "ellipse 505,415 292,370 0,360" -draw "ellipse 500,1080 540,330 0,360" \
  -blur 0x25 -alpha off mask0.png
noise 11 6 edgen.png
magick mask0.png edgen.png -fx "u + (v - 0.5) * 0.45" -level 36%,64% -blur 0x6 -alpha off mask.png
# Paper with sky washes: blue above, a little ochre and green lower down.
magick -size ${S}x${S} xc:'#fbf8f1' paper.png
noise 21 30 skym0.png; magick skym0.png -level 35%,80% skym.png
magick -size ${S}x${S} gradient:'#a9c4e2'-'#e8e0c4' skyc.png
magick paper.png skyc.png skym.png -compose Over -composite -alpha off sky.png
magick sky.png grain.png -compose Multiply -composite sky2.png
magick sky2.png washt.png mask.png -compose Over -composite painted.png
# Ink only inside the sitter, multiplied over the paint.
magick mask.png -negate negmask.png
magick suitm.png -level 0%,140% suitink.png
magick ink.png negmask.png -compose Screen -composite suitink.png -compose Screen -composite inkm.png
magick painted.png inkm.png -compose Multiply -composite "$OUT"
