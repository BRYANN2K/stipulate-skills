package main

import (
	"regexp"
	"strings"

	"github.com/charmbracelet/lipgloss"
)

// The help explains the current screen without leaving it: a box drawn over
// the screen, which stays behind it, dimmed to faint. h or esc closes it.

// helpLines is the help of a screen, or nil when it has none yet. Each line
// fits in 72 cells, so the box fits the smallest terminal.
func helpLines(scr screen) []string {
	if scr != scrHome {
		return nil
	}
	title := func(s string) string { return sBold.Render(s) }
	row := func(k, v string) string { return "  " + sSoft.Render(padRight(k, 12)) + sDim.Render(v) }
	sign := func(g lipgloss.Style, s, v string) string { return "  " + g.Render(s) + "  " + sDim.Render(v) }
	return []string{
		title("Help") + sDim.Render(" · the home: what waits for you, and how to open it"),
		"",
		title("The list"),
		row("NEEDS YOU", "what waits for you, in the engine's order: its reason,"),
		row("", "its PR. Then BUILDING (a build's step, a PR's running"),
		row("", "CI), WAITING (what it waits for), DRAFTS and MERGED."),
		row("", "The right column details the selected spec."),
		"",
		title("The signs"),
		sign(sGreen, "✓", "proven, ok: a criterion, the CI, a try with every check ok"),
		sign(sRed, "✗", "failed: a criterion, a red CI, an error, a failed try check"),
		sign(sViolet, "◆", "a PR to review") + "     " + sFaint.Render("·") + "  " + sDim.Render("waiting, or not tried yet"),
		sign(sText, "❯", "the cursor") + "         " + sAmber.Render(spinFrames[0]) + "  " + sDim.Render("work in progress"),
		sign(sAmber, "?", "a question") + "         " + sRed.Render("!") + "  " + sDim.Render("a PR not proven, a changed spec"),
		sign(sBlue, "○", "a draft, or ready") + "  " + sBlue.Render("↻") + "  " + sDim.Render("a build to resume"),
		"",
		title("The header"),
		row("41 %", "the share of acceptance criteria proven by the engine;"),
		row("", "then the share already merged."),
		row("$ · tokens", "the cost of every spec, then their tokens: what was read"),
		row("", "(in), written (out), and read again from the cache."),
		row("", "186k is thousands, 2.41M millions."),
		"",
		title("Keys"),
		row("enter", "open the spec where it is settled"),
		row("c p l", "its contract · its PR · its live log"),
		row("a d t", "answer its question · show its diff · run its try"),
		row("m r", "merge its PR · send it back to its contract"),
		row("↑↓", "move through every group (h is the help)"),
		row("h esc", "close this help") + sDim.Render("  ·  ") + sSoft.Render("ctrl+r") + sDim.Render(" read again  ·  ") + sSoft.Render("q") + sDim.Render(" quit"),
	}
}

var ansiRE = regexp.MustCompile(`\x1b\[[0-9;?]*[A-Za-z]`)

// overlay draws the box over the screen: the screen loses its colours for
// faint, and the box sits in its middle. Both keep their size.
func overlay(view, box string, w int) string {
	bg := strings.Split(view, "\n")
	fg := strings.Split(box, "\n")
	bw := 0
	for _, l := range fg {
		bw = max(bw, lipgloss.Width(l))
	}
	x := max(0, (w-bw)/2)
	y := max(0, (len(bg)-len(fg))/2)
	for i, l := range bg {
		l = ansiRE.ReplaceAllString(l, "")
		if j := i - y; j >= 0 && j < len(fg) {
			pad := strings.Repeat(" ", bw-lipgloss.Width(fg[j]))
			bg[i] = sFaint.Render(cells(l, 0, x)) + fg[j] + pad + sFaint.Render(strings.TrimRight(cells(l, x+bw, w), " "))
		} else {
			bg[i] = sFaint.Render(l)
		}
	}
	return strings.Join(bg, "\n")
}

// cells is the part of a plain line between two columns, padded with spaces
// so that what follows it stays in its column.
func cells(s string, from, to int) string {
	var b strings.Builder
	col := 0
	for _, r := range s {
		rw := lipgloss.Width(string(r))
		if col >= from && col+rw <= to {
			b.WriteRune(r)
		} else if col < to && col+rw > from {
			b.WriteString(strings.Repeat(" ", min(col+rw, to)-max(col, from))) // a wide rune cut in two
		}
		col += rw
	}
	if col < from {
		col = from
	}
	if col < to {
		b.WriteString(strings.Repeat(" ", to-col))
	}
	return b.String()
}

// withHelp draws the screen's help over a fitted view, when it is open.
func (m model) withHelp(view string) string {
	lines := helpLines(m.scr)
	switch {
	case m.scr == scrSpec && m.m != nil:
		lines = contractHelp(m.m.contract(m.spec.id).rev != nil)
	case m.scr == scrPR && m.m != nil:
		s := m.m.spec(m.pr.id)
		lines = prHelp(s != nil && s.heldBack() != "")
	}
	if !m.help || lines == nil {
		return view
	}
	if room := m.h - 2; len(lines) > room { // a short terminal: keep the first lines
		lines = lines[:max(1, room)]
	}
	return overlay(view, box(min(m.w-2, 76), strings.Join(lines, "\n")), m.w)
}
