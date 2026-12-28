/** The little game the agents build in the specs: real GDScript, so real Godot can test it too. */
import { checkKey } from "../support/game"

export const CRITERIA: [string, string] = [
  "Placing a trap costs its price",
  "A trap is not placed without the gold",
]

const [PAYS, REFUSES] = CRITERIA.map((text) => checkKey(text)) as [string, string]

/** `buggy` places the trap even when the gold isn't there. */
export const traps = ({ buggy = false } = {}) => `extends RefCounted

var gold := 100
var placed := 0

func place(price: int) -> bool:
\tif ${buggy ? "false" : "gold < price"}:
\t\treturn false
\tgold -= price
\tplaced += 1
\treturn true
`

export const TESTS = `extends SceneTree

func _init() -> void:
\tvar Traps = load("res://traps.gd")
\tvar rich = Traps.new()
\t_check("${PAYS}", rich.place(30) and rich.gold == 70)
\tvar poor = Traps.new()
\tpoor.gold = 10
\t_check("${REFUSES}", not poor.place(30) and poor.placed == 0)
\tquit(0)

func _check(key: String, ok: bool) -> void:
\tprint("APOLLO-CHECK %s %s" % [key, "ok" if ok else "fail"])
`
