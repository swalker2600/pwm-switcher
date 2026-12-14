#!/usr/bin/env bash
# Renders the enclosure pictures used in README.md from scad/HDHingeBox-switcher.scad.
# Needs OpenSCAD with HDHingeBox in its library folder. ImageMagick (mogrify)
# trims the empty background if it's installed. On a machine without a
# display, run it under xvfb-run.
#
#   tools/render-enclosure.sh

set -euo pipefail
cd "$(dirname "$0")/.."
SCAD=scad/HDHingeBox-switcher.scad
SIZE=1200,900
SCHEME="Tomorrow"

render() {
	local name=$1; shift
	echo "rendering $name"
	openscad --render --autocenter --viewall \
		--imgsize=$SIZE --colorscheme="$SCHEME" \
		-o "images/$name.png" "$@" "$SCAD"
	# trim the empty background, leaving a small margin
	if command -v mogrify >/dev/null; then
		mogrify -trim +repage -bordercolor "#f8f8f8" -border 30 "images/$name.png"
	fi
}

# closed, seen from the back to show the XT60 ports and their labels
render enclosure-closed -D 'inplace=true' --camera=0,0,0,55,0,200,0

# open, laid out for printing
render enclosure-open --camera=0,0,0,50,0,20,0
