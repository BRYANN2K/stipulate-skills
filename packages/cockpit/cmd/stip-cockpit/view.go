package main

import (
	"fmt"
	"path/filepath"
	"strings"

	"github.com/charmbracelet/lipgloss"
)

const headerLines, footerLines = 4, 3

func (a *app) View() string {
	w, h := a.w, a.h
	if w == 0 {
		return ""
	}
	if w < 70 || h < 16 {
		return paintBG(sAmber.Render(fmt.Sprintf("The cockpit needs at least 70×16 (now %d×%d).", w, h)), w)
	}
	body := h - headerLines - footerLines
	lines := a.header(w)
	var main []string
	switch {
	case a.help:
		main = helpLines()
	case a.m == nil && a.err != "":
		main = append([]string{"", sRed.Render("  " + a.err)}, sDim.Render("  ctrl+r retries · q quits"))
	case a.m == nil:
		main = []string{"", sDim.Render("  " + spinFrames[a.frame%len(spinFrames)] + " reading the project…")}
	default:
		switch a.screen {
		case scrNeeds:
			main = a.viewNeeds(w, body)
		case scrSpecs:
			main = a.viewSpecs(w, body)
		case scrSpec:
			main = a.viewSpec(w, body)
		case scrPR:
			main = a.viewPR(w, body)
		case scrLive:
			main = a.viewLive(w, body)
		}
	}
	for len(main) < body {
		main = append(main, "")
	}
	for i := range main[:body] {
		main[i] = ellipsis(main[i], w)
	}
	lines = append(lines, main[:body]...)
	lines = append(lines, a.footer(w)...)
	return paintBG(strings.Join(lines, "\n"), w)
}

// ---------- frame -------------------------------------------------------------

func (a *app) header(w int) []string {
	left := sViolet.Render("◆ ") + sBold.Render("stip cockpit")
	right := ""
	if a.m != nil {
		left += sDim.Render("  "+a.m.Project+" › ") + sSoft.Render(a.m.Base)
		run := sDim.Render("○ " + a.m.Run.Label)
		switch a.m.Run.State {
		case "running":
			run = sAmber.Render(spinFrames[a.frame%len(spinFrames)] + " " + a.m.Run.Label)
		case "interrupted":
			run = sRed.Render("! " + a.m.Run.Label)
		}
		right = run + sDim.Render(fmt.Sprintf(" · $%.2f", a.m.Cost))
		if n := len(a.m.NeedsYou); n > 0 {
			right += sDim.Render(" · ") + sAmber.Render(fmt.Sprintf("%d need you", n))
		}
	}
	tabs := " "
	for i, name := range screenNames {
		label := fmt.Sprintf(" %d %s ", i+1, name)
		if screen(i) == a.screen {
			tabs += sTab.Render(label)
		} else {
			tabs += sDim.Render(label)
		}
		tabs += " "
	}
	if a.focus != "" {
		tabs += sDim.Render("  · ") + sSoft.Render(a.focus)
	}
	project := ""
	if a.m != nil {
		project = " " + sDim.Render("Project ") + stacked(a.m.MergedProgress, a.m.Progress, 30) +
			sDim.Render(fmt.Sprintf("  %d %% proven · %d %% merged · criteria %d/%d · specs %d/%d merged",
				pct(a.m.Progress), pct(a.m.MergedProgress), a.m.Passing, a.m.Total, a.m.Merged, a.m.Count))
	}
	return []string{spread(left, right, w), spread(tabs, sDim.Render("? help"), w), project,
		sFaint.Render(strings.Repeat("─", w))}
}

func (a *app) footer(w int) []string {
	keys := map[screen][]string{
		scrNeeds: {"↑↓", "select", "enter", "open", "a", "answer", "2", "all specs"},
		scrSpecs: {"↑↓", "select", "enter", "open", "l", "live", "1", "needs you"},
		scrSpec:  {"tab", "contract ↔ tests", "↑↓ G", "read", "a", "approve", "e", "edit", "p", "PR"},
		scrPR:    {"d", "diff", "o", "PR", "t", "try", "m", "merge", "r", "reject", "c", "contract", "l", "live"},
		scrLive:  {"↑↓", "scroll", "G", "follow", "w", "wrap", "esc", "back"},
	}[a.screen]
	first := hints(keys...)
	if a.inputFor != "" {
		first = " " + sAmber.Render(a.input.Placeholder) + "  " + a.input.View() + sDim.Render("   enter send · esc cancel")
	}
	status := ""
	if a.lastCmd != "" {
		status = sDim.Render("runs: ") + sSoft.Render(a.lastCmd)
	}
	if a.lastOut != "" {
		style := sGreen
		if !a.lastOK {
			style = sAmber
		}
		if a.busy {
			style = sDim
		}
		if status != "" {
			status += sDim.Render(" → ")
		}
		status += style.Render(a.lastOut)
	}
	if a.err != "" && a.m != nil {
		status = sRed.Render(a.err)
	}
	version := ""
	if a.m != nil {
		version = sDim.Render(fmt.Sprintf("stip %s · schema %d", a.m.Engine, a.m.SchemaVersion))
	}
	return []string{sFaint.Render(strings.Repeat("─", w)), spread(first, "", w), spread(" "+status, version, w-1) + " "}
}

// ---------- Needs you ------------------------------------------------------------

var needGlyph = map[string]string{
	"question": sAmber.Render("?"), "review": sViolet.Render("◆"), "unproven": sRed.Render("!"),
	"changed": sRed.Render("!"), "approve": sBlue.Render("○"), "error": sRed.Render("✖"), "warning": sAmber.Render("⚠"),
}

var needAction = map[string]string{
	"question": "a answer · enter open", "review": "enter review", "unproven": "enter decide",
	"changed": "enter re-read", "approve": "enter read", "error": "enter open", "warning": "enter open",
}

func (a *app) viewNeeds(w, h int) []string {
	out := []string{" " + sTitle.Render("NEEDS YOU") + sDim.Render(fmt.Sprintf(" · %d", len(a.m.NeedsYou)))}
	if len(a.m.NeedsYou) == 0 {
		out = append(out, sDim.Render("   Nothing waits for you. The engine works; specs land here when they need you."))
	}
	for i, n := range a.m.NeedsYou {
		text := n.Text
		if n.Kind == "question" {
			text = "« " + text + " »"
		}
		action := needAction[n.Kind]
		line := fmt.Sprintf("%s %s %s  %s", needGlyph[n.Kind], sText.Render(pad(n.ID, 24)),
			colourKind(n.Kind).Render(pad(n.Kind, 9)), sSoft.Render(truncate(text, w-62)))
		line = spread(line, sDim.Render(action), w-2)
		if i == a.needSel {
			out = append(out, sel(w, sViolet.Render("❯ ")+line))
		} else {
			out = append(out, "  "+line)
		}
	}
	out = append(out, "", " "+sTitle.Render("SPECS"))
	rest := h - len(out) - 1
	specs := a.m.Specs
	if rest < len(specs) {
		specs = specs[:max(0, rest)]
	}
	for _, s := range specs {
		out = append(out, "  "+specRow(s, w-2))
	}
	if len(a.m.Specs) == 0 && len(a.m.Drafts) == 0 {
		out = append(out, sDim.Render("   No spec yet: start with /stip-define in your coding client."))
	}
	if room := h - len(out) - 2; room > 0 && len(a.m.Events) > 0 {
		out = append(out, "", " "+sTitle.Render("EVENTS"))
		for _, e := range a.m.Events[:min(room, len(a.m.Events))] {
			out = append(out, "  "+eventLine(e, w-2))
		}
	}
	return out
}

func colourKind(kind string) lipgloss.Style {
	switch kind {
	case "question", "warning":
		return sAmber
	case "review":
		return sViolet
	case "approve":
		return sBlue
	}
	return sRed
}

func specRow(s Spec, w int) string {
	tries := ""
	if s.MaxAttempts > 0 && s.Status != "approved" && s.Status != "merged" && s.Status != "changed" {
		tries = fmt.Sprintf("try %d/%d", s.Attempts, s.MaxAttempts)
	}
	crit := sDim.Render("no AC listed      ")
	if s.Total > 0 {
		crit = bar(float64(s.Passing)/float64(s.Total), 8) + sDim.Render(" "+pad(fmt.Sprintf("%d/%d AC", s.Passing, s.Total), 9))
	}
	cost := ""
	if s.Cost > 0 {
		cost = fmt.Sprintf("$%.2f", s.Cost)
	}
	elapsed := ""
	if s.Elapsed != nil {
		elapsed = duration(*s.Elapsed)
	}
	detail := s.Detail
	style := sDim
	if s.Live.Activity != "" {
		detail, style = s.Live.Activity, sSoft
	}
	if s.Warning != "" {
		style = sAmber
	}
	head := colour(s.Colour).Render(s.Glyph) + " " + sText.Render(pad(s.ID, 24)) + " " +
		colour(s.Colour).Render(pad(s.Label, 8)) + " " + sDim.Render(pad(tries, 9)) + " " + crit + " " +
		sDim.Render(fmt.Sprintf("%6s %6s", cost, elapsed)) + "  "
	return head + style.Render(truncate(detail, w-lipgloss.Width(head)))
}

func eventLine(e Event, w int) string {
	at := e.At
	if len(at) >= 16 {
		at = at[11:16]
	}
	return sFaint.Render(at) + "  " + sDim.Render(pad(e.ID, 24)) + " " + sSoft.Render(truncate(e.Event, w-34))
}

// ---------- Specs -------------------------------------------------------------------

func (a *app) viewSpecs(w, h int) []string {
	out := []string{" " + sTitle.Render("SPECS") + sDim.Render(fmt.Sprintf(" · %d approved · %d drafts", len(a.m.Specs), len(a.m.Drafts)))}
	rows := a.rows()
	if len(rows) == 0 {
		return append(out, sDim.Render("   No spec yet: start with /stip-define in your coding client."))
	}
	listH := max(3, min(len(rows), h-12))
	start := max(0, min(a.specSel-listH/2, len(rows)-listH))
	for i := start; i < min(len(rows), start+listH); i++ {
		var line string
		if s := a.m.spec(rows[i]); s != nil {
			line = specRow(*s, w-2)
		} else if d := a.m.draft(rows[i]); d != nil {
			note := fmt.Sprintf("%d AC · waits for your approval", len(d.Criteria))
			if len(d.Questions) > 0 {
				note = fmt.Sprintf("%d open question(s)", len(d.Questions))
			}
			if d.Rejected != "" {
				note = "sent back: " + d.Rejected
			}
			line = sBlue.Render("○") + " " + sText.Render(pad(d.ID, 24)) + " " + sBlue.Render(pad("draft", 8)) + " " +
				sDim.Render(truncate(note, w-40))
		}
		if i == a.specSel {
			out = append(out, sel(w, sViolet.Render("❯ ")+line))
		} else {
			out = append(out, "  "+line)
		}
	}
	id := rows[a.specSel]
	out = append(out, "", " "+sFaint.Render(strings.Repeat("─", w-2)))
	if s := a.m.spec(id); s != nil {
		out = append(out, a.specDetail(*s, w)...)
	} else if d := a.m.draft(id); d != nil {
		out = append(out, " "+sBold.Render(d.ID)+sDim.Render(" · "+d.Title))
		for _, c := range d.Criteria {
			out = append(out, "   "+sFaint.Render("·")+" "+sSoft.Render(truncate(c.ID+" "+c.Text, w-6)))
		}
		for _, q := range d.Questions {
			out = append(out, "   "+sAmber.Render("? ")+sSoft.Render(truncate(q, w-6)))
		}
	}
	return out
}

func (a *app) specDetail(s Spec, w int) []string {
	stages := []string{"approved", "build", "review", "PR", "merged"}
	pipe := " "
	for i, name := range stages {
		if i > 0 {
			if i <= s.Stage {
				pipe += sViolet.Render(" ━━ ")
			} else {
				pipe += sFaint.Render(" ── ")
			}
		}
		if i <= s.Stage {
			pipe += sSoft.Render(name)
		} else {
			pipe += sDim.Render(name)
		}
	}
	out := []string{" " + sBold.Render(s.ID) + sDim.Render(" · "+s.Title), pipe}
	col := (w - 4) / 2
	for i := 0; i < len(s.Criteria); i += 2 {
		line := "  "
		for _, c := range s.Criteria[i:min(i+2, len(s.Criteria))] {
			line += critMark(c) + " " + sSoft.Render(pad(c.ID+" "+c.Text, col-3))
		}
		out = append(out, line)
	}
	if s.Live.Activity != "" {
		out = append(out, "  "+sAmber.Render(spinFrames[a.frame%len(spinFrames)])+sDim.Render(" agent: ")+sSoft.Render(truncate(s.Live.Activity, w-14)))
	}
	if s.Warning != "" {
		out = append(out, "  "+sAmber.Render(truncate(s.Warning, w-4)))
	}
	if n := len(s.Decisions); n > 0 {
		d := s.Decisions[n-1]
		out = append(out, "  "+sDim.Render(fmt.Sprintf("Decisions %d · last: ", n))+sSoft.Render(truncate(d.Decision+" ("+d.Why+")", w-30)))
	}
	if s.Review.Verdict != "" {
		out = append(out, "  "+sDim.Render("Review: ")+sSoft.Render(s.Review.Verdict+" · "+s.Findings)+sDim.Render(fixNote(s.Review)))
	}
	return out
}

func critMark(c Criterion) string {
	switch {
	case c.OK:
		return sGreen.Render("✓")
	case c.Known:
		return sRed.Render("✗")
	}
	return sFaint.Render("·")
}

func fixNote(r Review) string {
	if r.Fixed {
		return " · fixed in one round"
	}
	if r.Undone != "" {
		return " · fix undone, " + r.Undone
	}
	return ""
}

// ---------- Spec: the contract and its tests ------------------------------------------

func (a *app) viewSpec(w, h int) []string {
	id, title, status, inputs := a.focus, "", "", []string(nil)
	if s := a.m.spec(id); s != nil {
		title, status, inputs = s.Title, colour(s.Colour).Render(s.Label), s.Inputs
	} else if d := a.m.draft(id); d != nil {
		title, status, inputs = d.Title, sBlue.Render("draft"), d.Inputs
	}
	approve := sDim.Render("a approve: nothing to approve")
	if a.approvable(id) {
		if a.readL && a.readR {
			approve = sGreen.Render("a approve: ready")
		} else {
			approve = sAmber.Render("a approve: read both to the end")
		}
	}
	out := []string{spread(" "+sBold.Render(id)+sDim.Render(" · "+title+" · ")+status, approve, w-1)}
	cites := sDim.Render(" Cites: none")
	if len(inputs) > 0 {
		cites = sDim.Render(" Cites: ") + sSoft.Render(strings.Join(inputs, ", "))
	}
	out = append(out, cites, "")
	colW := (w - 3) / 2
	bodyH := h - len(out) - 1
	l := a.left.view(a.contract, colW, bodyH)
	r := a.right.view(a.tests, colW, bodyH)
	a.readL = a.readL || a.left.offset >= a.left.maxOffset()
	a.readR = a.readR || a.right.offset >= a.right.maxOffset()
	out = append(out, paneTitle("CONTRACT  "+filepath.Base(a.contractPath(id)), a.readL, a.pane == 0, colW)+" "+
		paneTitle("TESTS", a.readR, a.pane == 1, colW))
	for i := 0; i < bodyH; i++ {
		out = append(out, " "+padStyled(l[i], colW)+sFaint.Render("│")+padStyled(r[i], colW))
	}
	return out
}

func paneTitle(name string, read, focused bool, w int) string {
	mark := sDim.Render("  not read to the end")
	if read {
		mark = sGreen.Render("  ✓ read")
	}
	style := sDim
	if focused {
		style = sViolet
	}
	return " " + padStyled(style.Render(name)+mark, w)
}

func padStyled(s string, w int) string {
	s = ellipsis(s, w)
	if n := w - lipgloss.Width(s); n > 0 {
		s += strings.Repeat(" ", n)
	}
	return s
}

// ---------- PR: the evidence, the review, the try kit ------------------------------------

func (a *app) viewPR(w, h int) []string {
	s := a.spec()
	if s == nil {
		return []string{"", sDim.Render("  " + a.focus + " has no PR: it is a draft. 3 shows its contract.")}
	}
	var body []string
	add := func(lines ...string) { body = append(body, lines...) }
	verdict := sGreen.Render("proven")
	if !s.Proven {
		verdict = sRed.Render("NOT PROVEN") + sDim.Render(": "+s.UnprovenReason)
	}
	if s.Status != "pr" && s.Status != "merged" {
		verdict = colour(s.Colour).Render(s.Label) + sDim.Render(" · "+s.Detail)
	}
	add(" "+sBold.Render(s.ID)+sDim.Render(" · "+s.Title), " "+verdict+sDim.Render(fmt.Sprintf(" · %d/%d AC · try %d/%d · $%.2f · %d lines",
		s.Passing, s.Total, s.Attempts, s.MaxAttempts, s.Cost, s.DiffLines)))
	if s.PR != "" {
		add(" " + sDim.Render("PR: ") + sBlue.Render(s.PR))
	}
	if s.Question != "" && s.Status == "parked" {
		add("", " "+sAmber.Render("? "+s.Question)+sDim.Render("   a answers"))
	}
	if s.Error != "" && s.Status == "error" {
		add("", " "+sRed.Render("✖ "+s.Error))
	}
	add("", " "+sTitle.Render("CRITERIA")+sDim.Render(" · the engine's evidence on the last commit"))
	for _, c := range s.Criteria {
		for i, line := range wrap(c.ID+" "+c.Text, w-6) {
			if i == 0 {
				add("  " + critMark(c) + " " + sSoft.Render(line))
			} else {
				add("    " + sSoft.Render(line))
			}
		}
	}
	if !s.Proven && strings.TrimSpace(s.AcceptanceTail) != "" {
		add("", " "+sTitle.Render("LAST TEST OUTPUT"))
		lines := strings.Split(strings.TrimRight(s.AcceptanceTail, "\n"), "\n")
		for _, l := range lines[max(0, len(lines)-15):] {
			add("  " + sDim.Render(l))
		}
	}
	add("", " "+sTitle.Render("REVIEW")+sDim.Render(" · a fresh reviewer on another model"))
	if s.Review.Verdict == "" {
		add("  " + sDim.Render("not reviewed yet"))
	} else {
		add("  " + sSoft.Render(s.Review.Verdict+" · "+s.Findings) + sDim.Render(fixNote(s.Review)))
		for _, f := range s.Review.Findings {
			sev := sDim
			if f.Severity == "high" || f.Severity == "medium" {
				sev = sAmber
			}
			add("  " + sev.Render("["+f.Severity+"] ") + sSoft.Render(truncate(f.Where+": "+f.Problem, w-16)))
		}
	}
	if len(s.Decisions) > 0 {
		add("", " "+sTitle.Render("DECISIONS")+sDim.Render(" · what the builders chose alone"))
		for _, d := range s.Decisions {
			add("  " + sFaint.Render("·") + " " + sSoft.Render(truncate(d.Decision, w/2)) + sDim.Render(" — "+truncate(d.Why, w/2-8)))
		}
	}
	add("", " "+sTitle.Render("TRY IT")+sDim.Render(" · t runs it here"))
	if s.Try.Command == "" {
		add("  " + sDim.Render("no try kit in spec.json"))
	} else {
		state := sAmber.Render("not tried yet")
		if s.tried() {
			state = sGreen.Render("✓ tried")
		}
		add("  " + sSoft.Render("$ "+s.Try.Command) + "  " + state)
		for i, sc := range s.Try.Scenarios {
			add("  " + sDim.Render(fmt.Sprintf("%d. ", i+1)) + sSoft.Render(truncate(sc, w-8)))
		}
	}
	if len(s.Inputs) > 0 || s.Warning != "" {
		add("", " "+sTitle.Render("PROJECT INPUTS")+sDim.Render(" · cited by the spec"))
		if len(s.Inputs) > 0 {
			add("  " + sSoft.Render(strings.Join(s.Inputs, ", ")))
		}
		if s.Warning != "" {
			add("  " + sAmber.Render(s.Warning))
		}
	}
	if len(s.History) > 0 {
		add("", " "+sTitle.Render("HISTORY"))
		for _, e := range s.History[max(0, len(s.History)-8):] {
			add("  " + eventLine(Event{At: e.At, ID: s.ID, Event: e.Event}, w-2))
		}
	}
	return a.prScroll.view(body, w, h)
}

// ---------- Live: the agent's log -------------------------------------------------

func (a *app) viewLive(w, h int) []string {
	s := a.spec()
	head := " " + sBold.Render(a.focus)
	if s != nil {
		if s.Live.Activity != "" {
			head += "  " + sAmber.Render(spinFrames[a.frame%len(spinFrames)]) + sDim.Render(" "+s.Live.Step+" · ") + sSoft.Render(s.Live.Activity)
		} else {
			head += sDim.Render(" · " + s.Label + " · no agent at work · the latest step below")
		}
	}
	out := []string{head, ""}
	lines := make([]string, 0, len(a.logLines))
	for _, l := range a.logLines {
		switch {
		case strings.HasPrefix(l, "[tool]"):
			lines = append(lines, sBlue.Render("›")+sDim.Render(strings.TrimPrefix(l, "[tool]")))
		case strings.HasPrefix(l, "[assistant]"):
			lines = append(lines, sText.Render(strings.TrimSpace(strings.TrimPrefix(l, "[assistant]"))))
		case strings.HasPrefix(l, "[result]"):
			lines = append(lines, sGreen.Render("✓")+sSoft.Render(strings.TrimPrefix(l, "[result]")))
		case strings.HasPrefix(l, "[meta]"):
			lines = append(lines, sFaint.Render(l))
		default:
			lines = append(lines, sSoft.Render(l))
		}
	}
	if len(lines) == 0 {
		lines = []string{sDim.Render("reading the log…")}
	}
	return append(out, a.logScroll.view(lines, w-2, h-len(out))...)
}

// ---------- help ----------------------------------------------------------------------

func helpLines() []string {
	rows := [][2]string{
		{"1 … 5", "Needs you, Specs, Spec, PR, Live"},
		{"enter", "open the selected item where it is settled"},
		{"a", "answer a parked question · approve a draft (after reading it to the end)"},
		{"tab", "switch between the contract and its tests"},
		{"d / o / t", "the PR's diff · open the PR · try it here"},
		{"m / r", "merge (after a try, or with a reason) · send back to its contract"},
		{"e", "edit the contract in $EDITOR"},
		{"ctrl+r", "read the project again"},
		{"esc", "back to Needs you"},
		{"q", "quit"},
	}
	out := []string{"", " " + sTitle.Render("KEYS"), ""}
	for _, r := range rows {
		out = append(out, "  "+sSoft.Render(pad(r[0], 12))+sDim.Render(r[1]))
	}
	return append(out, "", sDim.Render("  Every action is a stip.py command, shown at the bottom: what you do here, you can do in a terminal."),
		sDim.Render("  Any key closes this help."))
}

// ---------- helpers ---------------------------------------------------------------------

// spread puts left and right on one line of width w.
func spread(left, right string, w int) string {
	gap := w - lipgloss.Width(left) - lipgloss.Width(right)
	if gap < 1 {
		return ellipsis(left, max(1, w-lipgloss.Width(right)-1)) + " " + right
	}
	return left + strings.Repeat(" ", gap) + right
}

func pct(f float64) int { return int(clamp(f)*100 + 0.5) }

func duration(seconds float64) string {
	s := int(seconds)
	if s < 0 {
		return ""
	}
	if s < 3600 {
		return fmt.Sprintf("%d:%02d", s/60, s%60)
	}
	return fmt.Sprintf("%dh%02d", s/3600, (s%3600)/60)
}
