extends SceneTree
# Runs the game's main scene, saves a picture of it each time Apollo asks and hands it the input
# Apollo sends. It is passed to Godot from outside the project, so nothing is added to the game.

var _request := OS.get_environment("APOLLO_SHOT_REQUEST")
var _inputs := OS.get_environment("APOLLO_INPUT_REQUEST")
var _events: Array = []
var _playing := false
var _wait := 0.0
## What to let go of once the wait is over.
var _held: InputEvent


func _initialize() -> void:
	var scene := str(ProjectSettings.get_setting("application/run/main_scene", ""))
	if scene.is_empty():
		printerr("ERROR: The game has no main scene (Project Settings > Application > Run).")
		quit(1)
		return
	change_scene_to_file(scene)


func _process(delta: float) -> bool:
	_play(delta)
	# The request holds where to save. It is removed first, so each one is answered once.
	if FileAccess.file_exists(_request):
		var target := FileAccess.get_file_as_string(_request).strip_edges()
		DirAccess.remove_absolute(_request)
		root.get_texture().get_image().save_png(target)
	return false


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


func _take(event: Dictionary) -> void:
	match str(event.get("type")):
		"wait":
			_wait = float(event["seconds"])
		"move", "click":
			var spot := Vector2(float(event["x"]), float(event["y"])) * Vector2(root.size)
			var motion := InputEventMouseMotion.new()
			motion.position = spot
			motion.global_position = spot
			Input.parse_input_event(motion)
			if event["type"] == "click":
				var press := InputEventMouseButton.new()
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
