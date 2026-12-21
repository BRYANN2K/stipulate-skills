// The palette and the layout helpers come from sbx-burner
// (internal/tui/style.go and app.go, Apache-2.0, same author): greys on
// #141414, one amber accent, red only for what is wrong. Stip adds its
// violet, the octopus's colour, for what is proven and waits for you.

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
	colViolet = lipgloss.Color("#a98bf5")
	colGreen  = lipgloss.Color("#5fd787")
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

	sBox = lipgloss.NewStyle().Border(lipgloss.RoundedBorder()).BorderForeground(colLine).Padding(0, 1)
)

// colorOn is false with NO_COLOR, a dumb terminal or no terminal at all;
// the view then has no colour and no background fill.
var colorOn = true

func setupColor(tty bool) {
	if !tty || os.Getenv("NO_COLOR") != "" || os.Getenv("TERM") == "dumb" {
		lipgloss.SetColorProfile(termenv.Ascii)
		colorOn = false
	}
}

func box(width int, body string) string {
	if width < 10 {
		width = 10
	}
	return sBox.Width(width - 2).Render(body)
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

// hints renders the bottom key bar: pairs of key, action.
func hints(pairs ...string) string { return hintsSep("  │  ", pairs...) }

func hintsSep(sep string, pairs ...string) string {
	parts := []string{}
	for i := 0; i+1 < len(pairs); i += 2 {
		parts = append(parts, sSoft.Render(pairs[i])+" "+sDim.Render(pairs[i+1]))
	}
	return "  " + strings.Join(parts, sDim.Render(sep))
}

// keyBar is a screen's last-but-one line: every command, "q quit" on the right.
func keyBar(w int, quit string, keys ...string) string {
	return keyBarRight(w, sSoft.Render("q")+" "+sDim.Render(quit)+" ", keys...)
}

// keyBarRight is keyBar with its own right part, which is never cut.
func keyBarRight(w int, right string, keys ...string) string {
	cmds := hints(keys...)
	if lipgloss.Width(cmds)+lipgloss.Width(right)+2 > w {
		cmds = hintsSep("  ", keys...) // narrow: drop the separators, keep every command
	}
	return header(w, cmds, right)
}

// header puts left and right on one line of width w, cutting the left part
// first; the last column stays free.
func header(w int, left, right string) string {
	w--
	rw := lipgloss.Width(right)
	if rw > w {
		right = ellipsis(right, w)
		rw = lipgloss.Width(right)
	}
	if lipgloss.Width(left)+rw+1 > w {
		left = ellipsis(left, max(1, w-rw-1))
	}
	pad := w - lipgloss.Width(left) - rw
	if pad < 1 {
		pad = 1
	}
	return left + strings.Repeat(" ", pad) + right
}

// crumb is the top-left breadcrumb.
func crumb(parts ...string) string {
	return sDim.Render(strings.Join(parts, " › "))
}

// fit pads or cuts the view to the terminal height, keeping the last two
// lines (the key bar and the status line) at the bottom.
func fit(v string, w, h int) string {
	lines := strings.Split(strings.TrimRight(v, "\n"), "\n")
	for i, l := range lines {
		if lipgloss.Width(l) > w {
			lines[i] = lipgloss.NewStyle().MaxWidth(w).Render(l)
		}
	}
	keep := min(2, len(lines))
	foot := append([]string{}, lines[len(lines)-keep:]...)
	body := lines[:len(lines)-keep]
	if len(body) > h-keep {
		body = body[:max(0, h-keep)]
	}
	for len(body) < h-keep {
		body = append(body, "")
	}
	return strings.Join(append(body, foot...), "\n")
}

// truncate cuts plain text to n display cells with an ellipsis; runs of
// white space become one space.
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

// dots is a criteria meter: ▰ passing, ▱ not yet. ▰ and ▱ are narrow in
// every terminal (sbx-burner's step dots).
func dots(done, total, max int) string {
	if total > max {
		done, total = done*max/total, max
	}
	return sViolet.Render(strings.Repeat("▰", done)) + sFaint.Render(strings.Repeat("▱", total-done))
}

// meter is the project bar: merged, proven and waiting for you, the rest.
func meter(merged, proven float64, n int) string {
	a := int(clamp(merged)*float64(n) + 0.5)
	b := max(a, int(clamp(proven)*float64(n)+0.5))
	return sSoft.Render(strings.Repeat("▰", a)) + sViolet.Render(strings.Repeat("▰", b-a)) +
		sFaint.Render(strings.Repeat("▱", n-b))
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

// col draws one column of a multi-pane screen, joined border to border
// (sbx-burner's three-pane browser).
func col(w, h int, body, pos string) string {
	b := lipgloss.RoundedBorder()
	st := lipgloss.NewStyle().Border(b).BorderForeground(colLine).Padding(0, 1).Width(w - 2).Height(h - 2)
	switch pos {
	case "left":
		b.TopRight, b.BottomRight = "┬", "┴"
		st = st.Border(b).BorderRight(false).Width(w - 1)
	case "mid":
		b.TopLeft, b.BottomLeft, b.TopRight, b.BottomRight = "┬", "┴", "┬", "┴"
		st = st.Border(b).BorderRight(false).Width(w - 1)
	case "right":
		b.TopLeft, b.BottomLeft = "┬", "┴"
		st = st.Border(b)
	}
	// Cut the body to the column so a long line never stretches it.
	lines := strings.Split(body, "\n")
	for i, l := range lines {
		lines[i] = ellipsis(l, w-4)
	}
	if len(lines) > h-2 {
		lines = lines[:h-2]
	}
	return st.Render(strings.Join(lines, "\n"))
}

// kv is one "key  value" line of a detail column, wrapped to w.
func kv(k string, v string, w int, style lipgloss.Style) []string {
	const keyW = 10
	var out []string
	for i, l := range wrap(v, max(10, w-keyW)) {
		key := ""
		if i == 0 {
			key = k
		}
		out = append(out, sDim.Render(padRight(key, keyW))+style.Render(l))
	}
	return out
}

func padRight(s string, n int) string {
	if w := lipgloss.Width(s); w < n {
		return s + strings.Repeat(" ", n-w)
	}
	return s
}
