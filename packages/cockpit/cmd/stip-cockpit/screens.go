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
