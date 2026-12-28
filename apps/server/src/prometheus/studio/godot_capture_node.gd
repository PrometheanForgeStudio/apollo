extends Node
# Saves a picture of the game each time Apollo asks and hands it the input Apollo sends.
# godot_capture.gd adds it to a game run from its project; an exported build loads it as an
# autoload, from an override.cfg beside a copy of the build.

## The device Apollo's mouse events say they come from.
const OURS := 1000
const FIRST_AFTER := 3.0


class Guard extends Node:
	func _input(event: InputEvent) -> void:
		if event is InputEventMouse and event.device != OURS:
			get_viewport().set_input_as_handled()


var _request := OS.get_environment("APOLLO_SHOT_REQUEST")
var _inputs := OS.get_environment("APOLLO_INPUT_REQUEST")
var _events: Array = []
var _playing := false
var _wait := 0.0
## What to let go of once the wait is over.
var _held: InputEvent
## Real time, so waits still end while the game is paused or slowed.
var _last := Time.get_ticks_usec()
## What the game played and how loud it got since the last picture.
var _players: Array = []
var _sounds := {}
var _loudest := -200.0
## Added once Apollo sends the mouse, so that the person's own doesn't play along.
var _guard: Node
## Where to save one picture unasked, once the game has been up a moment.
var _first := OS.get_environment("APOLLO_FIRST_SHOT")
var _up := 0.0


func _enter_tree() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	var chosen := OS.get_environment("APOLLO_SEED")
	if not chosen.is_empty():
		seed(chosen.to_int())
	if not get_tree().node_added.is_connected(_notice):
		get_tree().node_added.connect(_notice)


func _notice(node: Node) -> void:
	if node is AudioStreamPlayer or node is AudioStreamPlayer2D or node is AudioStreamPlayer3D:
		_players.append(node)


func _listen() -> void:
	_loudest = maxf(_loudest, AudioServer.get_bus_peak_volume_left_db(0, 0))
	_players = _players.filter(func(p): return is_instance_valid(p))
	for player in _players:
		if player.playing:
			var stream: Resource = player.stream
			var path := stream.resource_path if stream else ""
			_sounds[path if not path.is_empty() else str(player.name)] = true


func _process(_scaled: float) -> void:
	var now := Time.get_ticks_usec()
	var delta := (now - _last) / 1000000.0
	_last = now
	_listen()
	_play(delta)
	_up += delta
	if not _first.is_empty() and _up >= FIRST_AFTER:
		get_viewport().get_texture().get_image().save_png(_first)
		_first = ""
	# The request holds where to save. It is removed first, so each one is answered once.
	if FileAccess.file_exists(_request):
		var target := FileAccess.get_file_as_string(_request).strip_edges()
		DirAccess.remove_absolute(_request)
		# Before the picture: Apollo reads it once the picture is there.
		var beside := FileAccess.open(target + ".json", FileAccess.WRITE)
		if beside:
			beside.store_string(JSON.stringify({
				"fps": Engine.get_frames_per_second(),
				"loudest_db": snappedf(_loudest, 0.1),
				"sounds": _sounds.keys(),
			}))
			beside.close()
		_sounds = {}
		_loudest = -200.0
		get_viewport().get_texture().get_image().save_png(target)


func _play(delta: float) -> void:
	if not _playing:
		if not FileAccess.file_exists(_inputs):
			return
		var found = JSON.parse_string(FileAccess.get_file_as_string(_inputs))
		_events = found if found is Array else []
		_playing = true
	# One step a frame, so the game sees each press before its release.
	if _wait > 0.0:
		_wait -= delta
		return
	if _held:
		_held.pressed = false
		Input.parse_input_event(_held)
		_held = null
		return
	if _events.is_empty():
		# Gone once everything has happened: that is how Apollo knows.
		DirAccess.remove_absolute(_inputs)
		_playing = false
		return
	_take(_events.pop_front())


func _guard_mouse() -> void:
	if _guard:
		return
	_guard = Guard.new()
	_guard.process_mode = Node.PROCESS_MODE_ALWAYS
	# Last in the tree, so it sees input first.
	get_tree().root.add_child(_guard)


func _take(event: Dictionary) -> void:
	match str(event.get("type")):
		"wait":
			_wait = float(event["seconds"])
		"speed":
			var scale := float(event["scale"])
			get_tree().paused = scale == 0.0
			Engine.time_scale = scale if scale > 0.0 else 1.0
		"move", "click":
			_guard_mouse()
			var spot := Vector2(float(event["x"]), float(event["y"])) * Vector2(get_tree().root.size)
			var motion := InputEventMouseMotion.new()
			motion.device = OURS
			motion.position = spot
			motion.global_position = spot
			Input.parse_input_event(motion)
			if event["type"] == "click":
				var press := InputEventMouseButton.new()
				press.device = OURS
				press.position = spot
				press.global_position = spot
				press.button_index = MOUSE_BUTTON_RIGHT if event["button"] == "right" else MOUSE_BUTTON_LEFT
				press.pressed = true
				_hold(press, 0.05)
		"key":
			var key := InputEventKey.new()
			key.keycode = OS.find_keycode_from_string(str(event["key"]))
			if key.keycode == KEY_NONE:
				printerr("ERROR: Apollo: no key is called ", event["key"])
				return
			key.physical_keycode = key.keycode
			key.pressed = true
			_hold(key, float(event["seconds"]))
		"action":
			if not InputMap.has_action(str(event["action"])):
				printerr("ERROR: Apollo: no input action is called ", event["action"])
				return
			var action := InputEventAction.new()
			action.action = str(event["action"])
			action.pressed = true
			_hold(action, float(event["seconds"]))


func _hold(event: InputEvent, seconds: float) -> void:
	Input.parse_input_event(event)
	# A copy, so that changing it later doesn't change the press the game was given.
	_held = event.duplicate()
	_wait = seconds
