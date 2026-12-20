package main

import (
	"context"
	"os/exec"
	"strings"
	"time"

	tea "github.com/charmbracelet/bubbletea"
)

// --once --keys replays keys on the model before the frame is printed, so
// any screen can be tested from the outside. Nothing runs in the background
// there: each command a key starts is run to its end before the next key.

// replaying is true under --keys: the answer's cursor then stays still, so
// that typing starts no blink timer to wait for.
var replaying bool

var keyNames = map[string]tea.KeyMsg{
	"enter": {Type: tea.KeyEnter}, "esc": {Type: tea.KeyEsc}, "tab": {Type: tea.KeyTab},
	"space": {Type: tea.KeySpace, Runes: []rune{' '}}, "backspace": {Type: tea.KeyBackspace},
	"up": {Type: tea.KeyUp}, "down": {Type: tea.KeyDown}, "left": {Type: tea.KeyLeft}, "right": {Type: tea.KeyRight},
	"pgup": {Type: tea.KeyPgUp}, "pgdown": {Type: tea.KeyPgDown}, "home": {Type: tea.KeyHome}, "end": {Type: tea.KeyEnd},
	"ctrl+r": {Type: tea.KeyCtrlR}, "ctrl+c": {Type: tea.KeyCtrlC}, "comma": {Type: tea.KeyRunes, Runes: []rune{','}},
}

// parseKeys reads the --keys list: comma-separated key names, and any other
// item is text, typed one character at a time.
func parseKeys(list string) []tea.KeyMsg {
	var out []tea.KeyMsg
	for _, item := range strings.Split(list, ",") {
		if k, ok := keyNames[strings.ToLower(strings.TrimSpace(item))]; ok {
			out = append(out, k)
			continue
		}
		for _, r := range item {
			if r == ' ' {
				out = append(out, keyNames["space"])
			} else {
				out = append(out, tea.KeyMsg{Type: tea.KeyRunes, Runes: []rune{r}})
			}
		}
	}
	return out
}

// replay presses the keys in order. Each key is followed by a frame, as on
// a terminal (a screen learns its size while drawing). A key that quits ends
// the replay.
func (m model) replay(keys []tea.KeyMsg) model {
	for _, k := range keys {
		var quit bool
		if m, quit = m.settle(k); quit {
			break
		}
		m.View()
	}
	return m
}

// settle applies a message, then every message its commands produce, until
// none is left: the engine command a key starts has ended, and the project
// has been read again, when it returns.
func (m model) settle(first tea.Msg) (model, bool) {
	queue := []tea.Msg{first}
	run := func(c tea.Cmd) {
		if c != nil {
			queue = append(queue, c())
		}
	}
	for len(queue) > 0 {
		msg := queue[0]
		queue = queue[1:]
		switch x := msg.(type) {
		case nil, tickMsg:
			continue // no clock in a replay
		case tea.QuitMsg:
			return m, true
		case tea.BatchMsg:
			for _, c := range x {
				run(c)
			}
			continue
		case openTermMsg: // a command of the embedded terminal: run it without one
			err := runPlain(x, m.eng.Root)
			if x.done != nil {
				queue = append(queue, x.done(err))
			}
			continue
		}
		nm, cmd := m.Update(msg)
		m = nm.(model)
		run(cmd)
	}
	return m, false
}

// runPlain runs what the embedded terminal would run, with no terminal and
// no input: a pager prints and ends, a program that waits for a key gets none.
func runPlain(o openTermMsg, root string) error {
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Minute)
	defer cancel()
	c := exec.CommandContext(ctx, o.argv[0], o.argv[1:]...)
	c.Dir = o.dir
	if c.Dir == "" {
		c.Dir = root
	}
	return c.Run()
}
