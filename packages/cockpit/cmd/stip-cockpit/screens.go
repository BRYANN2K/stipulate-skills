package main

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"strconv"
	"strings"
	"time"

	tea "github.com/charmbracelet/bubbletea"
	"github.com/charmbracelet/lipgloss"
)

// ---------- Spec: the contract beside its tests ---------------------------------------

type specModel struct {
	id           string
	contract     string
	path         string
	tests        []string
	left, right  scroller
	pane         int
	readL, readR bool
}

func (s *specModel) load(m *Model, id string) {
	*s = specModel{id: id}
	testsDir := ""
	if sp := m.spec(id); sp != nil {
		s.path, testsDir = sp.ContractPath, sp.TestsPath
	} else if d := m.draft(id); d != nil {
		s.path, testsDir = d.ContractPath, d.TestsPath
	}
	if raw, err := os.ReadFile(s.path); err == nil {
		s.contract = expandTabs(string(raw))
	} else {
		s.contract = "Cannot read " + s.path + ": " + err.Error()
	}
	s.tests = readTests(testsDir)
}

// approvable: a draft with no open question, or a spec whose contract or citation changed.
func approvable(m *Model, id string) bool {
	if d := m.draft(id); d != nil && m.spec(id) == nil {
		return len(d.Questions) == 0
	}
	s := m.spec(id)
	return s != nil && s.Status == "changed"
}

func (m model) updateSpec(msg tea.Msg) (tea.Model, tea.Cmd) {
	if m.updateNote(msg) {
		return m, nil
	}
	sp := m.spec
	switch msg := msg.(type) {
	case tea.MouseMsg:
		if sp.pane == 0 {
			sp.left.mouse(msg)
		} else {
			sp.right.mouse(msg)
		}
		return m, nil
	case tea.KeyMsg:
		switch k := msg.String(); k {
		case "esc":
			m.scr = scrHome
		case "tab", "left", "right", "h", "l":
			sp.pane = 1 - sp.pane
		case "a":
			switch {
			case !approvable(m.m, sp.id):
				return m, m.say("Nothing to approve: "+sp.id+" is not a draft waiting for approval.", false)
			case !sp.readL || !sp.readR:
				return m, m.say("Read the contract and its tests to the end first: tab switches, G jumps to the end.", false)
			}
			return m, m.engineCmd("approve", sp.id)
		case "e":
			return m, m.edit(sp.path)
		case "p":
			return m.open(sp.id, "pr")
		default:
			if sp.pane == 0 {
				sp.left.key(k, true)
			} else {
				sp.right.key(k, true)
			}
		}
	}
	return m, nil
}

func (m model) viewSpec() string {
	sp := m.spec
	w := m.w
	title, status := "", ""
	var inputs []string
	if s := m.m.spec(sp.id); s != nil {
		title, inputs = s.Title, s.Inputs
		_, status = statusMark(m, s)
	} else if d := m.m.draft(sp.id); d != nil {
		title, inputs, status = d.Title, d.Inputs, sBlue.Render("draft")
	}
	right := sDim.Render("nothing to approve")
	if approvable(m.m, sp.id) {
		right = sAmber.Render("read both to the end to approve")
		if sp.readL && sp.readR {
			right = sViolet.Render("ready: a approves")
		}
	}
	var b strings.Builder
	b.WriteString(header(w, crumb("stip", sp.id, "contract")+"  "+status+sDim.Render("  ·  "+title), right) + "\n")
	cites := sDim.Render("  cites  none")
	if len(inputs) > 0 {
		cites = sDim.Render("  cites  ") + sText.Render(strings.Join(inputs, "  ·  "))
	}
	b.WriteString(cites + "\n")
	bodyH := m.h - 4
	if m.ask != nil {
		bodyH -= 4
	}
	bodyH = max(6, bodyH)
	leftW := w / 2
	rightW := w - leftW
	inner := bodyH - 3
	contract := renderMarkdown(sp.contract, leftW-5, sSoft)
	l := sp.left.view(contract, leftW-4, inner)
	r := sp.right.view(sp.tests, rightW-5, inner)
	sp.readL = sp.readL || sp.left.offset >= sp.left.maxOffset()
	sp.readR = sp.readR || sp.right.offset >= sp.right.maxOffset()
	lt := paneTitle("CONTRACT", basename(sp.path), sp.readL, sp.pane == 0)
	rt := paneTitle("TESTS", "", sp.readR, sp.pane == 1)
	b.WriteString(lipgloss.JoinHorizontal(lipgloss.Top,
		col(leftW, bodyH, lt+"\n"+strings.Join(l, "\n"), "left"),
		col(rightW, bodyH, rt+"\n"+strings.Join(r, "\n"), "right")) + "\n")
	if m.ask != nil {
		b.WriteString(m.askBox() + "\n")
	} else {
		b.WriteString(keyBar(w, "back", "tab", "contract ↔ tests", "↑↓ pgdn", "read", "G", "end", "a", "approve",
			"e", "edit", "p", "PR", "esc", "back") + "\n")
	}
	b.WriteString(m.statusLine())
	return b.String()
}

func paneTitle(name, file string, read, focused bool) string {
	head := sDim.Render(name)
	if focused {
		head = sText.Render(name)
	}
	if file != "" {
		head += "  " + sFaint.Render(file)
	}
	if read {
		return head + "  " + sViolet.Render("✓ read")
	}
	return head + "  " + sFaint.Render("not read to the end")
}

// ---------- PR: the evidence, the review, the try kit --------------------------------------

type prModel struct {
	id     string
	scroll scroller
}

func (p *prModel) load(id string) {
	if p.id != id {
		*p = prModel{id: id}
	}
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
		if k == "esc" {
			m.scr = scrHome
			return m, nil
		}
		if s == nil {
			return m, nil
		}
		switch k {
		case "d":
			return m, m.diff(s)
		case "o":
			return m, m.openPR(s)
		case "t":
			return m, m.try(s)
		case "m":
			return m.merge(s)
		case "r":
			if s.Status != "merged" && s.Status != "rejected" {
				return m.reject(s.ID)
			}
			return m, nil
		case "a":
			if s.Status == "parked" {
				return m.answer(s.ID, s.Question)
			}
			return m, nil
		case "c":
			return m.open(s.ID, "contract")
		case "l":
			return m.open(s.ID, "live")
		}
		p.scroll.key(k, true)
	}
	return m, nil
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
	right := sViolet.Render("proven")
	switch {
	case s.Status == "parked":
		right = sAmber.Render("parked: a question waits for you")
	case s.Status != "pr" && s.Status != "merged":
		_, right = statusMark(m, s)
	case !s.Proven:
		right = sRed.Render("NOT PROVEN")
	}
	right += sDim.Render(fmt.Sprintf("  ·  %d/%d AC  ·  try %d/%d  ·  $%.2f", s.Passing, s.Total, s.Attempts, s.MaxAttempts, s.Cost))
	b.WriteString(header(w, crumb("stip", s.ID, "PR")+"  "+sDim.Render(s.Title), right) + "\n")
	bodyH := m.h - 3
	if m.ask != nil {
		bodyH -= 4
	}
	bodyH = max(6, bodyH)
	sideW := 40
	showSide := w >= 110
	mainW := w
	if showSide {
		mainW = w - sideW
	}
	mainLines := m.prMain(s, mainW-6)
	side := m.prSide(s, sideW-5)
	if !showSide {
		mainLines = append(append(mainLines, ""), side...)
	}
	body := p.scroll.view(mainLines, mainW-5, bodyH-2)
	cols := []string{col(mainW, bodyH, strings.Join(body, "\n"), map[bool]string{true: "left", false: "alone"}[showSide])}
	if showSide {
		cols = append(cols, col(sideW, bodyH, strings.Join(side, "\n"), "right"))
	}
	b.WriteString(lipgloss.JoinHorizontal(lipgloss.Top, cols...) + "\n")
	if m.ask != nil {
		b.WriteString(m.askBox() + "\n")
	} else {
		b.WriteString(keyBar(w, "back", "d", "diff", "o", "open PR", "t", "try", "m", "merge", "r", "reject",
			"a", "answer", "c", "contract", "l", "live", "esc", "back") + "\n")
	}
	b.WriteString(m.statusLine())
	return b.String()
}

func section(name, note string) string {
	return sDim.Render(name) + sFaint.Render("  "+note)
}

func (m model) prMain(s *Spec, w int) []string {
	var out []string
	add := func(l ...string) { out = append(out, l...) }
	if s.Status == "parked" && s.Question != "" {
		add(section("QUESTION", "the builder parked; a answers"))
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
	if !s.Proven && s.UnprovenReason != "" {
		add(sRed.Render("Not proven: ")+sSoft.Render(s.UnprovenReason), "")
	}
	add(section("CRITERIA", "the engine's evidence on the last commit"))
	for _, c := range s.Criteria {
		add(kvMark(critMark(c), c.ID+" "+c.Text, w)...)
	}
	if !s.Proven && strings.TrimSpace(s.AcceptanceTail) != "" {
		add("", section("LAST TEST OUTPUT", ""))
		lines := strings.Split(strings.TrimRight(expandTabs(s.AcceptanceTail), "\n"), "\n")
		for _, l := range lines[max(0, len(lines)-20):] {
			add(sFaint.Render("│ ") + sDim.Render(l))
		}
	}
	add("", section("REVIEW", "a fresh reviewer, on another model"))
	if s.Review.Verdict == "" {
		add(sDim.Render("not reviewed yet"))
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
	}
	if len(s.Decisions) > 0 {
		add("", section("DECISIONS", "what the builders chose alone"))
		for _, d := range s.Decisions {
			add(kvMark(sFaint.Render("·"), d.Decision, w)...)
			if d.Why != "" {
				for _, l := range wrap(d.Why, w-4) {
					add("    " + sDim.Render(l))
				}
			}
		}
	}
	return out
}

func (m model) prSide(s *Spec, w int) []string {
	var out []string
	add := func(l ...string) { out = append(out, l...) }
	add(section("TRY IT", "t runs it here"))
	if s.Try.Command == "" {
		add(sDim.Render("no try kit in spec.json"))
	} else {
		for _, l := range wrap("$ "+s.Try.Command, w) {
			add(sText.Render(l))
		}
		if s.tried() {
			add(sViolet.Render("✓ tried"))
		} else {
			add(sAmber.Render("not tried yet"))
		}
		for i, sc := range s.Try.Scenarios {
			for j, l := range wrap(sc, w-3) {
				prefix := "   "
				if j == 0 {
					prefix = sDim.Render(fmt.Sprintf("%d. ", i+1))
				}
				add(prefix + sSoft.Render(l))
			}
		}
	}
	add("", section("PR", ""))
	if s.PR == "" {
		add(sDim.Render("none yet"))
	} else {
		for _, l := range wrap(s.PR, w) {
			add(sBlue.Render(l))
		}
		if s.DiffLines > 0 {
			add(sDim.Render(fmt.Sprintf("%d changed lines", s.DiffLines)))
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

// ---------- Live: an agent's steps and log ---------------------------------------------

type stepInfo struct {
	name    string
	running bool
	exit    int
	seconds float64
	cost    float64
}

type liveModel struct {
	id     string
	steps  []stepInfo
	sel    int // the step shown; -1 follows the latest
	text   string
	scroll scroller
	focus  int // 0: STEPS, 1: LOG
}

type logMsg struct {
	id    string
	steps []stepInfo
	text  string
}

func newLive() *liveModel { return &liveModel{sel: -1, scroll: scroller{follow: true}} }

func (l *liveModel) open(m model, id string) tea.Cmd {
	if l.id != id {
		*l = liveModel{id: id, sel: -1, scroll: scroller{follow: true}}
	}
	return l.refresh(m)
}

// refresh reads the spec's steps and the log of the one shown.
func (l *liveModel) refresh(m model) tea.Cmd {
	id, sel, eng := l.id, l.sel, m.eng
	return func() tea.Msg {
		steps := readSteps(filepath.Join(eng.Root, ".stip", "state", id, "steps"))
		args := []string{"log", id}
		if sel >= 0 && sel < len(steps) {
			if n, err := strconv.Atoi(strings.SplitN(steps[sel].name, "-", 2)[0]); err == nil {
				args = append(args, "--step", strconv.Itoa(n))
			}
		}
		out, err := eng.Run(args...)
		if err != nil && out == "" {
			out = err.Error()
		}
		return logMsg{id, steps, out}
	}
}

func (l *liveModel) got(msg logMsg) {
	if msg.id != l.id {
		return
	}
	l.steps, l.text = msg.steps, msg.text
}

func readSteps(dir string) []stepInfo {
	entries, _ := os.ReadDir(dir)
	var out []stepInfo
	for _, e := range entries {
		if !e.IsDir() {
			continue
		}
		st := stepInfo{name: e.Name(), running: true}
		if raw, err := os.ReadFile(filepath.Join(dir, e.Name(), "meta.json")); err == nil {
			var meta struct {
				Exit    int     `json:"exit"`
				Seconds float64 `json:"seconds"`
				Cost    float64 `json:"cost_usd"`
			}
			if json.Unmarshal(raw, &meta) == nil {
				st = stepInfo{name: e.Name(), exit: meta.Exit, seconds: meta.Seconds, cost: meta.Cost}
			}
		}
		out = append(out, st)
	}
	sort.Slice(out, func(i, j int) bool { return out[i].name < out[j].name })
	return out
}

func (m model) updateLive(msg tea.Msg) (tea.Model, tea.Cmd) {
	if m.updateNote(msg) {
		return m, nil
	}
	l := m.live
	switch msg := msg.(type) {
	case tea.MouseMsg:
		l.scroll.mouse(msg)
	case tea.KeyMsg:
		switch k := msg.String(); k {
		case "esc":
			m.scr = scrHome
		case "tab", "left", "right":
			l.focus = 1 - l.focus
		case "p":
			return m.open(l.id, "pr")
		case "c":
			return m.open(l.id, "contract")
		case "f":
			l.sel, l.scroll = -1, scroller{follow: true}
			return m, l.refresh(m)
		default:
			if l.focus == 0 && (k == "up" || k == "down" || k == "k" || k == "j") && len(l.steps) > 0 {
				cur := l.sel
				if cur < 0 {
					cur = len(l.steps) - 1
				}
				if k == "up" || k == "k" {
					cur = max(0, cur-1)
				} else {
					cur = min(len(l.steps)-1, cur+1)
				}
				l.sel, l.scroll = cur, scroller{follow: true}
				return m, l.refresh(m)
			}
			l.scroll.key(k, true)
		}
	}
	return m, nil
}

func (m model) viewLive() string {
	l := m.live
	w := m.w
	s := m.m.spec(l.id)
	var b strings.Builder
	title := crumb("stip", l.id, "live")
	right := sDim.Render("no agent at work")
	if s != nil {
		title += "  " + sDim.Render(fmt.Sprintf("%s  ·  try %d/%d  ·  $%.2f", s.Label, s.Attempts, s.MaxAttempts, s.Cost))
		if s.Live.Activity != "" {
			right = sAmber.Render(m.spin()) + " " + sDim.Render(s.Live.Step+"  ·  ") + sText.Render(truncate(s.Live.Activity, 50))
		}
	}
	b.WriteString(header(w, title, right) + "\n")
	bodyH := max(6, m.h-3)
	stepsW := 30
	logW := w - stepsW

	var sl []string
	sl = append(sl, sDim.Render("STEPS"))
	shown := l.sel
	if shown < 0 {
		shown = len(l.steps) - 1
	}
	for i, st := range l.steps {
		mark := sDim.Render("✓")
		switch {
		case st.running:
			mark = sAmber.Render(m.spin())
		case st.exit != 0:
			mark = sAmber.Render("✗")
		}
		meta := ""
		if !st.running {
			meta = clock(time.Duration(st.seconds) * time.Second)
		}
		row := mark + " " + padRight(truncate(st.name, 14), 14) + " " + sDim.Render(meta)
		if i == shown && l.focus == 0 {
			sl = append(sl, sel(stepsW-4, "❯ "+row))
		} else if i == shown {
			sl = append(sl, sText.Render("› ")+row)
		} else {
			sl = append(sl, "  "+row)
		}
	}
	if len(l.steps) == 0 {
		sl = append(sl, sDim.Render("  no step yet"))
	}
	lines := renderLog(l.text, logW-6)
	body := l.scroll.view(lines, logW-5, bodyH-2)
	b.WriteString(lipgloss.JoinHorizontal(lipgloss.Top,
		col(stepsW, bodyH, strings.Join(sl, "\n"), "left"),
		col(logW, bodyH, strings.Join(body, "\n"), "right")) + "\n")
	b.WriteString(keyBar(w, "back", "↑↓", "step / scroll", "tab", "steps ↔ log", "f", "follow the latest", "w", "wrap",
		"p", "PR", "c", "contract", "esc", "back") + "\n")
	b.WriteString(m.statusLine())
	return b.String()
}

// renderLog draws `stip.py log` the way sbx-burner draws a live run: the
// agent's words behind a blue bar, in markdown; its tools on "›" lines.
func renderLog(text string, w int) []string {
	if strings.TrimSpace(text) == "" {
		return []string{sDim.Render("reading the log…")}
	}
	var out []string
	var entry []string
	kind := ""
	flush := func() {
		body := strings.Join(entry, "\n")
		switch kind {
		case "assistant", "user":
			bar := sBlue.Render("▎") + " "
			who := "agent"
			if kind == "user" {
				who = "engine"
			}
			out = append(out, bar+sDim.Render(who))
			for _, t := range renderMarkdown(body, w-2, sSoft) {
				out = append(out, bar+t)
			}
			out = append(out, "")
		case "tool":
			name, what := toolSummary(body)
			out = append(out, sDim.Render("› ")+sSoft.Render(name)+" "+sText.Render(truncate(what, w-4-len(name))))
		case "result":
			out = append(out, "", sViolet.Render("■ ")+sDim.Render("result"))
			for _, t := range renderMarkdown(body, w-2, sSoft) {
				out = append(out, "  "+t)
			}
		case "meta":
			out = append(out, "", sFaint.Render(truncate(body, w)))
		case "head":
			for _, l := range entry {
				out = append(out, sDim.Render(truncate(l, w)))
			}
		}
		entry, kind = nil, ""
	}
	for i, line := range strings.Split(expandTabs(text), "\n") {
		if i < 2 {
			if kind != "head" {
				flush()
				kind = "head"
			}
			entry = append(entry, line)
			continue
		}
		if strings.HasPrefix(line, "[") {
			if end := strings.Index(line, "] "); end > 0 {
				tag := line[1:end]
				if tag == "assistant" || tag == "user" || tag == "tool" || tag == "result" || tag == "meta" {
					flush()
					kind = tag
					entry = []string{line[end+2:]}
					continue
				}
			}
		}
		if kind == "" {
			if strings.TrimSpace(line) == "" {
				continue
			}
			kind = "head"
		}
		entry = append(entry, line)
	}
	flush()
	return out
}

// toolSummary turns "Bash {json}" into ("Bash", "$ the command"), and a file
// tool into its path, as sbx-burner shows an action.
func toolSummary(line string) (string, string) {
	name, rest, _ := strings.Cut(strings.TrimSpace(line), " ")
	var in map[string]any
	if json.Unmarshal([]byte(rest), &in) != nil {
		return name, rest
	}
	for _, k := range []string{"command", "file_path", "path", "pattern", "url", "description"} {
		if v, ok := in[k].(string); ok && v != "" {
			if k == "command" {
				return name, "$ " + strings.Join(strings.Fields(v), " ")
			}
			return name, v
		}
	}
	return name, rest
}
