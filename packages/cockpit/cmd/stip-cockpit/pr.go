package main

import (
	"fmt"
	"strings"

	tea "github.com/charmbracelet/bubbletea"
	"github.com/charmbracelet/lipgloss"
)

// ---------- PR: the engine's evidence on the left, your try checklist on the right ----------

// prNarrow is the width under which the PR screen shows one column.
const prNarrow = 100

// prModel is the PR screen of one spec: the left column scrolls, the right
// one holds a cursor on a try scenario. Under prNarrow columns the two are
// one scrolling column, the checklist first.
type prModel struct {
	id     string
	scroll scroller
	cur    int  // the selected scenario, from 0
	reveal bool // one column: bring the selected scenario back into view
}

func (p *prModel) load(id string) {
	if p.id != id {
		*p = prModel{id: id}
	}
}

// selected is the scenario under the cursor, kept inside the list.
func (p *prModel) selected(checks []TryCheck) (TryCheck, bool) {
	if len(checks) == 0 {
		return TryCheck{}, false
	}
	p.cur = max(0, min(p.cur, len(checks)-1))
	return checks[p.cur], true
}

func (m model) updatePR(msg tea.Msg) (tea.Model, tea.Cmd) {
	if m.updateNote(msg) {
		return m, nil
	}
	p := m.pr
	s := m.m.spec(p.id)
	switch msg := msg.(type) {
	case tea.MouseMsg:
		p.scroll.mouse(msg)
		return m, nil
	case tea.KeyMsg:
		k := msg.String()
		switch k {
		case "esc":
			m.scr = scrHome
			return m, nil
		case "h":
			m.help = true
			return m, nil
		}
		if s == nil {
			return m, nil
		}
		checks := s.Try.list()
		switch k {
		case "up", "k":
			p.cur, p.reveal = max(0, p.cur-1), true
			return m, nil
		case "down", "j":
			p.cur, p.reveal = max(0, min(len(checks)-1, p.cur+1)), true
			return m, nil
		case "enter":
			return m, m.try(s)
		case " ":
			c, ok := p.selected(checks)
			if !ok {
				return m, m.say("No try scenario to check.", false)
			}
			return m, m.engineRun(bgRunMsg{back: scrPR, quiet: true}, "try", s.ID, "--ok", itoa(c.N))
		case "x":
			c, ok := p.selected(checks)
			if !ok {
				return m, m.say("No try scenario to check.", false)
			}
			m.ask = newAsk("failed", s.ID, fmt.Sprintf("What failed in scenario %d? Your note goes back with it.", c.N))
			m.ask.line = c.N
			return m, nil
		case "d":
			return m, m.diff(s)
		case "o":
			if s.heldBack() != "" {
				return m.openAnyway(s), nil // it has no PR yet
			}
			return m, m.openPR(s)
		case "m":
			return m.merge(s)
		case "r":
			if s.Status != "merged" && s.Status != "rejected" {
				return m.reject(s.ID)
			}
			return m, nil
		case "a":
			if s.Status == "parked" {
				return m.answer(s), nil
			}
			return m, nil
		case "s":
			return m.asIs(s), nil
		case "c":
			return m.open(s.ID, "contract")
		case "l":
			return m.open(s.ID, "live")
		}
		p.scroll.key(k, false) // the arrows belong to the checklist
	}
	return m, nil
}

// prFacts is the crumb's right part: `PR #8 · 517 lines · try 1/6 · $2.56 ·
// 612k in · 41k out`. A fact the engine does not print is left out.
func prFacts(s *Spec) string {
	var parts []string
	switch {
	case strings.HasPrefix(s.PRLabel, "#"):
		parts = append(parts, sText.Render("PR "+s.PRLabel))
	case s.PRLabel != "":
		parts = append(parts, sText.Render(s.PRLabel))
	case s.PR == "":
		parts = append(parts, sDim.Render("no PR yet"))
	}
	if s.DiffLines > 0 {
		parts = append(parts, sDim.Render(fmt.Sprintf("%d lines", s.DiffLines)))
	}
	parts = append(parts, sDim.Render(fmt.Sprintf("try %d/%d", s.Attempts, s.MaxAttempts)), sDim.Render(fmt.Sprintf("$%.2f", s.Cost)))
	if s.Tokens != nil {
		parts = append(parts, tokenPart(s.Tokens.In, "in"), tokenPart(s.Tokens.Out, "out"))
	}
	return strings.Join(parts, sDim.Render(" · "))
}

func (m model) viewPR() string {
	p := m.pr
	w := m.w
	s := m.m.spec(p.id)
	var b strings.Builder
	if s == nil {
		b.WriteString(header(w, crumb("stip", p.id, "PR"), "") + "\n\n  " + sDim.Render(p.id+" is not built yet.") + "\n")
		b.WriteString(keyBar(w, "back", "esc", "back") + "\n" + m.statusLine())
		return b.String()
	}
	left := crumb("stip", s.ID, "PR")
	switch { // what a proven PR is not, before its title
	case s.heldBack() != "":
		left += "  " + sAmber.Render("held back: no pull request")
	case s.Status == "parked":
		left += "  " + sAmber.Render("parked: a question waits for you")
	case s.Status != "pr" && s.Status != "merged":
		_, label := statusMark(m, s)
		left += "  " + label
	case !s.Proven:
		left += "  " + sRed.Render("NOT PROVEN")
	}
	b.WriteString(header(w, left+"  "+sDim.Render(s.Title), prFacts(s)) + "\n")
	bodyH := m.h - 3
	if m.ask != nil {
		bodyH -= m.askH()
	}
	bodyH = max(6, bodyH)
	if w < prNarrow {
		b.WriteString(col(w, bodyH, strings.Join(p.oneColumn(m, s, w-4, bodyH-2), "\n"), "") + "\n")
	} else {
		p.reveal = false
		sideW := max(38, min(72, w*42/100))
		mainW := w - sideW
		body := p.scroll.view(m.prMain(s, mainW-6), mainW-5, bodyH-2)
		side := p.side(s, m.m.Base, sideW-4, bodyH-2)
		b.WriteString(lipgloss.JoinHorizontal(lipgloss.Top,
			col(mainW, bodyH, strings.Join(body, "\n"), "left"),
			col(sideW, bodyH, strings.Join(side, "\n"), "right")) + "\n")
	}
	if m.ask != nil {
		b.WriteString(m.askBox() + "\n")
	} else {
		keys := []string{"↑↓", "check", "enter", "run", "space", "ok", "x", "failed"}
		if s.heldBack() != "" {
			keys = append(heldKeys(s), keys...)
		} else {
			keys = append(keys, "m", "merge")
			if s.Status == "parked" {
				keys = append([]string{"a", "answer"}, keys...)
			}
		}
		keys = append(keys, "r", "send back", "d", "diff", "esc", "back", "h", "help")
		b.WriteString(keyBar(w, "back", keys...) + "\n")
	}
	b.WriteString(m.statusLine())
	return b.String()
}

// oneColumn is the narrow PR screen, w cells by h lines: TRY IT and DECIDE,
// then the engine's sections, in one scroller. After an arrow the selected
// scenario is brought back into view; pgup and pgdn scroll freely.
func (p *prModel) oneColumn(m model, s *Spec, w, h int) []string {
	title, list, from, to := p.sideLines(s, m.m.Base, w)
	lines := append([]string{title, ""}, list...)
	lines = append(lines, "")
	lines = append(lines, m.prMain(s, w)...)
	if p.reveal {
		p.reveal = false
		from, to = from+2, to+2 // after the title and its blank line
		if to > from {
			inner := h
			if len(lines) > h {
				inner = max(1, h-2) // the scroller's two indicator lines
			}
			off := p.scroll.offset
			if p.scroll.follow {
				off = max(0, len(lines)-inner)
			}
			if to > off+inner {
				off = to - inner
			}
			if from < off {
				off = from
			}
			if from == 2 { // the first scenario: its title comes with it
				off = 0
			}
			p.scroll.offset, p.scroll.follow = off, false
		}
	}
	return p.scroll.view(lines, w, h)
}

func section(name, note string) string {
	return sDim.Render(name) + sFaint.Render("  "+note)
}

// prMain is the left column: what the engine proved, the CI, the review and
// what the builder decided alone, then where the PR comes from.
func (m model) prMain(s *Spec, w int) []string {
	var out []string
	add := func(l ...string) { out = append(out, l...) }
	// Refused criteria: the CRITERIA CHECK block says the same. Red tests: the question holds the end of their output.
	if s.Status == "parked" && s.Question != "" && s.heldBack() != "criteria" {
		who := "the builder parked; a answers"
		if s.heldBack() != "" {
			who = "the engine held it back; a answers"
		}
		add(section("QUESTION", who))
		for _, l := range renderMarkdown(s.Question, w, sAmber) {
			add(l)
		}
		add("")
	}
	if s.Status == "error" && s.Error != "" {
		add(section("ERROR", ""))
		for _, l := range wrap(s.Error, w) {
			add(sRed.Render(l))
		}
		add("")
	}
	if !s.Proven && s.UnprovenReason != "" && s.heldBack() == "" {
		add(sRed.Render("Not proven: ")+sSoft.Render(s.UnprovenReason), "")
	}
	if check := checkLines(s.Check, w); check != nil {
		add(check...)
		add("")
	}
	add(section("PROVEN BY THE ENGINE", "on the last commit"))
	idW := 0
	for _, c := range s.Criteria {
		idW = max(idW, lipgloss.Width(c.ID))
	}
	for _, c := range s.Criteria {
		for i, l := range wrap(c.name(), max(10, w-idW-4)) {
			lead := strings.Repeat(" ", idW+4)
			if i == 0 {
				lead = critSign(c) + " " + sDim.Render(padRight(c.ID, idW)) + "  "
			}
			add(lead + sText.Render(l))
		}
	}
	if len(s.Criteria) == 0 {
		add(sDim.Render("no criterion yet"))
	}
	if !s.Proven && strings.TrimSpace(s.AcceptanceTail) != "" {
		add("", section("LAST TEST OUTPUT", ""))
		lines := strings.Split(strings.TrimRight(expandTabs(s.AcceptanceTail), "\n"), "\n")
		for _, l := range lines[max(0, len(lines)-20):] {
			add(sFaint.Render("│ ") + sDim.Render(l))
		}
	}
	if ev := evidenceLines(s.Evidence, s.QA, w); ev != nil {
		add("")
		add(ev...)
	}
	add("", section("CI", ""))
	if v, style := ciRow(s.CI); v != "" {
		for _, l := range wrap(v, w) {
			add(style.Render(l))
		}
	} else {
		add(sFaint.Render("· ") + sDim.Render("no CI on this PR"))
	}
	add("", section("REVIEW", "a fresh reviewer, on another model"))
	if note := strings.TrimSpace(s.Review.Note); s.Review.Verdict == "" && note != "" {
		add(sFaint.Render("· ") + sDim.Render("no verdict"))
		for _, l := range wrap(note, w) {
			add(sDim.Render(l))
		}
	} else if s.Review.Verdict == "" {
		add(sFaint.Render("· ") + sDim.Render("not reviewed yet"))
	} else {
		add(sText.Render(s.Review.Verdict) + sDim.Render("  ·  "+s.Findings+fixNote(s.Review)))
		for _, f := range s.Review.Findings {
			sev := sSoft
			if f.Severity == "high" || f.Severity == "medium" {
				sev = sAmber
			}
			add(sAmber.Render("◆") + " " + sev.Render(f.Severity) + "  " + sText.Render(f.Where))
			for _, l := range wrap(f.Problem, w-2) {
				add("  " + sDim.Render(l))
			}
		}
		if note := strings.TrimSpace(s.Review.Note); note != "" {
			for _, l := range wrap(note, w) {
				add(sDim.Render(l))
			}
		}
	}
	if n := len(s.Decisions); n > 0 {
		add("", section("WHAT THE BUILDER DECIDED", plural(n, "decision", "decisions")))
		for _, d := range s.Decisions {
			add(kvMark(sFaint.Render("·"), d.Decision, w)...)
			if d.Why != "" {
				for _, l := range wrap(d.Why, w-4) {
					add("    " + sDim.Render(l))
				}
			}
		}
	}
	if s.PR != "" {
		add("", section("PR", ""))
		for _, l := range wrap(s.PR, w) {
			add(sBlue.Render(l))
		}
	}
	if len(s.Inputs) > 0 || s.Warning != "" {
		add("", section("PROJECT INPUTS", "cited"))
		for _, c := range s.Inputs {
			add(sSoft.Render(truncate(c, w)))
		}
		if s.Warning != "" {
			for _, l := range wrap(s.Warning, w) {
				add(sAmber.Render(l))
			}
		}
	}
	if len(s.History) > 0 {
		add("", section("HISTORY", ""))
		for _, e := range s.History[max(0, len(s.History)-10):] {
			at := e.At
			if len(at) >= 16 {
				at = at[11:16]
			}
			add(sFaint.Render(at) + " " + sDim.Render(truncate(e.Event, w-6)))
		}
	}
	return out
}

// evidenceLines is the EVIDENCE block, w cells wide: the commit the engine
// tested, one line per command it ran with its exit code, then each doc, then
// one line per QA recipe. QA without evidence: the block with its QA lines.
// Neither (an older engine): no block.
func evidenceLines(e *Evidence, qa []QAResult, w int) []string {
	if e == nil {
		if len(qa) == 0 {
			return nil
		}
		return append([]string{section("EVIDENCE", "")}, qaLines(qa, w)...)
	}
	note := ""
	if head := []rune(strings.TrimSpace(e.Head)); len(head) > 0 {
		note = "on " + string(head[:min(10, len(head))])
	}
	out := []string{section("EVIDENCE", note)}
	sign := func(ok bool) string {
		if ok {
			return sGreen.Render("✓")
		}
		return sRed.Render("✗")
	}
	run := func(r *EvidenceRun) {
		exit := fmt.Sprintf("→ exit %d", r.Code)
		lines := wrap(r.Cmd, max(10, w-2))
		for i, l := range lines {
			lead := "  "
			if i == 0 {
				lead = sign(r.Code == 0) + " "
			}
			row := lead + sSoft.Render(l)
			last := i == len(lines)-1
			if last && lipgloss.Width(row)+1+lipgloss.Width(exit) <= w {
				row += " " + sDim.Render(exit)
				last = false
			}
			out = append(out, row)
			if last { // no room left on the command's last line
				out = append(out, "  "+sDim.Render(exit))
			}
		}
	}
	if e.Acceptance != nil {
		run(e.Acceptance)
	}
	if e.Check != nil {
		run(e.Check)
	} else {
		out = append(out, sFaint.Render("·")+" "+sDim.Render("no check"))
	}
	for _, d := range e.Docs {
		for i, l := range wrap(d.Path, max(10, w-10)) {
			lead := "  "
			if i == 0 {
				lead = sign(d.OK) + " "
			}
			out = append(out, lead+sSoft.Render(l))
		}
		if !d.OK {
			out[len(out)-1] += " " + sRed.Render("missing")
		}
	}
	return append(out, qaLines(qa, w)...)
}

// text is a QA result in words: `QA <recipe> <state>`, the counts of a recipe
// that ran, then the reason when there is one.
func (q QAResult) text() string {
	t := "QA " + q.Recipe + " " + q.State
	if q.State == "passed" || q.State == "failed" {
		t += fmt.Sprintf(" · %d passed · %d failed · %d blocked", q.Passed, q.Failed, q.Blocked)
	}
	if r := strings.Join(strings.Fields(q.Reason), " "); r != "" {
		t += " · " + r
	}
	return t
}

// qaLines is one line per QA recipe, wrapped inside w cells like a command:
// ✓ passed, ✗ failed, · unavailable or in error.
func qaLines(qa []QAResult, w int) []string {
	var out []string
	for _, q := range qa {
		sign := sDim.Render("·")
		switch q.State {
		case "passed":
			sign = sGreen.Render("✓")
		case "failed":
			sign = sRed.Render("✗")
		}
		for i, l := range wrap(q.text(), max(10, w-2)) {
			lead := "  "
			if i == 0 {
				lead = sign + " "
			}
			out = append(out, lead+sSoft.Render(l))
		}
	}
	return out
}

// qaFailed is the recipes of a spec in state failed, in the engine's order.
func qaFailed(qa []QAResult) []string {
	var out []string
	for _, q := range qa {
		if q.State == "failed" {
			out = append(out, q.Recipe)
		}
	}
	return out
}

// checkSign is a scenario's sign: ✓ ok, ✗ failed, · not tried.
func checkSign(c TryCheck) string {
	switch c.State {
	case "ok":
		return sGreen.Render("✓")
	case "failed":
		return sRed.Render("✗")
	}
	return sFaint.Render("·")
}

// side is the right column, w cells by h lines: TRY IT, the checklist with
// its cursor, then DECIDE. The title stays; the rest follows the cursor when
// the column is too short for it.
func (p *prModel) side(s *Spec, base string, w, h int) []string {
	title, out, from, to := p.sideLines(s, base, w)
	// The title and a blank line stay; the rest shows the selected scenario.
	room := max(1, h-2)
	if len(out) > room {
		off := max(0, min(to-room, len(out)-room))
		off = min(off, from)
		if to > off+room { // a scenario taller than the column: its first lines
			off = from
		}
		out = out[off:min(len(out), off+room)]
	}
	return append([]string{title, ""}, out...)
}

// sideLines is the checklist, w cells wide and uncut: its title, then the
// scenarios and DECIDE, with the lines [from, to) of the selected scenario.
func (p *prModel) sideLines(s *Spec, base string, w int) (title string, out []string, from, to int) {
	checks := s.Try.list()
	ok, failed := s.Try.tally()
	n := len(checks)
	title = sDim.Render("TRY IT")
	if n > 0 {
		count := sText.Render(itoa(ok)) + sDim.Render(fmt.Sprintf("/%d ok · ", n))
		if failed > 0 {
			count += sRed.Render(fmt.Sprintf("%d failed", failed))
		} else {
			count += sDim.Render("0 failed")
		}
		title += strings.Repeat(" ", max(2, w-lipgloss.Width(title)-lipgloss.Width(count))) + count
	}
	add := func(l ...string) { out = append(out, l...) }
	if n == 0 {
		add(sDim.Render("No try scenario to check."))
	}
	cur, _ := p.selected(checks)
	for i, c := range checks {
		on := i == p.cur && c.N == cur.N
		var item []string
		for j, l := range wrap(c.Scenario, w-2) {
			lead, st := "  ", sText
			if j == 0 {
				lead = checkSign(c) + " "
			}
			if on {
				st = sBold
			}
			item = append(item, lead+st.Render(l))
		}
		if c.State == "failed" && strings.TrimSpace(c.Note) != "" {
			for _, l := range wrap("you: "+c.Note, w-3) {
				item = append(item, "   "+sRed.Render(l))
			}
		}
		if on {
			cmd := sText.Render
			text := "$ " + s.Try.Command
			if s.Try.Command == "" {
				cmd, text = sDim.Render, "no try command in the spec"
			}
			for _, l := range wrap(text, w-3) {
				item = append(item, "   "+cmd(l))
			}
			for j := range item {
				item[j] = selRow(item[j], w)
			}
			from, to = len(out), len(out)+len(item)
		}
		add(item...)
	}
	if n > 0 {
		add("", hintsSep("  ", "enter", "run it", "space", "ok", "x", "failed")[2:])
	}
	if s.heldBack() != "" { // said here too: a narrow screen cuts it from the header
		add("", sDim.Render("DECIDE")+"  "+sAmber.Render("held back: no pull request"), "")
		add(heldDecide(s, w)...)
		return title, out, from, to
	}
	add("", sDim.Render("DECIDE"), "")
	add(sSoft.Render("m")+"  "+sBold.Render("merge into "+base), "   "+sDim.Render(mergeRule(s, n)), "")
	add(sSoft.Render("r") + "  " + sBold.Render("send it back"))
	for _, l := range wrap("the failed checks and your notes go with it", w-3) {
		add("   " + sDim.Render(l))
	}
	add("", sSoft.Render("d")+"  "+sDim.Render("read the diff")+"   "+sSoft.Render("o")+"  "+sDim.Render("open on GitHub"))
	return title, out, from, to
}

// ---------- the help --------------------------------------------------------------------

// prHelp is the help of the PR screen. On a spec that is held back, the ways out
// take the place of the merge: there is no pull request yet.
func prHelp(held bool) []string {
	title := func(s string) string { return sBold.Render(s) }
	row := func(k, v string) string { return "  " + sSoft.Render(padRight(k, 12)) + sDim.Render(v) }
	sign := func(g lipgloss.Style, s, v string) string { return "  " + g.Render(s) + "  " + sDim.Render(v) }
	decide := []string{
		title("The merge"),
		row("m", "merges at once when every scenario is ok, or when the"),
		row("", "spec has none. With one not ok, a QA recipe failed or a"),
		row("", "criterion not held, it asks why, and merges with a"),
		row("", "reason, kept in the spec's history."),
		row("r", "asks why and sends the PR back to its contract; the"),
		row("", "engine adds the failed scenarios and their notes."),
		row("a  s  o", "on a spec held back, with no PR yet: answer · fine as it"),
		row("", "is · open the PR anyway. Its help says more."),
	}
	keys := []string{
		row("m  r", "merge · send back"),
		row("d  o", "read the diff · open the PR on GitHub"),
		row("c  l  a", "the contract · the live log · answer a parked question"),
	}
	if held {
		decide = []string{
			title("Held back: no pull request before you decide"),
			row("a", "answer: a builder corrects it, then every criterion is"),
			row("", "checked again."),
			row("s", "fine as it is, and why: the criteria are checked again,"),
			row("", "with no builder. Not when the tests are red."),
			row("o", "open the PR anyway, and why: a draft, NOT PROVEN, with"),
			row("", "your reason. m then does not ask about it again."),
			row("r", "asks why and sends the spec back to its contract."),
		}
		keys = []string{
			row("a s o r", "answer · fine as it is · open the PR anyway · send back"),
			row("d  c  l", "read the diff · the contract · the live log"),
		}
	}
	out := []string{
		title("Help") + sDim.Render(" · the PR: check it by hand, then merge it or send it back"),
		"",
		title("The left column"),
		row("CRITERIA", "what an agent saw when it used the product: ✓ held,"),
		row("CHECK", "✗ not held, ? unclear or not proven, and its evidence."),
		row("PROVEN", "each acceptance criterion, as the engine's tests left it"),
		row("", "on the last commit."),
		row("EVIDENCE", "what the engine ran on that commit: each command with"),
		row("", "its exit code, ✓ for 0, then each doc, ✓ or ✗ missing."),
		row("", "· no check: the project has no check command."),
		row("", "Then each QA recipe: ✓ passed, ✗ failed, with its"),
		row("", "counts; · unavailable or in error, with the reason."),
		row("", "Then the CI, the reviewer's findings and note, and what"),
		row("", "the builder decided alone, each with its why."),
		"",
		title("The checklist"),
		row("TRY IT", "one item per try scenario of the spec. The selected one"),
		row("", "shows the try command, after $."),
		sign(sGreen, "✓", "you saw it work") + "     " + sFaint.Render("·") + "  " + sDim.Render("not tried yet"),
		sign(sRed, "✗", "it failed; your note is under it, after you:"),
		"",
	}
	out = append(append(out, decide...),
		"",
		title("Keys"),
		row("↑↓", "move between the scenarios"),
		row("enter", "run the try command, in the cockpit's terminal"),
		row("space  x", "mark the scenario ok · failed, with a note"),
	)
	return append(append(out, keys...),
		row("pgup pgdn", "scroll the left column"),
		row("", "Under 100 columns the screen is one column, the"),
		row("", "checklist first: pgup and pgdn scroll all of it."),
		row("h esc", "close this help")+sDim.Render("  ·  ")+sSoft.Render("q")+sDim.Render(" back to the home"),
	)
}
