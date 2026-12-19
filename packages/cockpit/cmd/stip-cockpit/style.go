// The palette and helpers come from sbx-burner (internal/tui/style.go,
// Apache-2.0, same author): greys on #141414. Stip adds its violet accent ◆
// so the two products are told apart at a glance.

package main

import (
	"os"
	"regexp"
	"strings"

	"github.com/charmbracelet/lipgloss"
	"github.com/muesli/termenv"
)

var (
	colBG     = lipgloss.Color("#141414")
	colSel    = lipgloss.Color("#242424")
	colLine   = lipgloss.Color("#333333")
	colText   = lipgloss.Color("#e1e1e1")
	colSoft   = lipgloss.Color("#c8c8c8")
	colDim    = lipgloss.Color("#6c6c6c")
	colFaint  = lipgloss.Color("#505058")
	colAmber  = lipgloss.Color("#e0af68")
	colBlue   = lipgloss.Color("#7aa2f7")
	colRed    = lipgloss.Color("#e06c75")
	colViolet = lipgloss.Color("#bb9af7")
	colGreen  = lipgloss.Color("#9ece6a")
	colCyan   = lipgloss.Color("#7dcfff")
	colOrange = lipgloss.Color("#ff9e64")
)

var (
	sText   = lipgloss.NewStyle().Foreground(colText)
	sSoft   = lipgloss.NewStyle().Foreground(colSoft)
	sDim    = lipgloss.NewStyle().Foreground(colDim)
	sFaint  = lipgloss.NewStyle().Foreground(colFaint)
	sAmber  = lipgloss.NewStyle().Foreground(colAmber)
	sBlue   = lipgloss.NewStyle().Foreground(colBlue)
	sRed    = lipgloss.NewStyle().Foreground(colRed)
	sViolet = lipgloss.NewStyle().Foreground(colViolet)
	sGreen  = lipgloss.NewStyle().Foreground(colGreen)
	sBold   = lipgloss.NewStyle().Foreground(colText).Bold(true)
	sSel    = lipgloss.NewStyle().Background(colSel).Foreground(colText)
	sTab    = lipgloss.NewStyle().Background(colViolet).Foreground(colBG).Bold(true)
	sTitle  = lipgloss.NewStyle().Foreground(colSoft).Bold(true)
)

// colour maps the engine's colour names (status --json) to styles.
func colour(name string) lipgloss.Style {
	switch name {
	case "amber":
		return sAmber
	case "blue":
		return sBlue
	case "orange":
		return lipgloss.NewStyle().Foreground(colOrange)
	case "red":
		return sRed
	case "cyan":
		return lipgloss.NewStyle().Foreground(colCyan)
	case "green":
		return sGreen
	case "magenta", "violet":
		return sViolet
	default:
		return sDim
	}
}

// colorOn is false with NO_COLOR, a dumb terminal or no terminal at all;
// the view then has no colour and no background fill.
var colorOn = true

func setupColor(tty bool) {
	if !tty || os.Getenv("NO_COLOR") != "" || os.Getenv("TERM") == "dumb" {
		lipgloss.SetColorProfile(termenv.Ascii)
		colorOn = false
	}
}

// sel renders the highlighted row of a list across the given width.
func sel(width int, s string) string {
	pad := width - lipgloss.Width(s)
	if pad > 0 {
		s += strings.Repeat(" ", pad)
	}
	return sSel.Render(s)
}

var resetRE = regexp.MustCompile(`\x1b\[0?m`)

// paintBG fills every cell with the background: each line is padded to the
// width and the background is restored after every SGR reset.
func paintBG(view string, width int) string {
	if !colorOn {
		return view
	}
	const bg = "\x1b[48;2;20;20;20m"
	lines := strings.Split(view, "\n")
	for i, l := range lines {
		pad := width - lipgloss.Width(l)
		if pad < 0 {
			pad = 0
		}
		l = resetRE.ReplaceAllStringFunc(l, func(m string) string { return m + bg })
		lines[i] = bg + l + strings.Repeat(" ", pad) + "\x1b[0m"
	}
	return strings.Join(lines, "\n")
}

// hints renders a key bar: pairs of key, action.
func hints(pairs ...string) string {
	parts := []string{}
	for i := 0; i+1 < len(pairs); i += 2 {
		parts = append(parts, sSoft.Render(pairs[i])+" "+sDim.Render(pairs[i+1]))
	}
	return "  " + strings.Join(parts, sDim.Render("  │  "))
}

// truncate cuts plain text to n display cells with an ellipsis.
func truncate(s string, n int) string {
	if n <= 0 {
		return ""
	}
	s = strings.Join(strings.Fields(s), " ")
	if lipgloss.Width(s) <= n {
		return s
	}
	r := []rune(s)
	for len(r) > 0 && lipgloss.Width(string(r))+1 > n {
		r = r[:len(r)-1]
	}
	return string(r) + "…"
}

// pad cuts or fills plain text to exactly n cells.
func pad(s string, n int) string {
	s = truncate(s, n)
	if w := lipgloss.Width(s); w < n {
		s += strings.Repeat(" ", n-w)
	}
	return s
}

// wrap breaks plain text into lines of at most n cells on spaces.
func wrap(s string, n int) []string {
	if n < 10 {
		n = 10
	}
	var out []string
	for _, para := range strings.Split(s, "\n") {
		line := ""
		for _, w := range strings.Fields(para) {
			switch {
			case line == "":
				line = w
			case lipgloss.Width(line)+1+lipgloss.Width(w) <= n:
				line += " " + w
			default:
				out = append(out, line)
				line = w
			}
			for lipgloss.Width(line) > n {
				r := []rune(line)
				out = append(out, string(r[:n]))
				line = string(r[n:])
			}
		}
		out = append(out, line)
	}
	return out
}

// spinFrames: braille, as in sbx-burner.
var spinFrames = []string{"⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"}

// bar is a small progress bar of n cells.
func bar(frac float64, n int) string {
	full := int(clamp(frac)*float64(n) + 0.5)
	return sViolet.Render(strings.Repeat("█", full)) + sFaint.Render(strings.Repeat("░", n-full))
}

// stacked is the project bar: merged (█), proven and waiting for review (▓), the rest (░).
func stacked(merged, proven float64, n int) string {
	a := int(clamp(merged)*float64(n) + 0.5)
	b := int(clamp(proven)*float64(n) + 0.5)
	if b < a {
		b = a
	}
	return sGreen.Render(strings.Repeat("█", a)) + sViolet.Render(strings.Repeat("▓", b-a)) +
		sFaint.Render(strings.Repeat("░", n-b))
}

func clamp(f float64) float64 {
	if f < 0 {
		return 0
	}
	if f > 1 {
		return 1
	}
	return f
}
