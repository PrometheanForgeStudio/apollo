extends SceneTree
# Runs the game's main scene with godot_capture_node.gd beside it. It is passed to Godot from
# outside the project, so nothing is added to the game.


func _initialize() -> void:
	var scene := str(ProjectSettings.get_setting("application/run/main_scene", ""))
	if scene.is_empty():
		printerr("ERROR: The game has no main scene (Project Settings > Application > Run).")
		quit(1)
		return
	root.add_child(preload("godot_capture_node.gd").new())
	change_scene_to_file(scene)
