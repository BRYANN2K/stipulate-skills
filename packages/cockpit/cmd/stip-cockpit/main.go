// Command stip-cockpit is the tech lead's view of a Stip 3 project: what
// needs you, every spec, a contract beside its tests, a PR with its evidence,
// and an agent's live log.
//
// It is optional. It reads `stip.py status --json` and acts only through the
// engine's own commands, so whatever it does can be done in a terminal.
package main

import (
	"flag"
	"fmt"
	"os"
	"path/filepath"

	tea "github.com/charmbracelet/bubbletea"
)

var version = "0.1.0-dev"

func main() {
	rootFlag := flag.String("root", "", "the project (default: the nearest folder above with .stip/config.json)")
	engineFlag := flag.String("engine", "", "the engine to run (default: <root>/.stip/stip.py)")
	python := flag.String("python", "python3", "the Python interpreter")
	once := flag.Bool("once", false, "print one frame and exit: the home screen, or where --keys leads")
	keys := flag.String("keys", "", "with --once: keys to replay before the frame, comma-separated (enter, esc, tab, space, up, down, left, right, backspace, or text to type)")
	width := flag.Int("width", 140, "the width of the --once frame")
	height := flag.Int("height", 44, "the height of the --once frame")
	showVersion := flag.Bool("version", false, "print the version")
	flag.Parse()
	if *showVersion {
		fmt.Println("stip-cockpit", version)
		return
	}
	if *keys != "" && !*once {
		fail(fmt.Errorf("--keys replays keys before the frame of --once: pass --once too"))
	}
	root, err := findRoot(*rootFlag)
	if err != nil {
		fail(err)
	}
	enginePath := *engineFlag
	if enginePath == "" {
		enginePath = filepath.Join(root, ".stip", "stip.py")
	}
	if abs, err := filepath.Abs(enginePath); err == nil {
		enginePath = abs
	}
	eng := Engine{Python: *python, Path: enginePath, Root: root}
	info, _ := os.Stdout.Stat()
	setupColor(info != nil && info.Mode()&os.ModeCharDevice != 0)
	m := newModel(eng)
	if *once {
		mod, err := eng.Status()
		if err != nil {
			fail(err)
		}
		m.m, m.w, m.h = mod, *width, *height
		if *keys != "" {
			replaying = true
			m = m.replay(parseKeys(*keys))
		}
		fmt.Println(m.View())
		return
	}
	if _, err := tea.NewProgram(m, tea.WithAltScreen(), tea.WithMouseCellMotion()).Run(); err != nil {
		fail(err)
	}
}

func fail(err error) {
	fmt.Fprintln(os.Stderr, "stip-cockpit:", err)
	os.Exit(1)
}
