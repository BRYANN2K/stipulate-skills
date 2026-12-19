package main

import (
	"math/rand"
	"time"

	"github.com/charmbracelet/lipgloss"
)

// The logo is Stip's octopus mascot (its 15x15 pixel SVG), drawn in
// braille like sbx-burner's flame: 16x8 cells, 32x32 dots. Its diamond is
// cream, its body violet; it blinks now and then. Generated from the SVG,
// one pixel to 2x2 dots.
var logoBase = []string{
	"⠀⠀⠀⠀⠀⠀⠀⢾⡷⠀⠀⠀⠀⠀⠀⠀",
	"⠀⠀⠀⠀⠀⢠⣤⣤⣤⣤⡄⠀⠀⠀⠀⠀",
	"⠀⠀⢠⣼⣿⣿⣿⣿⣿⣿⣿⣿⣧⡄⠀⠀",
	"⠀⢸⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⡇⠀",
	"⠀⢸⣿⣿⡇⢸⣿⣿⣿⣿⡇⢸⣿⣿⡇⠀",
	"⠀⠘⢻⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⡟⠃⠀",
	"⢠⣼⡟⠃⢸⡟⠃⠀⠀⠘⢻⡇⠘⢻⣧⡄",
	"⠘⠃⠀⠘⠛⠃⠀⠀⠀⠀⠘⠛⠃⠀⠘⠃",
}

var logoEyesClosed = []string{
	"⠀⠀⠀⠀⠀⠀⠀⢾⡷⠀⠀⠀⠀⠀⠀⠀",
	"⠀⠀⠀⠀⠀⢠⣤⣤⣤⣤⡄⠀⠀⠀⠀⠀",
	"⠀⠀⢠⣼⣿⣿⣿⣿⣿⣿⣿⣿⣧⡄⠀⠀",
	"⠀⢸⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⡇⠀",
	"⠀⢸⣿⣿⡯⢽⣿⣿⣿⣿⡯⢽⣿⣿⡇⠀",
	"⠀⠘⢻⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⡟⠃⠀",
	"⢠⣼⡟⠃⢸⡟⠃⠀⠀⠘⢻⡇⠘⢻⣧⡄",
	"⠘⠃⠀⠘⠛⠃⠀⠀⠀⠀⠘⠛⠃⠀⠘⠃",
}

const (
	logoW = 16 // cells
	// Blink, as in sbx-burner: eyes closed for blinkClosed at a random
	// interval in [blinkMin, blinkMax].
	blinkMin, blinkMax = 2500 * time.Millisecond, 5000 * time.Millisecond
	blinkClosed        = 240 * time.Millisecond
)

var (
	sDiamond = lipgloss.NewStyle().Foreground(lipgloss.Color("#e8e4dc"))
	sOctopus = lipgloss.NewStyle().Foreground(lipgloss.Color("#a98bf5"))
)

// blinking reports whether the eyes are closed at time t since start.
// Blink times come from the seed, so no state is kept.
func blinking(seed int64, t time.Duration) bool {
	rng := rand.New(rand.NewSource(seed ^ 0x5eed))
	at := time.Duration(0)
	for {
		at += blinkMin + time.Duration(rng.Int63n(int64(blinkMax-blinkMin)+1))
		if t < at {
			return false
		}
		if t < at+blinkClosed {
			return true
		}
	}
}

// logoLines is the logo at time t since start, coloured.
func logoLines(seed int64, t time.Duration) []string {
	src := logoBase
	if blinking(seed, t) {
		src = logoEyesClosed
	}
	out := make([]string, len(src))
	for i, l := range src {
		if i == 0 {
			out[i] = sDiamond.Render(l)
		} else {
			out[i] = sOctopus.Render(l)
		}
	}
	return out
}
