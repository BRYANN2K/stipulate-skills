package main

import (
	"os"
	"strings"
	"time"

	"github.com/charmbracelet/bubbles/textinput"
	tea "github.com/charmbracelet/bubbletea"
)

// Min terminal size.
const minW, minH = 80, 24

type screen int

const (
	scrHome screen = iota
	scrSpec
	scrPR
	scrLive
)

// model is the cockpit, built like sbx-burner's TUI: a value model, one
// sub-model per screen, and an embedded terminal for every command it runs
// for you. It keeps no project state of its own: what it shows comes from
// `stip.py status --json`, and what it does is a stip.py command.
type model struct {
	term *embTerm // the embedded terminal, while a command runs

	eng   Engine
	m     *Model
	err   string
	start time.Time
	seed  int64

	w, h  int
	frame int
	scr   screen

	home *homeModel
	spec *specModel
	pr   *prModel
	live *liveModel

	ask *askModel // a one-line answer, while one is asked

	note   string // the status line: the last command and how it ended
	noteOK bool

	sig      string
	loadedAt time.Time
	loading  bool
}

type tickMsg struct{}
type modelMsg struct {
	m   *Model
	err error
	sig string
}
type cmdDoneMsg struct {
	line string
	err  error
}

func newModel(eng Engine) model {
	now := time.Now()
	return model{eng: eng, start: now, seed: now.UnixNano(), w: 120, h: 40,
		home: &homeModel{}, spec: &specModel{}, pr: &prModel{}, live: newLive()}
}

// The spinner and the logo turn at 80 ms, as in sbx-burner.
func tick() tea.Cmd {
	return tea.Tick(80*time.Millisecond, func(time.Time) tea.Msg { return tickMsg{} })
}

func (m model) Init() tea.Cmd { return tea.Batch(tick(), m.load()) }

func (m model) load() tea.Cmd {
	eng := m.eng
	return func() tea.Msg {
		sig := signature(eng.Root)
		mod, err := eng.Status()
		return modelMsg{mod, err, sig}
	}
}

func (m model) spin() string { return spinFrames[m.frame%len(spinFrames)] }

func (m model) Update(msg tea.Msg) (tea.Model, tea.Cmd) {
	if nm, cmd, ok := m.updateTerm(msg); ok {
		return nm, cmd
	}
	switch msg := msg.(type) {
	case tea.WindowSizeMsg:
		m.w, m.h = msg.Width, msg.Height
		return m, nil
	case tickMsg:
		m.frame++
		var cmds []tea.Cmd
		// Every second: read the project again if a file of the engine changed.
		if m.frame%12 == 0 && !m.loading && (signature(m.eng.Root) != m.sig || time.Since(m.loadedAt) > 10*time.Second) {
			m.loading = true
			cmds = append(cmds, m.load())
		}
		if m.scr == scrLive && m.frame%25 == 0 {
			cmds = append(cmds, m.live.refresh(m))
		}
		return m, tea.Batch(append(cmds, tick())...)
	case modelMsg:
		m.loading, m.loadedAt = false, time.Now()
		if msg.err != nil {
			m.err = msg.err.Error()
			return m, nil
		}
		m.err, m.m, m.sig = "", msg.m, msg.sig
		m.home.clamp(m.m)
		return m, nil
	case cmdDoneMsg:
		m.note, m.noteOK = msg.line, msg.err == nil
		if msg.err != nil {
			m.note += ": " + msg.err.Error()
		} else {
			m.note += ": done"
		}
		m.loading = true
		return m, m.load()
	case logMsg:
		m.live.got(msg)
		return m, nil
	case tea.KeyMsg:
		if m.ask != nil {
			return m.updateAsk(msg)
		}
		switch msg.String() {
		case "ctrl+c":
			return m, tea.Quit
		case "q":
			if m.scr == scrHome {
				return m, tea.Quit
			}
			m.scr = scrHome
			return m, nil
		case "ctrl+r":
			m.loading = true
			return m, m.load()
		}
	}
	if m.m == nil {
		return m, nil
	}
	switch m.scr {
	case scrHome:
		return m.updateHome(msg)
	case scrSpec:
		return m.updateSpec(msg)
	case scrPR:
		return m.updatePR(msg)
	case scrLive:
		return m.updateLive(msg)
	}
	return m, nil
}

func (m model) View() string {
	if m.w < minW || m.h < minH {
		return paintBG(sDim.Render("Terminal too small: the cockpit needs 80×24.")+"\n"+sDim.Render("q quit"), m.w)
	}
	if m.term != nil {
		return paintBG(m.term.view(m.w, m.h), m.w)
	}
	var v string
	switch {
	case m.m == nil && m.err != "":
		v = "\n  " + sRed.Render(m.err) + "\n\n" + keyBar(m.w, "quit", "ctrl+r", "retry") + "\n" + m.statusLine()
	case m.m == nil:
		v = "\n  " + sAmber.Render(m.spin()) + sDim.Render(" reading the project…") + "\n" + m.statusLine()
	default:
		switch m.scr {
		case scrHome:
			v = m.viewHome()
		case scrSpec:
			v = m.viewSpec()
		case scrPR:
			v = m.viewPR()
		case scrLive:
			v = m.viewLive()
		}
	}
	return paintBG(fit(v, m.w, m.h), m.w)
}

// ---------- commands run for you ------------------------------------------------

// engineCmd runs a stip.py command in the embedded terminal. The panel closes
// by itself when the command succeeds and stays open on a failure, so its
// last words stay readable.
func (m model) engineCmd(args ...string) tea.Cmd {
	line := m.eng.Line(args...)
	argv := append([]string{m.eng.Python, m.eng.Path}, args...)
	return termAutoCmd(line, argv, func(err error) tea.Msg { return cmdDoneMsg{line, err} })
}

// shellCmd runs a program for you in the embedded terminal (a diff, a try,
// the editor) and keeps the panel open until you close it.
func (m model) shellCmd(title, script string, args ...string) tea.Cmd {
	argv := append([]string{"sh", "-c", script, "sh"}, args...)
	return termCmd(title, argv, func(err error) tea.Msg { return cmdDoneMsg{title, err} })
}

// diff shows the spec's diff against where it started.
func (m model) diff(s *Spec) tea.Cmd {
	if s.Worktree == "" || s.BaseCommit == "" {
		return m.say("No worktree for "+s.ID+": nothing to diff.", false)
	}
	return m.shellCmd("diff "+s.ID, `git -C "$1" -c color.ui=never diff --stat --patch "$2" HEAD | less -S`, s.Worktree, s.BaseCommit)
}

// try runs the spec's try kit; the engine records that you tried it.
func (m model) try(s *Spec) tea.Cmd {
	if s.Try.Command == "" {
		return m.say(s.ID+" has no try command in its spec.json.", false)
	}
	return m.shellCmd(m.eng.Line("try", s.ID, "--run"), `cd "$1" && "$2" "$3" try "$4" --run`,
		m.eng.Root, m.eng.Python, m.eng.Path, s.ID)
}

// edit opens a file in $EDITOR, inside the cockpit.
func (m model) edit(path string) tea.Cmd {
	editor := os.Getenv("EDITOR")
	if editor == "" {
		editor = "vi"
	}
	return m.shellCmd("edit "+path, editor+` "$1"`, path)
}

// openPR opens a GitHub PR in the browser, or reads a local PR.md.
func (m model) openPR(s *Spec) tea.Cmd {
	switch {
	case strings.HasPrefix(s.PR, "http"):
		opener := "xdg-open"
		if isMac {
			opener = "open"
		}
		return m.shellCmd("open "+s.PR, opener+` "$1"`, s.PR)
	case s.PR != "":
		return m.shellCmd(s.PR, `cd "$1" && less "$2"`, m.eng.Root, s.PR)
	}
	return m.say("No PR yet for "+s.ID+".", false)
}

// merge accepts a PR: after a try, or with a reason kept in the spec's history.
func (m model) merge(s *Spec) (model, tea.Cmd) {
	if s.Status != "pr" {
		return m, m.say(s.ID+" has no PR to merge (status "+s.Status+").", false)
	}
	if !s.tried() {
		m.ask = newAsk("untried", s.ID, "You have not tried "+s.ID+" (t). Why merge it untried? It stays in its history.")
		return m, nil
	}
	return m, m.engineCmd("accept", s.ID)
}

func (m model) reject(id string) (model, tea.Cmd) {
	m.ask = newAsk("reject", id, "Why send "+id+" back to its contract?")
	return m, nil
}

func (m model) answer(id, question string) (model, tea.Cmd) {
	m.ask = newAsk("answer", id, question)
	return m, nil
}

// say puts a message on the status line.
func (m model) say(text string, ok bool) tea.Cmd {
	return func() tea.Msg { return noteMsg{text, ok} }
}

type noteMsg struct {
	text string
	ok   bool
}

// ---------- the one-line answer ----------------------------------------------------

type askModel struct {
	kind, id, prompt string
	input            textinput.Model
}

func newAsk(kind, id, prompt string) *askModel {
	ti := textinput.New()
	ti.Prompt = "› "
	ti.CharLimit = 600
	ti.Focus()
	return &askModel{kind: kind, id: id, prompt: prompt, input: ti}
}

func (m model) updateAsk(msg tea.KeyMsg) (tea.Model, tea.Cmd) {
	switch msg.String() {
	case "esc":
		m.ask = nil
		return m, nil
	case "enter":
		text := strings.TrimSpace(m.ask.input.Value())
		if text == "" {
			return m, nil
		}
		a := m.ask
		m.ask = nil
		switch a.kind {
		case "answer":
			return m, m.engineCmd("answer", a.id, text)
		case "reject":
			return m, m.engineCmd("reject", a.id, text)
		case "untried":
			return m, m.engineCmd("accept", a.id, "--untried", text)
		}
		return m, nil
	}
	var cmd tea.Cmd
	m.ask.input, cmd = m.ask.input.Update(msg)
	return m, cmd
}

// askBox is drawn above the key bar while an answer is asked.
func (m model) askBox() string {
	if m.ask == nil {
		return ""
	}
	return box(m.w, sAmber.Render(m.ask.prompt)+"\n"+m.ask.input.View()) + "\n" +
		keyBar(m.w, "quit", "enter", "send", "esc", "cancel")
}

// ---------- the status line -----------------------------------------------------

// statusLine: the last command and how it ended on the left; the engine,
// its schema and the base branch on the right.
func (m model) statusLine() string {
	left := ""
	if m.note != "" {
		st := sSoft
		if !m.noteOK {
			st = sAmber
		}
		left = "  " + st.Render(m.note)
	}
	if m.err != "" && m.m != nil {
		left = "  " + sRed.Render(m.err)
	}
	right := sDim.Render("reading…")
	if m.m != nil {
		parts := []string{"stip " + m.m.Engine, "schema " + itoa(m.m.SchemaVersion), m.m.Base}
		if m.loading {
			parts = append(parts, m.spin()+" reading")
		}
		right = sDim.Render(strings.Join(parts, " │ "))
	}
	return header(m.w-1, left, right)
}

// updateNote applies a noteMsg anywhere.
func (m *model) updateNote(msg tea.Msg) bool {
	if n, ok := msg.(noteMsg); ok {
		m.note, m.noteOK = n.text, n.ok
		return true
	}
	return false
}
